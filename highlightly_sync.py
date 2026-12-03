import os
import re
import sqlite3
import shutil
from pathlib import Path
from datetime import datetime, timezone

import requests

API_URL = "https://soccer.highlightly.net/matches"
LEAGUE_ID = 2486
SEASON = 2026
PAGE_SIZE = 100
DATABASE = "champions_league.db"


def get_matches():
    key = os.getenv("HIGHLIGHTLY_API_KEY", "").strip()

    if not key:
        raise RuntimeError("HIGHLIGHTLY_API_KEY is missing.")

    headers = {"x-rapidapi-key": key}
    all_matches = []
    offset = 0
    total = None

    session = requests.Session()

    while total is None or offset < total:
        params = {
            "leagueId": LEAGUE_ID,
            "season": SEASON,
            "limit": PAGE_SIZE,
            "offset": offset
        }

        response = session.get(
            API_URL,
            headers=headers,
            params=params,
            timeout=30
        )

        response.raise_for_status()
        payload = response.json()

        page = payload.get("data", [])
        pagination = payload.get("pagination", {})

        if total is None:
            total = pagination.get("totalCount", len(page))

        if not page:
            break

        all_matches.extend(page)
        print(f"Retrieved {len(all_matches)}/{total} matches")

        offset += len(page)

    return all_matches


def normalize_match(match):
    home = match.get("homeTeam") or {}
    away = match.get("awayTeam") or {}
    state = match.get("state") or {}
    score = state.get("score") or {}
    league = match.get("league") or {}

    description = state.get("description") or "Not started"
    normalized = description.lower()

    if normalized.startswith("finished") or normalized in (
        "ended", "after extra time", "after penalties"
    ):
        status = "finished"
    elif normalized in (
        "not started", "scheduled", "postponed",
        "cancelled", "canceled"
    ):
        status = "upcoming"
    else:
        status = "live"

    current_score = score.get("current")
    home_score = None
    away_score = None

    if isinstance(current_score, str):
        numbers = re.findall(r"\d+", current_score)
        if len(numbers) >= 2:
            home_score, away_score = map(int, numbers[:2])
    elif isinstance(current_score, dict):
        home_score = current_score.get("home")
        away_score = current_score.get("away")
    elif isinstance(current_score, (list, tuple)) and len(current_score) >= 2:
        home_score, away_score = current_score[:2]

    if home_score is None:
        home_score = score.get("home")
    if away_score is None:
        away_score = score.get("away")

    return {
        "match_id": str(match["id"]),
        "home": home.get("name"),
        "away": away.get("name"),
        "home_score": home_score,
        "away_score": away_score,
        "status": status,
        "status_text": description,
        "live_minute": state.get("clock"),
        "time": match.get("date"),
        "url": f"highlightly:match:{match['id']}",
        "home_team_id": home.get("id"),
        "away_team_id": away.get("id"),
        "round": match.get("round"),
        "season": league.get("season", SEASON),
        "league_id": league.get("id", LEAGUE_ID),
        "source": "Highlightly"
    }


def sync_matches():
    print("Connecting to Highlightly...")

    raw_matches = get_matches()
    matches = [normalize_match(m) for m in raw_matches]

    matches = [
        m for m in matches
        if m["home"] and m["away"] and m["time"]
    ]

    if not matches:
        raise RuntimeError("No valid fixtures returned. Database unchanged.")

    db_path = Path(DATABASE)

    if not db_path.exists():
        raise FileNotFoundError(f"{DATABASE} does not exist.")

    # Make a separate, timestamped backup before modifying the database.
    backup_dir = Path("backups")
    backup_dir.mkdir(exist_ok=True)

    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    backup_path = backup_dir / f"pre_highlightly_{timestamp}.db"

    shutil.copy2(db_path, backup_path)
    print(f"Database backup: {backup_path}")

    added = 0
    updated = 0

    with sqlite3.connect(DATABASE) as conn:
        conn.execute("PRAGMA busy_timeout = 30000")

        columns = {
            row[1] for row in conn.execute(
                "PRAGMA table_info(matches)"
            ).fetchall()
        }

        if not columns:
            raise RuntimeError("Existing matches table not found.")

        # Additive migration: never drop or replace existing columns.
        new_columns = {
            "highlightly_match_id": "TEXT",
            "home_team_id": "INTEGER",
            "away_team_id": "INTEGER",
            "round": "TEXT",
            "season": "INTEGER",
            "league_id": "INTEGER",
            "source": "TEXT"
        }

        for column, datatype in new_columns.items():
            if column not in columns:
                conn.execute(
                    f'ALTER TABLE matches ADD COLUMN "{column}" {datatype}'
                )

        conn.execute("""
            CREATE UNIQUE INDEX IF NOT EXISTS
            idx_matches_highlightly_id
            ON matches(highlightly_match_id)
            WHERE highlightly_match_id IS NOT NULL
        """)

        for match in matches:
            existing = conn.execute("""
                SELECT rowid
                FROM matches
                WHERE highlightly_match_id = ?
                   OR (
                       home = ?
                       AND away = ?
                       AND substr(time, 1, 10) = ?
                   )
                LIMIT 1
            """, (
                match["match_id"],
                match["home"],
                match["away"],
                match["time"][:10]
            )).fetchone()

            values = (
                match["home"],
                match["away"],
                match["home_score"],
                match["away_score"],
                match["status"],
                match["status_text"],
                match["live_minute"],
                match["time"],
                match["url"],
                match["match_id"],
                match["home_team_id"],
                match["away_team_id"],
                match["round"],
                match["season"],
                match["league_id"],
                match["source"]
            )

            if existing:
                conn.execute("""
                    UPDATE matches
                    SET home = ?,
                        away = ?,
                        home_score = ?,
                        away_score = ?,
                        status = ?,
                        status_text = ?,
                        live_minute = ?,
                        time = ?,
                        url = ?,
                        highlightly_match_id = ?,
                        home_team_id = ?,
                        away_team_id = ?,
                        round = ?,
                        season = ?,
                        league_id = ?,
                        source = ?
                    WHERE rowid = ?
                """, values + (existing[0],))
                updated += 1

            else:
                conn.execute("""
                    INSERT INTO matches (
                        home, away, home_score, away_score,
                        status, status_text, live_minute,
                        time, url, highlightly_match_id,
                        home_team_id, away_team_id,
                        round, season, league_id, source
                    )
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?,
                            ?, ?, ?, ?, ?, ?, ?)
                """, values)
                added += 1

        conn.commit()

    with sqlite3.connect(DATABASE) as conn:
        total = conn.execute(
            "SELECT COUNT(*) FROM matches"
        ).fetchone()[0]

        current = conn.execute("""
            SELECT COUNT(*) FROM matches
            WHERE source = 'Highlightly'
        """).fetchone()[0]

        finished = conn.execute("""
            SELECT COUNT(*) FROM matches
            WHERE source = 'Highlightly' AND status = 'finished'
        """).fetchone()[0]

        upcoming = conn.execute("""
            SELECT COUNT(*) FROM matches
            WHERE source = 'Highlightly' AND status = 'upcoming'
        """).fetchone()[0]

    print("\n" + "=" * 55)
    print("HIGHLIGHTLY SYNCHRONIZATION COMPLETE")
    print("=" * 55)
    print("Fixtures retrieved:", len(matches))
    print("New fixtures added:", added)
    print("Existing fixtures updated:", updated)
    print("Highlightly fixtures stored:", current)
    print("Completed:", finished)
    print("Upcoming:", upcoming)
    print("Total database records:", total)
    print("Backup:", backup_path)

    return "success"


if __name__ == "__main__":
    sync_matches()
