import requests
import sqlite3
import pandas as pd
import time
from datetime import datetime, timezone

BASE = "https://sportscore.com/api/widget/"
DB = "player_analytics.db"

response = requests.get(
    BASE + "standings/",
    params={
        "sport": "football",
        "slug": "uefa-champions-league"
    },
    timeout=30
)

response.raise_for_status()
teams = response.json()["tables"][0]["rows"]

assert len(teams) == 36
assert len({t["team_slug"] for t in teams}) == 36

import sys

force_refresh = "--refresh" in sys.argv

existing_slugs = set()

if not force_refresh:
    try:
        with sqlite3.connect(DB) as conn:
            existing_slugs = {
                row[0] for row in conn.execute(
                    'SELECT DISTINCT "Team Slug" FROM player_rosters'
                )
            }
    except sqlite3.OperationalError:
        pass

print("Previously collected clubs:", len(existing_slugs))

teams = [
    team for team in teams
    if team["team_slug"] not in existing_slugs
]

print("Clubs requiring collection:", len(teams))

if not teams:
    print("All club rosters already collected.")
    sys.exit(0)

players = []
failed = []
collected = []

print("=== CHAMPIONS LEAGUE PLAYER COLLECTION ===")

for i, team in enumerate(teams, 1):

    name = team["team"]
    slug = team["team_slug"]

    try:
        response = requests.get(
            BASE + "team/",
            params={
                "sport": "football",
                "slug": slug,
                "limit": 30
            },
            timeout=30
        )

        if response.status_code == 429:
            print("Rate limited. Stopping safely.")
            failed.extend(
                t["team"] for t in teams[i-1:]
            )
            break

        response.raise_for_status()

        data = response.json()
        squad = data.get("squad", [])

        if not squad:
            raise ValueError("Empty squad")

        records = []

        for player in squad:

            if not player.get("slug"):
                continue

            records.append({
                "Team": name,
                "Team Slug": slug,
                "Player": player.get("name"),
                "Player Slug": player.get("slug"),
                "Position": player.get("position"),
                "Position Code": player.get("position_code"),
                "Age": player.get("age"),
                "Nationality": player.get("country"),
                "Height CM": player.get("height_cm"),
                "Player Image": player.get("logo"),
                "Country Logo": player.get("country_logo"),
                "Source": "SportScore",
                "Collected At": datetime.now(
                    timezone.utc
                ).isoformat()
            })

        if not records:
            raise ValueError("No valid player records")

        players.extend(records)
        collected.append(slug)

        print(
            f"{i}/{len(teams)} | {name} | "
            f"{len(records)} player records"
        )

    except Exception as e:
        failed.append(name)
        print(f"{name}: ERROR - {e}")

    time.sleep(3)

if not players:
    raise RuntimeError("No player data collected")

df = pd.DataFrame(players)

df = df.replace(r"^\s*$", None, regex=True)

df = df.drop_duplicates(
    subset=["Team Slug", "Player Slug"],
    keep="last"
)

with sqlite3.connect(DB) as conn:

    exists = conn.execute("""
        SELECT COUNT(*) FROM sqlite_master
        WHERE type = 'table'
        AND name = 'player_rosters'
    """).fetchone()[0]

    if exists:
        existing = pd.read_sql_query(
            "SELECT * FROM player_rosters", conn
        )

        existing = existing[
            ~existing["Team Slug"].isin(collected)
        ]

        df = pd.concat(
            [existing, df],
            ignore_index=True
        )

    df.to_sql(
        "player_rosters",
        conn,
        if_exists="replace",
        index=False
    )

    integrity = conn.execute(
        "PRAGMA integrity_check"
    ).fetchone()[0]

print("\n=== PLAYER DATABASE RESULTS ===")

print("Player records:", len(df))
print("Clubs represented:", df["Team"].nunique())
print("Clubs refreshed:", len(collected))
print("Unique player slugs:", df["Player Slug"].nunique())
print("Failed clubs:", failed)
print("Database integrity:", integrity)

print("\n=== PLAYERS BY POSITION ===")
print(df["Position"].value_counts())

print("\n=== SQUAD SIZE BY CLUB ===")
print(df.groupby("Team").size().sort_values())

print("\n=== DATA COMPLETENESS ===")

for field in ["Age", "Nationality", "Height CM", "Player Image"]:
    coverage = df[field].notna().mean() * 100
    print(f"{field}: {coverage:.1f}%")

print("\nPLAYER DATABASE SAVED")
