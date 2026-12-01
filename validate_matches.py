
import sqlite3
import pandas as pd

conn = sqlite3.connect("champions_league.db")

standings = pd.read_sql_query(
    "SELECT * FROM team_standings", conn
)

matches = pd.read_sql_query(
    "SELECT * FROM matches", conn
)

conn.close()

completed = matches[matches["status"] == "finished"]

print("MATCH DATABASE VALIDATION")
print("Expected matches:", standings["Played"].sum() // 2)
print("Collected matches:", len(completed))

print("\nTEAMS WITH MATCH DISCREPANCIES")

issues = 0

for _, team in standings.iterrows():

    name = team["Team"]
    expected = team["Played"]

    actual = (
        (completed["home"] == name) |
        (completed["away"] == name)
    ).sum()

    if actual != expected:
        print(f"{name}: Expected {expected}, Found {actual}")
        issues += 1

print("\nTotal teams with discrepancies:", issues)

if issues == 0:
    print("All team match counts are consistent.")
