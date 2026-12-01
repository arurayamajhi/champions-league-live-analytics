
import requests
import json
import time

teams = ["lask-linz", "aek-athens"]

for team in teams:

    print("\nChecking:", team)

    response = requests.get(
        "https://sportscore.com/api/widget/team/",
        params={
            "sport": "football",
            "slug": team,
            "limit": 50
        },
        timeout=30
    )

    print("Status Code:", response.status_code)

    if response.status_code == 429:
        print("Rate limit reached. Try again later.")
        break

    response.raise_for_status()

    data = response.json()

    matches = [
        match for match in data["matches"]
        if match.get("competition_slug")
        == "uefa-champions-league"
    ]

    print("Champions League matches:", len(matches))

    for match in matches:
        print(
            match["time"][:10],
            match["home"],
            match["home_score"],
            "-",
            match["away_score"],
            match["away"],
            "|",
            match["status"]
        )

    time.sleep(3)
