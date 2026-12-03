import sqlite3
import pandas as pd

from datetime import date

DB = "player_analytics.db"

with sqlite3.connect(DB) as conn:

    new = pd.read_sql_query("""
        SELECT f.*,
               t.sportscore_slug AS "Team Slug",
               t.display_name AS "Display Team"
        FROM football_data_rosters f
        JOIN team_mapping t
        ON f."Team ID" = t.football_data_id
    """, conn)

    old = pd.read_sql_query(
        "SELECT * FROM player_rosters",
        conn
    )

    conflicts = new[
        new["Player ID"].duplicated(keep=False)
    ]

    new = new[
        ~new["Player ID"].isin(conflicts["Player ID"])
    ].copy()

    new = new[new["Team ID"] != 7509].copy()

    today = date.today()

    def calculate_age(dob):
        try:
            birth = date.fromisoformat(str(dob)[:10])
            return today.year - birth.year - (
                (today.month, today.day)
                < (birth.month, birth.day)
            )
        except (ValueError, TypeError):
            return None

    positions = {
        "Defence": "Defender",
        "Midfield": "Midfielder",
        "Offence": "Forward"
    }

    roster = pd.DataFrame({
        "Team": new["Display Team"],
        "Team Slug": new["Team Slug"],
        "Player": new["Player"],
        "Player Slug": new["Player ID"].map(
            lambda x: f"fd-{int(x)}"
        ),
        "Position": new["Position"].replace(positions),
        "Position Code": None,
        "Age": new["Date of Birth"].map(calculate_age),
        "Nationality": new["Nationality"],
        "Height CM": None,
        "Player Image": None,
        "Country Logo": None,
        "Source": "Football-Data.org",
        "Collected At": new["Collected At"],
        "Verification Status": "Provider supplied"
    })

    fallback = old[
        old["Team Slug"] == "slovan-bratislava"
    ].copy()

    fallback["Player Image"] = None
    fallback["Verification Status"] = (
        "Unverified fallback roster"
    )

    roster = pd.concat(
        [roster, fallback],
        ignore_index=True
    )

    roster = roster.drop_duplicates(
        subset=["Team Slug", "Player Slug"]
    )

    assert roster["Team"].nunique() == 36

    roster.to_sql(
        "unified_rosters",
        conn,
        if_exists="replace",
        index=False
    )

    print("=== IMPROVED ROSTER DATABASE ===")
    print("Player records:", len(roster))
    print("Clubs represented:", roster["Team"].nunique())
    print("Conflicting records excluded:", len(conflicts))

    print("\n=== RECORDS BY SOURCE ===")
    print(roster["Source"].value_counts())

    print("\n=== BARCELONA ROSTER ===")

    print(roster[
        roster["Team"] == "FC Barcelona"
    ][["Player", "Position", "Age"]].to_string(index=False))

    print("\nDatabase integrity:", conn.execute(
        "PRAGMA integrity_check"
    ).fetchone()[0])

    print("UNIFIED ROSTER DATABASE CREATED")
