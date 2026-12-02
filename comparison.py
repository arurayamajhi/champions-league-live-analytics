import sqlite3
import pandas as pd


def get_comparison_data():
    with sqlite3.connect("champions_league.db") as conn:
        df = pd.read_sql_query(
            "SELECT * FROM team_standings", conn
        )

    metrics = {
        "Goals Per Game": True,
        "Conceded Per Game": False,
        "Win Percentage": True,
        "Points Per Game": True,
        "Points Efficiency": True,
        "Goal Difference": True
    }

    for metric, higher_is_better in metrics.items():
        df[f"{metric} Score"] = (
            df[metric].rank(
                pct=True,
                ascending=higher_is_better
            ) * 100
        ).round(1)

    return df.sort_values("Position")


def compare_teams(team_a, team_b):
    df = get_comparison_data()

    selected = df[
        df["Team"].isin([team_a, team_b])
    ]

    columns = [
        "Team",
        "Position",
        "Played",
        "Wins",
        "Draws",
        "Losses",
        "Points",
        "Goals For",
        "Goals Against",
        "Goal Difference",
        "Win Percentage",
        "Goals Per Game",
        "Conceded Per Game",
        "Points Per Game",
        "Points Efficiency"
    ]

    return selected[columns]


if __name__ == "__main__":
    df = get_comparison_data()

    print("Team comparison engine ready")
    print(f"Total teams available: {len(df)}")

    print(
        compare_teams(
            "Real Madrid",
            "Paris Saint Germain"
        ).to_string(index=False)
    )