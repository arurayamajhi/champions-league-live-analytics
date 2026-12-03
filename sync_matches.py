from database_guard import ensure_match_database, backup_database

import requests
import sqlite3
import time
from datetime import datetime, timezone

URL = "https://sportscore.com/api/widget/matches/"


def sync_matches():

    status = ensure_match_database()

    if status == "unavailable":
        raise RuntimeError("Match database unavailable.")

    from datetime import timedelta

    today = datetime.now(timezone.utc).date()

    dates = [
        today - timedelta(days=1),
        today
    ]

    matches = []

    for date in dates:

        response = requests.get(
            "https://sportscore.com/api/v1/fixtures/",
            params={
                "sport": "football",
                "date": date.isoformat(),
                "competition": "uefa-champions-league",
                "limit": 100
            },
            timeout=30
        )

        if response.status_code == 429:
            print("API rate limit reached. Skipping update.")
            return "rate_limited"

        response.raise_for_status()

        daily_matches = response.json()["matches"]

        matches.extend(daily_matches)

        print(f"{date}: {len(daily_matches)} fixtures retrieved")

        time.sleep(2)

    ucl_matches = [
        match for match in matches
        if match.get("competition_slug")
        == "uefa-champions-league"
        and "2026-09-01" <= match["time"][:10]
        <= "2027-06-30"
    ]

    updated = 0
    added = 0

    with sqlite3.connect("champions_league.db") as conn:

        for match in ucl_matches:

            existing = conn.execute("""
                SELECT rowid FROM matches
                WHERE url = ?
                OR (
                    home = ?
                    AND away = ?
                    AND substr(time, 1, 10) = ?
                )
            """, (
                match["url"],
                match["home"],
                match["away"],
                match["time"][:10]
            )).fetchone()

            if existing:

                conn.execute("""
                    UPDATE matches
                    SET home_score = ?,
                        away_score = ?,
                        status = ?,
                        status_text = ?,
                        live_minute = ?,
                        time = ?
                    WHERE rowid = ?
                """, (
                    match["home_score"],
                    match["away_score"],
                    match["status"],
                    match["status_text"],
                    match["live_minute"],
                    match["time"],
                    existing[0]
                ))

                updated += 1

            else:

                conn.execute("""
                    INSERT INTO matches (
                        home, away, home_score,
                        away_score, status,
                        status_text, live_minute,
                        time, url
                    )
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                """, (
                    match["home"],
                    match["away"],
                    match["home_score"],
                    match["away_score"],
                    match["status"],
                    match["status_text"],
                    match["live_minute"],
                    match["time"],
                    match["url"]
                ))

                added += 1

        conn.commit()

    print("\nMATCH SYNCHRONIZATION COMPLETE")
    print("Champions League matches found:", len(ucl_matches))
    print("Existing matches updated:", updated)
    print("New matches added:", added)
    print("Historical records preserved.")
    print("Last sync:", datetime.now(timezone.utc))
    try:
        count = backup_database()
        print("Automatic backup completed:", count, "matches")
    except Exception as e:
        print("Backup failed:", e)
        return "backup_failed"

    return "success"


if __name__ == "__main__":
    sync_matches()
