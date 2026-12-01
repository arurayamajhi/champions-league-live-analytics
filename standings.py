import requests
import pandas as pd

url = "https://sportscore.com/api/widget/standings/"

params = {
    "sport": "football",
    "slug": "uefa-champions-league"
}

response = requests.get(url, params=params, timeout=30)
response.raise_for_status()
data = response.json()

rows = data["tables"][0]["rows"]

df = pd.DataFrame(rows)

df = df[["pos", "team", "p", "w", "d", "l", "gf", "ga", "gd", "pts"]]

df.columns = [
    "Position", "Team", "Played", "Wins",
    "Draws", "Losses", "Goals For",
    "Goals Against", "Goal Difference", "Points"
]

print(df.to_string(index=False))

print("\nDATA QUALITY CHECKS")

print("Total teams:", len(df))
print("Duplicate teams:", df["Team"].duplicated().sum())
print("Missing values:", df.isnull().sum().sum())

print("Total goals scored:", df["Goals For"].sum())
print("Total goals conceded:", df["Goals Against"].sum())

print("Points calculation correct:",
      (df["Points"] == df["Wins"] * 3 + df["Draws"]).all())

print("Matches calculation correct:",
      (df["Played"] == df["Wins"] + df["Draws"] + df["Losses"]).all())
df["Win Percentage"] = (df["Wins"] / df["Played"] * 100).round(2)

df["Goals Per Game"] = (df["Goals For"] / df["Played"]).round(2)

df["Conceded Per Game"] = (df["Goals Against"] / df["Played"]).round(2)

df["Points Per Game"] = (df["Points"] / df["Played"]).round(2)

df["Points Efficiency"] = (df["Points"] / (df["Played"] * 3) * 100).round(2)

print("\nPERFORMANCE ANALYTICS")

print(df[["Team", "Win Percentage", "Goals Per Game",
          "Conceded Per Game", "Points Per Game",
          "Points Efficiency"]].to_string(index=False))
import sqlite3

conn = sqlite3.connect("champions_league.db")

df.to_sql("team_standings", conn,
          if_exists="replace", index=False)

conn.close()

print("\nDATABASE CREATED SUCCESSFULLY")