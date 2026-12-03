import sqlite3

TEAM_MAP = {
    4: "borussia-dortmund",
    5: "fc-bayern-munich",
    10: "vfb-stuttgart",
    57: "arsenal",
    58: "aston-villa",
    64: "liverpool",
    65: "manchester-city",
    66: "manchester-united",
    78: "atletico-madrid",
    81: "fc-barcelona",
    86: "real-madrid",
    90: "real-betis",
    94: "villarreal-cf",
    100: "as-roma",
    108: "inter-milan",
    113: "napoli",
    498: "sporting-cp",
    503: "fc-porto",
    521: "losc-lille",
    524: "paris-saint-germain",
    546: "rc-lens",
    610: "galatasaray",
    613: "fenerbahce",
    674: "psv-eindhoven",
    675: "feyenoord",
    721: "rb-leipzig",
    851: "club-brugge",
    930: "sk-slavia-praha",
    1887: "fc-shakhtar-donetsk",
    1899: "aek-athens",
    2016: "lask-linz",
    5720: "viking",
    5721: "fk-bodoglimt",
    7397: "como",
    7509: "slovan-bratislava",
    10233: "sabah-baku"
}


def create_team_mapping():

    with sqlite3.connect("player_analytics.db") as conn:

        sportscore = dict(conn.execute("""
            SELECT DISTINCT "Team Slug", "Team"
            FROM player_rosters
        """).fetchall())

        football_data = dict(conn.execute("""
            SELECT DISTINCT "Team ID", "Team"
            FROM football_data_rosters
        """).fetchall())

        assert len(TEAM_MAP) == 36
        assert set(TEAM_MAP) == set(football_data)
        assert set(TEAM_MAP.values()) == set(sportscore)

        conn.execute("""
            CREATE TABLE IF NOT EXISTS team_mapping (
                football_data_id INTEGER PRIMARY KEY,
                sportscore_slug TEXT UNIQUE NOT NULL,
                display_name TEXT NOT NULL,
                football_data_name TEXT NOT NULL
            )
        """)

        for team_id, slug in TEAM_MAP.items():

            conn.execute("""
                INSERT OR REPLACE INTO team_mapping
                VALUES (?, ?, ?, ?)
            """, (
                team_id,
                slug,
                sportscore[slug],
                football_data[team_id]
            ))

        print("=== CLUB IDENTITY MAPPING ===")

        for row in conn.execute("""
            SELECT * FROM team_mapping
            ORDER BY display_name
        """):
            print(
                row[0], "|",
                row[2], "<=>", row[3]
            )

        count = conn.execute("""
            SELECT COUNT(*) FROM team_mapping
        """).fetchone()[0]

        print("\nClubs mapped:", count)
        print("Unmapped clubs:", 36 - count)

        print("Database integrity:", conn.execute(
            "PRAGMA integrity_check"
        ).fetchone()[0])

        print("CLUB MAPPING COMPLETE")


if __name__ == "__main__":
    create_team_mapping()
