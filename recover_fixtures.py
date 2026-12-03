import requests
import sqlite3
import time
from collections import Counter

URL = "https://sportscore.com/api/v1/fixtures/"
DB = "champions_league.db"

DATES = {
    "2026-12-08": 9,
    "2026-12-09": 9,
    "2027-01-19": 9,
    "2027-01-20": 9,
    "2027-01-27": 18
}

FIELDS = [
    "home", "away", "home_score",
    "away_score", "status", "status_text",
    "live_minute", "time", "url"
]

fixtures = []

print("=== COMPLETE FIXTURE RECOVERY ===")

for date, expected in DATES.items():

    response = requests.get(
        URL,
        params={
            "sport": "football",
            "date": date,
            "competition": "uefa-champions-league",
            "limit": 100
        },
        timeout=30
    )

    response.raise_for_status()

    matches = response.json().get("matches", [])

    matches = [
        m for m in matches
        if m.get("competition_slug")
        == "uefa-champions-league"
        and m["time"][:10] == date
    ]

    assert len(matches) == expected, (
        f"Incomplete fixtures for {date}"
    )

    assert all(
        m["status"] == "upcoming" for m in matches
    ), "Unexpected match status"

    fixtures.extend(matches)

    print(f"{date}: {len(matches)}/{expected} collected")

    time.sleep(3)

assert len(fixtures) == 54

assert len({
    (m["home"], m["away"], m["time"])
    for m in fixtures
}) == 54

assert all(m.get("url") for m in fixtures)
assert len({m["url"] for m in fixtures}) == 54

counts = Counter()

for match in fixtures:
    counts[match["home"]] += 1
    counts[match["away"]] += 1

assert len(counts) == 36
assert all(n == 3 for n in counts.values())

print("\nAPI schedule validation passed")

with sqlite3.connect(DB) as conn:

    historical = conn.execute("""
        SELECT home, away, time
        FROM matches
        WHERE status = 'finished'
    """).fetchall()

    assert len(historical) == 90

    historical_counts = Counter()

    for home, away, kickoff in historical:
        historical_counts[home] += 1
        historical_counts[away] += 1

    assert set(historical_counts) == set(counts)

    assert all(
        n == 5 for n in historical_counts.values()
    )

    with sqlite3.connect(
        "champions_league_before_fixture_recovery.db"
    ) as backup:
        conn.backup(backup)

    print("Database backup created")

    conn.execute("BEGIN IMMEDIATE")

    conn.execute("""
        CREATE TEMP TABLE fixture_stage AS
        SELECT * FROM matches WHERE 0
    """)

    conn.executemany("""
        INSERT INTO fixture_stage (
            home, away, home_score,
            away_score, status, status_text,
            live_minute, time, url
        )
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
    """, [
        tuple(match.get(field) for field in FIELDS)
        for match in fixtures
    ])

    old_upcoming = conn.execute("""
        SELECT COUNT(*) FROM matches
        WHERE status = 'upcoming'
    """).fetchone()[0]

    # Replace only the validated upcoming schedule.
    # Completed historical records remain untouched.

    conn.execute("""
        DELETE FROM matches
        WHERE status = 'upcoming'
    """)

    conn.execute("""
        INSERT INTO matches (
            home, away, home_score,
            away_score, status, status_text,
            live_minute, time, url
        )
        SELECT home, away, home_score,
               away_score, status, status_text,
               live_minute, time, url
        FROM fixture_stage
    """)

    total = conn.execute(
        "SELECT COUNT(*) FROM matches"
    ).fetchone()[0]

    finished = conn.execute("""
        SELECT COUNT(*) FROM matches
        WHERE status = 'finished'
    """).fetchone()[0]

    upcoming = conn.execute("""
        SELECT COUNT(*) FROM matches
        WHERE status = 'upcoming'
    """).fetchone()[0]

    assert total == 144
    assert finished == 90
    assert upcoming == 54

    duplicates = conn.execute("""
        SELECT home, away, time
        FROM matches
        GROUP BY home, away, time
        HAVING COUNT(*) > 1
    """).fetchall()

    assert not duplicates

    conn.commit()

print("\n=== FIXTURE RECOVERY RESULTS ===")
print("Previous upcoming fixtures:", old_upcoming)
print("Updated upcoming fixtures:", upcoming)
print("Net fixtures recovered:", upcoming - old_upcoming)
print("Completed matches preserved:", finished)
print("Total matches:", total)
print("Teams validated:", len(counts))
print("Duplicate fixtures:", len(duplicates))
print("FIXTURE RECOVERY SUCCESSFUL")
