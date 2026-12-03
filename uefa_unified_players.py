import sqlite3
import pandas as pd
from pathlib import Path

with sqlite3.connect("player_analytics.db") as conn:

    stats = pd.read_sql_query("""
        SELECT s.*, m."Team Slug",
               m.Team AS "Dashboard Team"
        FROM uefa_player_stats s
        JOIN uefa_team_mapping m
        ON s."UEFA Team ID" = m."UEFA Team ID"
        WHERE s.Season = '2026-27'
    """, conn)

    exact = pd.read_sql_query("""
        SELECT *
        FROM uefa_player_mapping
        WHERE Status = 'Exact candidate'
    """, conn)

    advanced = pd.read_sql_query("""
        SELECT *
        FROM uefa_advanced_candidates
        WHERE Status = 'Short-name candidate'
    """, conn)

    candidates = pd.concat(
        [exact, advanced],
        ignore_index=True
    )

    assert candidates["UEFA Player ID"].is_unique
    assert candidates["Player Slug"].is_unique

    candidates = candidates[[
        "UEFA Player ID",
        "Existing Player",
        "Player Slug",
        "Status"
    ]].rename(columns={
        "Existing Player": "Candidate Full Name",
        "Player Slug": "Provider Player Slug",
        "Status": "Identity Match Status"
    })

    players = stats.merge(
        candidates,
        on="UEFA Player ID",
        how="left",
        validate="one_to_one"
    )

    players["Identity Match Status"] = (
        players["Identity Match Status"]
        .fillna("UEFA identity only")
    )

    players["UEFA Display Name"] = players["Player"]

    players["Team"] = players["Dashboard Team"]

    players["Player Slug"] = players[
        "UEFA Player ID"
    ].map(lambda pid: f"uefa-{int(pid)}")

    players["Source"] = "UEFA"

    players["Verification Status"] = (
        "Official UEFA statistics snapshot"
    )

    def local_image(row):
        value = row["Local Portrait"]

        if pd.isna(value):
            return None

        expected = Path(
            "assets/uefa_portraits"
        ) / f'{int(row["UEFA Player ID"])}.jpg'

        if Path(value) == expected and expected.is_file():
            return str(expected)

        return None

    players["Player Image"] = players.apply(
        local_image,
        axis=1
    )

    players["Goals per 90"] = (
        players["Goals"] * 90
        / players["Minutes Played"].where(
            players["Minutes Played"] > 0
        )
    ).round(2)

    players["Assists per 90"] = (
        players["Assists"] * 90
        / players["Minutes Played"].where(
            players["Minutes Played"] > 0
        )
    ).round(2)

    players["Goal Contributions"] = (
        players["Goals"] + players["Assists"]
    )

    assert len(players) == 720
    assert players["Player Slug"].is_unique
    assert players["Team Slug"].nunique() == 36

    players.to_sql(
        "uefa_unified_players",
        conn,
        if_exists="replace",
        index=False
    )

    print("=== UEFA UNIFIED PLAYER DATASET ===")
    print("Players:", len(players))
    print("Clubs:", players["Team Slug"].nunique())
    print("Local headshots:",
          players["Player Image"].notna().sum())
    print("Supplemental name candidates:",
          players["Candidate Full Name"].notna().sum())

    print("\n=== IDENTITY STATUS ===")
    print(players[
        "Identity Match Status"
    ].value_counts())

    print("\n=== ANALYTICS COVERAGE ===")

    for column in [
        "Minutes Played",
        "Matches Played",
        "Goals",
        "Assists",
        "Goals per 90",
        "Assists per 90",
        "Goal Contributions",
        "Distance KM",
        "Top Speed KMH"
    ]:
        print(column + ":",
              players[column].notna().sum())

    print("\nDatabase integrity:",
          conn.execute(
              "PRAGMA integrity_check"
          ).fetchone()[0])

print("\nUEFA UNIFIED DATASET COMPLETE")
