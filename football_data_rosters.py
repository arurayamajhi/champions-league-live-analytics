import os
import sqlite3
import requests
import pandas as pd
from datetime import datetime, timezone

URL = "https://api.football-data.org/v4/competitions/CL/teams"

response = requests.get(
    URL,
    headers={
        "X-Auth-Token": os.environ["FOOTBALL_DATA_API_KEY"]
    },
    params={"season": 2026},
    timeout=30
)

response.raise_for_status()
data = response.json()

assert data["season"]["startDate"].startswith("2026")
assert len(data["teams"]) == 36

records = []

for team in data["teams"]:

    squad = team.get("squad") or []

    for player in squad:

        if not player.get("id"):
            continue

        records.append({
            "Player ID": player["id"],
            "Player": player["name"],
            "Team ID": team["id"],
            "Team": team["name"],
            "Position": player.get("position"),
            "Date of Birth": player.get("dateOfBirth"),
            "Nationality": player.get("nationality"),
            "Season": "2026-27",
            "Source": "Football-Data.org",
            "Verification Status": "Provider supplied",
            "Collected At": datetime.now(
                timezone.utc
            ).isoformat()
        })

df = pd.DataFrame(records)

df = df.drop_duplicates(
    subset=["Player ID", "Team ID"]
)

assert df["Team ID"].nunique() == 36

with sqlite3.connect("player_analytics.db") as conn:

    df.to_sql(
        "football_data_rosters",
        conn,
        if_exists="replace",
        index=False
    )

    original = conn.execute(
        "SELECT COUNT(*) FROM player_rosters"
    ).fetchone()[0]

    integrity = conn.execute(
        "PRAGMA integrity_check"
    ).fetchone()[0]

print("=== FOOTBALL-DATA ROSTER IMPORT ===")
print("New provider records:", len(df))
print("Clubs represented:", df["Team ID"].nunique())
print("Unique player IDs:", df["Player ID"].nunique())
print("Original SportScore records preserved:", original)
print("Database integrity:", integrity)

print("\n=== POSSIBLE INCOMPLETE SQUADS ===")

sizes = df.groupby("Team").size()
print(sizes[sizes < 20].to_string())

print("\n=== PLAYERS ASSOCIATED WITH MULTIPLE CLUBS ===")

duplicates = df[
    df["Player ID"].duplicated(keep=False)
]

print(duplicates[[
    "Player ID", "Player", "Team"
]].to_string(index=False))

print("\nROSTER IMPORT COMPLETE")
