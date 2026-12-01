
import sqlite3
import pandas as pd

conn = sqlite3.connect("champions_league.db")

print("\nTOP 5 TEAMS BY POINTS")

query = """
SELECT Team, Points, Wins
FROM team_standings
ORDER BY Points DESC, Position ASC
LIMIT 5
"""

print(pd.read_sql_query(query, conn).to_string(index=False))

print("\nTOP 5 ATTACKING TEAMS")

query = """
SELECT Team, "Goals For", "Goals Per Game"
FROM team_standings
ORDER BY "Goals Per Game" DESC
LIMIT 5
"""

print(pd.read_sql_query(query, conn).to_string(index=False))

print("\nTOP 5 DEFENSIVE TEAMS")

query = """
SELECT Team, "Goals Against", "Conceded Per Game"
FROM team_standings
ORDER BY "Conceded Per Game" ASC
LIMIT 5
"""

print(pd.read_sql_query(query, conn).to_string(index=False))

conn.close()
