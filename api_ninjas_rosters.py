import os
import time
import sqlite3
import requests
import pandas as pd
from datetime import datetime, timezone

DB = "player_analytics.db"

KEY = os.getenv("API_NINJAS_KEY")
assert KEY, "API key unavailable"

URL = "https://api.api-ninjas.com/v1/soccerplayers"

with sqlite3.connect(DB) as conn:

    clubs = pd.read_sql_query(
        "SELECT * FROM api_ninjas_team_mapping",
        conn
    )

records = []
successful = []
failed = []

timestamp = datetime.now(timezone.utc).isoformat()

for index, club in clubs.iterrows():

    team_id = club["API Ninjas Team ID"]
    team_name = club["Team"]

    print(
        f'\n[{index + 1}/{len(clubs)}] {team_name}',
        flush=True
    )

    try:

        response = requests.get(
            URL,
            headers={"X-Api-Key": KEY},
            params={
                "league": "ucl",
                "team": team_id
            },
            timeout=30
        )

    except requests.RequestException:

        failed.append(team_name)
        print("Connection error")
        continue

    print("HTTP status:", response.status_code)

    if response.status_code in [401, 403, 429]:

        failed.append(team_name)
        print("Access or quota restriction. Stopping.")
        break

    if response.status_code != 200:

        failed.append(team_name)
        print(response.text[:200])
        time.sleep(2)
        continue

    data = response.json()

    if not isinstance(data, list) or not data:

        failed.append(team_name)
        print("No roster records returned")
        continue

    valid = [
        player for player in data
        if isinstance(player.get("team"), dict)
        and player["team"].get("team_id") == team_id
        and player.get("player_id")
        and player.get("name")
    ]

    if not valid or len(valid) != len(data):

        failed.append(team_name)
        print("Club identity validation failed")
        continue

    successful.append(team_name)

    for player in valid:

        records.append({
            "API Ninjas Player ID":
                player.get("player_id"),
            "API Ninjas Team ID": team_id,
            "Team": team_name,
            "Team Slug": club["Team Slug"],
            "Player": player.get("name"),
            "First Name": player.get("first_name"),
            "Last Name": player.get("last_name"),
            "Position Code": player.get("position"),
            "Club Shirt Number":
                player.get("jersey_number"),
            "Height CM": player.get("height_cm"),
            "Weight KG": player.get("weight_kg"),
            "Date of Birth": player.get("birth_date"),
            "Nationality": player.get("nationality"),
            "Roster Status": player.get("roster_status"),
            "Domestic League": player.get("league"),
            "Source": "API Ninjas",
            "Collected At": timestamp,
            "Verification Status":
                "Supplemental club roster"
        })

    print("Players:", len(valid))
    print("Heights:", sum(
        p.get("height_cm") is not None
        for p in valid
    ))
    print("Shirt numbers:", sum(
        p.get("jersey_number") is not None
        for p in valid
    ))

    if len(data) >= 50:
        print("Possible response limit: review coverage")

    time.sleep(2)

assert records, "No player records collected"

df = pd.DataFrame(records)

df = df.drop_duplicates(
    subset=[
        "API Ninjas Player ID",
        "API Ninjas Team ID"
    ]
).copy()

for field in [
    "Club Shirt Number",
    "Height CM",
    "Weight KG"
]:
    df[field] = pd.to_numeric(
        df[field],
        errors="coerce"
    )

with sqlite3.connect(DB) as conn:

    if len(successful) == 36:

        df.to_sql(
            "api_ninjas_rosters",
            conn,
            if_exists="replace",
            index=False
        )

        print("\nComplete collection saved")

    else:

        df.to_sql(
            "api_ninjas_rosters_partial",
            conn,
            if_exists="replace",
            index=False
        )

        print("\nPartial collection saved separately")

    print("\n=== COLLECTION SUMMARY ===")
    print("Successful clubs:", len(successful))
    print("Player records:", len(df))
    print("Unique player IDs:",
          df["API Ninjas Player ID"].nunique())

    for field in [
        "Club Shirt Number",
        "Height CM",
        "Weight KG",
        "Date of Birth",
        "Nationality",
        "Roster Status"
    ]:
        print(field + ":", df[field].notna().sum())

    print("\nFailed clubs:", failed)

    print("\n=== HAALAND RECORD ===")

    print(df[
        df["Player"].str.contains(
            "Haaland",
            case=False,
            na=False
        )
    ][[
        "Player",
        "Team",
        "Club Shirt Number",
        "Height CM",
        "Weight KG",
        "Roster Status"
    ]].to_string(index=False))

    print("\nDatabase integrity:",
          conn.execute(
              "PRAGMA integrity_check"
          ).fetchone()[0])

print("\nAPI NINJAS ROSTER COLLECTION COMPLETE")
