
import sqlite3
import pandas as pd


def get_historical_data():

    with sqlite3.connect("champions_league.db") as conn:

        matches = pd.read_sql_query(
            "SELECT * FROM matches WHERE status = 'finished'",
            conn
        )

    records = []

    for _, match in matches.iterrows():

        home_goals = int(match["home_score"])
        away_goals = int(match["away_score"])

        if home_goals > away_goals:
            home_points, away_points = 3, 0

        elif home_goals < away_goals:
            home_points, away_points = 0, 3

        else:
            home_points, away_points = 1, 1

        records.append({
            "Team": match["home"],
            "Opponent": match["away"],
            "Date": match["time"],
            "Venue": "Home",
            "Goals For": home_goals,
            "Goals Against": away_goals,
            "Points": home_points
        })

        records.append({
            "Team": match["away"],
            "Opponent": match["home"],
            "Date": match["time"],
            "Venue": "Away",
            "Goals For": away_goals,
            "Goals Against": home_goals,
            "Points": away_points
        })

    df = pd.DataFrame(records)

    df["Date"] = pd.to_datetime(df["Date"], utc=True)

    df = df.sort_values(["Team", "Date"])

    df["Match Number"] = df.groupby("Team").cumcount() + 1

    df["Cumulative Points"] = df.groupby("Team")[
        "Points"
    ].cumsum()

    df["Cumulative Goals"] = df.groupby("Team")[
        "Goals For"
    ].cumsum()

    df["Goal Difference"] = (
        df["Goals For"] - df["Goals Against"]
    )

    return df


if __name__ == "__main__":

    df = get_historical_data()

    print("HISTORICAL ANALYTICS COMPLETE")
    print("Total team match records:", len(df))
    print("Teams analyzed:", df["Team"].nunique())

    print("\nREAL MADRID HISTORICAL PERFORMANCE")

    print(
        df[df["Team"] == "Real Madrid"].to_string(index=False)
    )
