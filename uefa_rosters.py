import sqlite3
import pandas as pd
import sys

from pathlib import Path


def import_roster(csv_path):

    df = pd.read_csv(csv_path)

    assert df["Season"].eq("2026-27").all()
    assert df["UEFA Team ID"].nunique() == 1
    assert df["UEFA Player ID"].is_unique
    assert df["Player"].notna().all()
    assert df["Source"].eq("UEFA").all()
    assert len(df) >= 11

    with sqlite3.connect("player_analytics.db") as conn:

        exists = conn.execute("""
            SELECT COUNT(*)
            FROM sqlite_master
            WHERE type = 'table'
            AND name = 'uefa_rosters'
        """).fetchone()[0]

        if exists:
            existing = pd.read_sql_query(
                "SELECT * FROM uefa_rosters", conn
            )

            existing = existing[
                ~(
                    existing["UEFA Team ID"].isin(
                        df["UEFA Team ID"]
                    )
                    & existing["Season"].eq("2026-27")
                )
            ]

            combined = pd.concat(
                [existing, df], ignore_index=True
            )

        else:
            combined = df.copy()

        assert not combined.duplicated(
            subset=[
                "UEFA Player ID",
                "UEFA Team ID",
                "Season"
            ]
        ).any()

        combined.to_sql(
            "uefa_rosters",
            conn,
            if_exists="replace",
            index=False
        )

        print("=== UEFA ROSTER IMPORT ===")
        print("Club:", df["Team"].iloc[0])
        print("Players imported:", len(df))
        print("Total UEFA records:", len(combined))
        print("UEFA clubs imported:",
              combined["UEFA Team ID"].nunique())

        print("\n=== POSITION DISTRIBUTION ===")
        print(df["Position"].value_counts())

        print("\n=== STATISTICS COVERAGE ===")

        for field in [
            "Matches Played",
            "Goals",
            "Goals Conceded",
            "Player Image"
        ]:
            print(field + ":", df[field].notna().sum())

        print("\nProvisional records preserved:",
              conn.execute(
                  "SELECT COUNT(*) FROM unified_rosters"
              ).fetchone()[0])

        print("Database integrity:",
              conn.execute(
                  "PRAGMA integrity_check"
              ).fetchone()[0])

    print("UEFA ROSTER IMPORT COMPLETE")


if __name__ == "__main__":
    import_roster(Path(sys.argv[1]))
