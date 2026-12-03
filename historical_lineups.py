import sqlite3
import requests
import pandas as pd
import json
import time
from datetime import datetime, timezone

MATCH_DB = "champions_league.db"
PLAYER_DB = "player_analytics.db"

URL = "https://sportscore.com/api/widget/match/"

with sqlite3.connect(MATCH_DB) as conn:

    fixtures = pd.read_sql_query("""
        SELECT *
        FROM matches
        WHERE status = 'finished'
        ORDER BY time
    """, conn)

fixtures["match_id"] = (
    fixtures["url"]
    .str.rstrip("/")
    .str.split("/")
    .str[-1]
)

fixtures = fixtures.drop_duplicates(
    subset=["match_id"]
)

print("Historical matches:", len(fixtures))

with sqlite3.connect(PLAYER_DB) as conn:

    conn.execute("""
        CREATE TABLE IF NOT EXISTS
        sportscore_match_details (
            match_id TEXT PRIMARY KEY,
            home TEXT,
            away TEXT,
            kickoff TEXT,
            home_formation TEXT,
            away_formation TEXT,
            home_starters INTEGER,
            away_starters INTEGER,
            home_substitutes INTEGER,
            away_substitutes INTEGER,
            confirmed INTEGER,
            incidents INTEGER,
            payload TEXT,
            collected_at TEXT,
            source TEXT
        )
    """)

    existing = {
        row[0]
        for row in conn.execute("""
            SELECT match_id
            FROM sportscore_match_details
            WHERE confirmed = 1
            AND home_starters = 11
            AND away_starters = 11
        """)
    }

print("Previously collected:", len(existing))

saved = 0
failed = []
skipped = 0

for index, (_, fixture) in enumerate(
    fixtures.iterrows(), start=1
):

    match_id = fixture["match_id"]

    if match_id in existing:
        skipped += 1
        continue

    print(
        f'\n[{index}/{len(fixtures)}] '
        f'{fixture["home"]} vs {fixture["away"]}',
        flush=True
    )

    try:

        response = requests.get(
            URL,
            params={
                "sport": "football",
                "id": match_id
            },
            timeout=30
        )

        print("HTTP status:", response.status_code)

        if response.status_code in [401, 403, 429]:

            print("Access or quota restriction.")
            print("Collection stopped safely.")
            failed.append(match_id)
            break

        if response.status_code != 200:

            failed.append(match_id)
            continue

        match = response.json().get("match", {})

        if (
            match.get("id") != match_id
            or match.get("home") != fixture["home"]
            or match.get("away") != fixture["away"]
            or match.get("status") != "finished"
        ):

            print("Match identity validation failed")
            failed.append(match_id)
            continue

        lineups = match.get("lineups") or {}

        home = lineups.get("home_xi") or []
        away = lineups.get("away_xi") or []

        home_subs = lineups.get("home_subs") or []
        away_subs = lineups.get("away_subs") or []

        incidents = match.get("incidents") or []

        confirmed = int(
            lineups.get("confirmed") is True
        )

        payload = {
            "id": match_id,
            "home": match.get("home"),
            "away": match.get("away"),
            "home_slug": match.get("home_slug"),
            "away_slug": match.get("away_slug"),
            "home_score": match.get("home_score"),
            "away_score": match.get("away_score"),
            "time": match.get("time"),
            "venue": match.get("venue"),
            "referee": match.get("referee"),
            "lineups": lineups,
            "incidents": incidents
        }

        with sqlite3.connect(PLAYER_DB) as conn:

            conn.execute("""
                INSERT OR REPLACE INTO
                sportscore_match_details
                VALUES (
                    ?, ?, ?, ?, ?, ?, ?, ?,
                    ?, ?, ?, ?, ?, ?, ?
                )
            """, (
                match_id,
                match.get("home"),
                match.get("away"),
                match.get("time"),
                lineups.get("home_formation"),
                lineups.get("away_formation"),
                len(home),
                len(away),
                len(home_subs),
                len(away_subs),
                confirmed,
                len(incidents),
                json.dumps(
                    payload,
                    ensure_ascii=False
                ),
                datetime.now(
                    timezone.utc
                ).isoformat(),
                "SportScore"
            ))

        saved += 1

        print("Home starters:", len(home))
        print("Away starters:", len(away))
        print("Confirmed:", bool(confirmed))
        print("Incidents:", len(incidents))
        print("Saved successfully")

    except (
        requests.RequestException,
        ValueError,
        TypeError
    ) as error:

        print("Collection error:", type(error).__name__)
        failed.append(match_id)

    finally:
        time.sleep(3)

with sqlite3.connect(PLAYER_DB) as conn:

    details = pd.read_sql_query(
        "SELECT * FROM sportscore_match_details",
        conn
    )

    complete = details[
        details["confirmed"].eq(1)
        & details["home_starters"].eq(11)
        & details["away_starters"].eq(11)
    ]

    print("\n=== HISTORICAL LINEUP SUMMARY ===")
    print("Historical fixtures:", len(fixtures))
    print("New records saved:", saved)
    print("Previously collected:", skipped)
    print("Total saved matches:", len(details))
    print("Complete confirmed lineups:", len(complete))
    print("Starting player records:",
          details["home_starters"].sum()
          + details["away_starters"].sum())
    print("Substitute records:",
          details["home_substitutes"].sum()
          + details["away_substitutes"].sum())
    print("Total incidents:", details["incidents"].sum())
    print("Failed requests:", len(failed))

    print("\n=== FORMATION DISTRIBUTION ===")

    formations = pd.concat([
        complete["home_formation"],
        complete["away_formation"]
    ])

    print(formations.value_counts().to_string())

    print("\nDatabase integrity:",
          conn.execute(
              "PRAGMA integrity_check"
          ).fetchone()[0])

print("\nHISTORICAL LINEUP COLLECTION COMPLETE")
