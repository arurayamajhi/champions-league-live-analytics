import sqlite3
import pandas as pd
import unicodedata


def normalize(name):
    text = unicodedata.normalize("NFKD", str(name))

    return "".join(
        c for c in text.lower()
        if c.isalnum()
        and not unicodedata.combining(c)
    )


with sqlite3.connect("player_analytics.db") as conn:

    old = pd.read_sql_query(
        "SELECT * FROM player_rosters",
        conn
    )

    new = pd.read_sql_query("""
        SELECT f.*, t.sportscore_slug AS team_slug
        FROM football_data_rosters f
        JOIN team_mapping t
        ON f."Team ID" = t.football_data_id
    """, conn)

    old["normalized_name"] = old["Player"].map(normalize)
    new["normalized_name"] = new["Player"].map(normalize)

    mappings = []
    unmatched = []
    ambiguous = []

    for _, player in new.iterrows():

        candidates = old[
            (old["Team Slug"] == player["team_slug"])
            & (
                old["normalized_name"]
                == player["normalized_name"]
            )
        ]

        if len(candidates) == 1:

            match = candidates.iloc[0]

            mappings.append({
                "football_data_id": int(player["Player ID"]),
                "team_slug": player["team_slug"],
                "player_name": player["Player"],
                "sportscore_slug": match["Player Slug"],
                "sportscore_name": match["Player"],
                "match_method": "Exact normalized name",
                "verification_status": "Candidate"
            })

        elif len(candidates) > 1:
            ambiguous.append(player["Player"])

        else:
            unmatched.append({
                "Player": player["Player"],
                "Team": player["Team"],
                "Player ID": player["Player ID"]
            })

    columns = [
        "football_data_id",
        "team_slug",
        "player_name",
        "sportscore_slug",
        "sportscore_name",
        "match_method",
        "verification_status"
    ]

    result = pd.DataFrame(mappings, columns=columns)

    result.to_sql(
        "player_identity_candidates",
        conn,
        if_exists="replace",
        index=False
    )

print("=== PLAYER IDENTITY RECONCILIATION ===")
print("Football-Data records:", len(new))
print("SportScore records:", len(old))
print("Exact name match candidates:", len(mappings))
print("Unmatched records:", len(unmatched))
print("Ambiguous matches:", len(ambiguous))

print("\n=== BARCELONA MATCH CANDIDATES ===")

print(result[
    result["team_slug"] == "fc-barcelona"
][[
    "player_name",
    "sportscore_name",
    "football_data_id"
]].to_string(index=False))

print("\n=== BARCELONA UNMATCHED PLAYERS ===")

for player in unmatched:
    if player["Team"] == "FC Barcelona":
        print(player["Player"])

print("\nPLAYER IDENTITY AUDIT COMPLETE")
