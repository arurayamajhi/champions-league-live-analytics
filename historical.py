
import sqlite3
from pathlib import Path

import pandas as pd


DB_PATH = Path(__file__).resolve().parent / "champions_league.db"


def get_historical_data():

    with sqlite3.connect(DB_PATH) as conn:
        matches = pd.read_sql_query(
    """
    SELECT *
    FROM matches
    WHERE LOWER(status) = 'finished'
   AND source = 'Highlightly' 
    """,
    conn
)

    if matches.empty:
        return pd.DataFrame()

    # Clean numeric values
    matches["home_score"] = pd.to_numeric(
        matches["home_score"], errors="coerce"
    )
    matches["away_score"] = pd.to_numeric(
        matches["away_score"], errors="coerce"
    )

    matches = matches.dropna(
        subset=["home", "away", "time",
                "home_score", "away_score"]
    ).copy()

    matches["home_score"] = matches["home_score"].astype(int)
    matches["away_score"] = matches["away_score"].astype(int)

    # Handle different ISO timestamp formats
    matches["Date"] = pd.to_datetime(
        matches["time"],
        format="mixed",
        utc=True,
        errors="coerce"
    )

    matches = matches.dropna(subset=["Date"])

    # Avoid duplicate fixtures if they appear in future updates
    if "url" in matches.columns:
        matches = matches.drop_duplicates(
            subset=["url"], keep="last"
        )

    # Infer matchdays for records without round metadata
    unique_dates = sorted(matches["Date"].dt.date.unique())

    date_to_matchday = {}
    matchday = 1
    previous_date = None

    for current_date in unique_dates:

        if previous_date is not None:
            gap = (current_date - previous_date).days

            if gap > 2:
                matchday += 1

        date_to_matchday[current_date] = matchday
        previous_date = current_date

    matches["Inferred Matchday"] = (
        matches["Date"].dt.date.map(date_to_matchday)
    )

    # Use actual round metadata whenever available
    if "round" in matches.columns:

        actual_round = (
            matches["round"]
            .astype("string")
            .str.extract(r"(\d+)", expand=False)
        )

        actual_round = pd.to_numeric(
            actual_round, errors="coerce"
        )

        matches["Matchday"] = actual_round.fillna(
            matches["Inferred Matchday"]
        ).astype(int)

    else:
        matches["Matchday"] = (
            matches["Inferred Matchday"].astype(int)
        )

    records = []

    for _, match in matches.iterrows():

        home = match["home"]
        away = match["away"]

        hg = match["home_score"]
        ag = match["away_score"]

        if hg > ag:
            home_result, away_result = "W", "L"
            home_points, away_points = 3, 0

        elif hg < ag:
            home_result, away_result = "L", "W"
            home_points, away_points = 0, 3

        else:
            home_result, away_result = "D", "D"
            home_points, away_points = 1, 1

        common = {
            "Date": match["Date"],
            "Matchday": match["Matchday"],
        }

        records.append({
            **common,
            "Team": home,
            "Opponent": away,
            "Venue": "Home",
            "Goals For": hg,
            "Goals Against": ag,
            "Points": home_points,
            "Result": home_result,
            "Wins": int(home_result == "W"),
            "Draws": int(home_result == "D"),
            "Losses": int(home_result == "L"),
        })

        records.append({
            **common,
            "Team": away,
            "Opponent": home,
            "Venue": "Away",
            "Goals For": ag,
            "Goals Against": hg,
            "Points": away_points,
            "Result": away_result,
            "Wins": int(away_result == "W"),
            "Draws": int(away_result == "D"),
            "Losses": int(away_result == "L"),
        })

    df = pd.DataFrame(records)

    df = df.sort_values(
        ["Team", "Date", "Opponent"]
    ).reset_index(drop=True)

    # Cumulative team performance
    grouped = df.groupby("Team")

    df["Match Number"] = grouped.cumcount() + 1
    df["Cumulative Points"] = grouped["Points"].cumsum()
    df["Cumulative Goals"] = grouped["Goals For"].cumsum()

    df["Cumulative Goals Against"] = (
        grouped["Goals Against"].cumsum()
    )

    df["Goal Difference"] = (
        df["Goals For"] - df["Goals Against"]
    )

    df["Cumulative Goal Difference"] = (
        df["Cumulative Goals"]
        - df["Cumulative Goals Against"]
    )

    return df


def get_team_summary():

    df = get_historical_data()

    if df.empty:
        return pd.DataFrame()

    summary = df.groupby("Team").agg(
        Played=("Team", "size"),
        Wins=("Wins", "sum"),
        Draws=("Draws", "sum"),
        Losses=("Losses", "sum"),
        Goals_For=("Goals For", "sum"),
        Goals_Against=("Goals Against", "sum"),
        Points=("Points", "sum")
    ).reset_index()

    summary["Goal_Difference"] = (
        summary["Goals_For"] - summary["Goals_Against"]
    )

    summary["Points_Per_Game"] = (
        summary["Points"] / summary["Played"]
    ).round(2)

    summary = summary.sort_values(
        ["Points", "Goal_Difference", "Goals_For"],
        ascending=[False, False, False]
    ).reset_index(drop=True)

    summary["Position"] = summary.index + 1

    return summary


def get_home_away_summary():

    df = get_historical_data()

    if df.empty:
        return pd.DataFrame()

    summary = df.groupby(
        ["Team", "Venue"]
    ).agg(
        Played=("Team", "size"),
        Wins=("Wins", "sum"),
        Draws=("Draws", "sum"),
        Losses=("Losses", "sum"),
        Goals_For=("Goals For", "sum"),
        Goals_Against=("Goals Against", "sum"),
        Points=("Points", "sum")
    ).reset_index()

    summary["Goal_Difference"] = (
        summary["Goals_For"] - summary["Goals_Against"]
    )

    return summary


def get_matchday_standings():

    df = get_historical_data()

    if df.empty:
        return pd.DataFrame()

    standings = []

    for matchday in sorted(df["Matchday"].unique()):

        completed = df[df["Matchday"] <= matchday]

        table = completed.groupby("Team").agg(
            Played=("Team", "size"),
            Wins=("Wins", "sum"),
            Draws=("Draws", "sum"),
            Losses=("Losses", "sum"),
            Goals_For=("Goals For", "sum"),
            Goals_Against=("Goals Against", "sum"),
            Points=("Points", "sum")
        ).reset_index()

        table["Goal_Difference"] = (
            table["Goals_For"] - table["Goals_Against"]
        )

        table = table.sort_values(
            ["Points", "Goal_Difference", "Goals_For"],
            ascending=[False, False, False]
        ).reset_index(drop=True)

        table["Position"] = table.index + 1
        table["Matchday"] = matchday

        standings.append(table)

    return pd.concat(
        standings, ignore_index=True
    )


if __name__ == "__main__":

    history = get_historical_data()
    teams = get_team_summary()
    home_away = get_home_away_summary()
    standings = get_matchday_standings()

    print("\n========== HISTORICAL ANALYTICS ==========")

    print("Team match records:", len(history))
    print("Teams analyzed:", history["Team"].nunique())

    print("\n========== CURRENT HISTORICAL STANDINGS ==========")
    print(teams.to_string(index=False))

    print("\n========== HOME AND AWAY PERFORMANCE ==========")
    print(home_away.to_string(index=False))

    print("\n========== MATCHDAY STANDINGS ==========")

    if not standings.empty:
        latest = standings["Matchday"].max()

        print(
            standings[
                standings["Matchday"] == latest
            ].to_string(index=False)
        )

    print("\nHISTORICAL ANALYTICS COMPLETE")
