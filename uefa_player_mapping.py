import sqlite3
import pandas as pd
import unicodedata
import re


def normalize(name):
    text = unicodedata.normalize(
        "NFKD", str(name)
    )

    text = "".join(
        c for c in text
        if not unicodedata.combining(c)
    )

    return re.sub(
        r"[^a-z0-9]", "", text.lower()
    )


with sqlite3.connect("player_analytics.db") as conn:

    official = pd.read_sql_query("""
        SELECT
            s.*,
            m."Team Slug"
        FROM uefa_player_stats s
        JOIN uefa_team_mapping m
        ON s."UEFA Team ID" = m."UEFA Team ID"
        WHERE s.Season = '2026-27'
    """, conn)

    existing = pd.read_sql_query("""
        SELECT *
        FROM unified_rosters
    """, conn)

    official["Normalized Name"] = (
        official["Player"].map(normalize)
    )

    existing["Normalized Name"] = (
        existing["Player"].map(normalize)
    )

    results = []

    for _, player in official.iterrows():

        candidates = existing[
            (
                existing["Team Slug"]
                == player["Team Slug"]
            )
            & (
                existing["Normalized Name"]
                == player["Normalized Name"]
            )
            & (
                existing["Position"]
                == player["Position"]
            )
        ]

        result = {
            "UEFA Player ID": player["UEFA Player ID"],
            "UEFA Player": player["Player"],
            "Team Slug": player["Team Slug"],
            "Position": player["Position"],
            "Player Slug": None,
            "Existing Player": None,
            "Status": "Unmatched"
        }

        if len(candidates) == 1:
            match = candidates.iloc[0]

            result["Player Slug"] = match["Player Slug"]
            result["Existing Player"] = match["Player"]
            result["Status"] = "Exact candidate"

        elif len(candidates) > 1:
            result["Status"] = "Ambiguous"

        results.append(result)

    mapped = pd.DataFrame(results)

    valid = mapped["Player Slug"].notna()

    duplicate = (
        mapped.loc[valid, "Player Slug"]
        .duplicated(keep=False)
    )

    conflict_indexes = duplicate[duplicate].index

    mapped.loc[
        conflict_indexes, "Status"
    ] = "Identity conflict"

    assert len(mapped) == 720
    assert mapped["UEFA Player ID"].is_unique

    mapped.to_sql(
        "uefa_player_mapping",
        conn,
        if_exists="replace",
        index=False
    )

    print("=== PLAYER IDENTITY AUDIT ===")
    print("UEFA players:", len(mapped))

    print("\n=== MATCHING RESULTS ===")
    print(mapped["Status"].value_counts())

    print("\n=== EXACT CANDIDATE SAMPLE ===")
    print(mapped[
        mapped["Status"] == "Exact candidate"
    ][[
        "UEFA Player",
        "Existing Player",
        "Team Slug"
    ]].head(15).to_string(index=False))

    print("\n=== UNMATCHED PLAYER SAMPLE ===")
    print(mapped[
        mapped["Status"] == "Unmatched"
    ][[
        "UEFA Player",
        "Team Slug",
        "Position"
    ]].head(25).to_string(index=False))

    print("\nDatabase integrity:",
          conn.execute(
              "PRAGMA integrity_check"
          ).fetchone()[0])

print("\nUEFA PLAYER IDENTITY AUDIT COMPLETE")
