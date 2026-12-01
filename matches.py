
import requests
import pandas as pd
import sqlite3
import time

base_url = "https://sportscore.com/api/widget/"

response = requests.get(
    base_url + "standings/",
    params={
        "sport": "football",
        "slug": "uefa-champions-league"
    },
    timeout=30
)

response.raise_for_status()

teams = response.json()["tables"][0]["rows"]

all_matches = []
failed_teams = []

for i, team in enumerate(teams, start=1):

    print(f"Collecting {i}/{len(teams)}: {team['team']}")

    try:
        params = {
            "sport": "football",
            "slug": team["team_slug"],
            "limit": 30
        }

        response = requests.get(
            base_url + "team/",
            params=params,
            timeout=30
        )

        if response.status_code == 429:

            retry_after = response.headers.get(
                "Retry-After", "60"
            )

            delay = max(60, int(retry_after)) if retry_after.isdigit() else 60

            print(f"Rate limit reached. Retrying in {delay} seconds...")

            time.sleep(delay)

            response = requests.get(
                base_url + "team/",
                params=params,
                timeout=30
            )

        response.raise_for_status()

        matches = response.json()["matches"]

        for match in matches:
            if (
                match.get("competition_slug")
                == "uefa-champions-league"
                and "2026-09-01" <= match["time"][:10]
                <= "2027-06-30"
            ):
                all_matches.append(match)

    except Exception as e:
        failed_teams.append(team["team"])
        print(f"Error: {e}")

    time.sleep(3)

if not all_matches:
    raise ValueError("No match data retrieved")

df = pd.DataFrame(all_matches)

df = df.drop_duplicates(subset=["url"], keep="last")

df = df[[
    "home", "away", "home_score",
    "away_score", "status", "status_text",
    "live_minute", "time", "url"
]]

conn = sqlite3.connect("champions_league.db")

# Preserve previously collected match data

try:
    existing = pd.read_sql_query(
        "SELECT * FROM matches", conn
    )

    df = pd.concat([existing, df], ignore_index=True)

    df = df.drop_duplicates(
        subset=["url"], keep="last"
    )

except pd.errors.DatabaseError:
    pass

df = df.sort_values("time", ascending=False)

df.to_sql(
    "matches",
    conn,
    if_exists="replace",
    index=False
)

conn.close()

print("\nMATCH COLLECTION COMPLETE")
print("Unique matches:", len(df))
print("Completed matches:", (df["status"] == "finished").sum())
print("Upcoming matches:", (df["status"] == "upcoming").sum())
print("Failed teams:", failed_teams)

print("\nMATCH DATABASE SAVED")
