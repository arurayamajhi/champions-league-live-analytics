import sqlite3
import json
import pandas as pd
import unicodedata
import re

from player_dashboard import load_players

DB = "player_analytics.db"

POSITION_MAP = {
    "G": "Goalkeeper",
    "D": "Defender",
    "M": "Midfielder",
    "F": "Forward"
}

def tokens(value):

    if pd.isna(value):
        return []

    text = unicodedata.normalize(
        "NFKD", str(value).casefold()
    )

    text = "".join(
        c for c in text
        if not unicodedata.combining(c)
    )

    return re.findall(r"[a-z0-9]+", text)

def normalize(value):
    return "".join(tokens(value))

def number(value):

    try:
        return int(float(value))
    except (ValueError, TypeError, OverflowError):
        return None

NAME_COLUMNS = [
    "Player",
    "Candidate Full Name",
    "Supplemental Name",
    "UEFA Display Name",
    "API Ninjas Player",
    "Player Slug",
    "Provider Player Slug"
]

def similarity(a, b):

    if not a or not b:
        return 0

    if "".join(a) == "".join(b):
        return 100

    if len(a) >= 2 and len(b) >= 2:

        if a[-1] == b[-1]:

            first, second = sorted(
                [a[0], b[0]], key=len
            )

            if first == second:
                return 85

            if (
                len(first) <= 2
                and second.startswith(first)
            ):
                return 85

    if (
        set(a).issubset(set(b))
        or set(b).issubset(set(a))
    ):

        if min(len(a), len(b)) >= 2:
            return 80

        if len(min([a, b], key=len)[0]) >= 4:
            return 65

    return 0

def build_mapping():

    players = load_players().reset_index(drop=True)

    with sqlite3.connect(DB) as conn:

        payloads = conn.execute("""
            SELECT payload
            FROM sportscore_match_details
        """).fetchall()

    records = []

    for (payload,) in payloads:

        match = json.loads(payload)
        lineups = match.get("lineups") or {}

        for side in ["home", "away"]:

            for role in ["xi", "subs"]:

                for player in lineups.get(
                    side + "_" + role
                ) or []:

                    records.append({
                        "Historical Player": player.get("name"),
                        "Historical Slug": player.get("slug"),
                        "Team Slug": match.get(side + "_slug"),
                        "Historical Position": POSITION_MAP.get(
                            player.get("position")
                        ),
                        "Historical Number": player.get("number")
                    })

    history = pd.DataFrame(records).drop_duplicates(
        ["Historical Slug", "Team Slug"]
    )

    results = []
    pending = []

    for _, historical in history.iterrows():

        squad = players[
            players["Team Slug"].eq(
                historical["Team Slug"]
            )
        ]

        candidates = []

        for _, player in squad.iterrows():

            score = max(
                similarity(
                    tokens(historical.get(field)),
                    tokens(player.get(column))
                )
                for field in [
                    "Historical Player",
                    "Historical Slug"
                ]
                for column in NAME_COLUMNS
            )

            if not score:
                continue

            old_number = number(
                historical["Historical Number"]
            )

            new_number = number(
                player.get("Display Shirt Number")
            )

            same_number = (
                old_number is not None
                and new_number is not None
                and old_number == new_number
            )

            same_position = (
                player.get("Position")
                == historical["Historical Position"]
            )

            candidates.append({
                **historical.to_dict(),
                "Database Player": player["Player"],
                "Database Slug": player["Player Slug"],
                "Name Score": score,
                "Position Match": same_position,
                "Number Match": same_number
            })

        exact = [
            c for c in candidates
            if c["Name Score"] == 100
        ]

        supported = [
            c for c in candidates
            if c["Name Score"] >= 65
            and c["Position Match"]
            and c["Number Match"]
        ]

        if len(exact) == 1:

            chosen = exact[0]
            chosen["Match Status"] = "Exact normalized candidate"
            results.append(chosen)

        elif not exact and len(supported) == 1:

            chosen = supported[0]
            chosen["Match Status"] = "Supported alias candidate"
            results.append(chosen)

        else:

            pending.append(historical.to_dict())

    mapping = pd.DataFrame(results)

    conflicts = mapping.duplicated(
        ["Team Slug", "Database Slug"],
        keep=False
    )

    conflict_rows = mapping[conflicts].copy()

    mapping = mapping[~conflicts].copy()

    print("\n=== HISTORICAL MAPPING SUMMARY ===")
    print("Historical identities:", len(history))
    print("Nonconflicting candidates:", len(mapping))
    print("Duplicate target conflicts:", len(conflict_rows))
    print("Unresolved or held:", len(history) - len(mapping))

    print("\n=== MATCH METHODS ===")
    print(mapping["Match Status"].value_counts().to_string())

    print("\n=== SUPPORTED ALIAS CANDIDATES ===")

    aliases = mapping[
        mapping["Match Status"].eq(
            "Supported alias candidate"
        )
    ]

    print(aliases[[
        "Historical Player",
        "Database Player",
        "Team Slug",
        "Position Match",
        "Number Match"
    ]].to_string(index=False))

    print("\n=== DUPLICATE TARGET CONFLICTS ===")
    print(conflict_rows.to_string(index=False))

    print("\n=== COVERAGE ===")
    print(round(len(mapping) / len(history) * 100, 2), "%")

    assert not mapping.duplicated(
        ["Historical Slug", "Team Slug"]
    ).any()

    assert not mapping.duplicated(
        ["Database Slug", "Team Slug"]
    ).any()

    with sqlite3.connect(DB) as conn:

        mapping.to_sql(
            "historical_player_candidates",
            conn,
            if_exists="replace",
            index=False
        )

    print("\nCandidate mapping table saved.")
    print("Existing player profiles unchanged.")

if __name__ == "__main__":
    build_mapping()
