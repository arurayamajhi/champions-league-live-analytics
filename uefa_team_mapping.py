import sqlite3
import pandas as pd

UEFA_TEAM_MAP = {
    50129: "aek-athens",
    52280: "arsenal",
    52683: "aston-villa",
    50124: "atletico-madrid",
    52758: "borussia-dortmund",
    50080: "fc-barcelona",
    50037: "fc-bayern-munich",
    59333: "fk-bodoglimt",
    50043: "club-brugge",
    79946: "como",
    52692: "fenerbahce",
    52749: "feyenoord",
    50067: "galatasaray",
    50138: "inter-milan",
    63405: "lask-linz",
    2603790: "rb-leipzig",
    52277: "rc-lens",
    75797: "losc-lille",
    7889: "liverpool",
    52919: "manchester-city",
    52682: "manchester-united",
    50136: "napoli",
    50062: "psv-eindhoven",
    52747: "paris-saint-germain",
    50064: "fc-porto",
    52265: "real-betis",
    50051: "real-madrid",
    50137: "as-roma",
    52797: "slovan-bratislava",
    2609356: "sabah-baku",
    52707: "fc-shakhtar-donetsk",
    52498: "sk-slavia-praha",
    50149: "sporting-cp",
    50107: "vfb-stuttgart",
    52319: "viking",
    70691: "villarreal-cf"
}


def build_mapping():

    with sqlite3.connect("player_analytics.db") as conn:

        official = pd.read_sql_query("""
            SELECT DISTINCT
                "UEFA Team ID", Team
            FROM uefa_player_stats
        """, conn)

        existing = pd.read_sql_query("""
            SELECT DISTINCT
                Team, "Team Slug"
            FROM unified_rosters
        """, conn)

        assert len(UEFA_TEAM_MAP) == 36
        assert len(set(UEFA_TEAM_MAP.values())) == 36

        assert set(official["UEFA Team ID"]) == set(
            UEFA_TEAM_MAP.keys()
        )

        assert set(existing["Team Slug"]) == set(
            UEFA_TEAM_MAP.values()
        )

        official["Team Slug"] = official[
            "UEFA Team ID"
        ].map(UEFA_TEAM_MAP)

        official = official.rename(
            columns={"Team": "UEFA Team"}
        )

        mapped = official.merge(
            existing,
            on="Team Slug",
            how="left",
            validate="one_to_one"
        )

        assert len(mapped) == 36
        assert mapped["Team"].notna().all()

        mapped.to_sql(
            "uefa_team_mapping",
            conn,
            if_exists="replace",
            index=False
        )

        print("=== UEFA CLUB MAPPING ===")
        print(mapped.sort_values(
            "Team"
        ).to_string(index=False))

        print("\nMapped clubs:", len(mapped))
        print("Unmapped UEFA clubs: 0")
        print("Duplicate club mappings: 0")
        print("Database integrity:",
              conn.execute(
                  "PRAGMA integrity_check"
              ).fetchone()[0])

    print("\nUEFA CLUB MAPPING COMPLETE")


if __name__ == "__main__":
    build_mapping()
