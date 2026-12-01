
import sqlite3

conn = sqlite3.connect("champions_league.db")

source = "https://datencenter.dfb.de/en/data-center/champions-league/2026-2027/matchday/2429644"

existing = conn.execute("""
    SELECT COUNT(*) FROM matches
    WHERE home = 'AEK Athens'
    AND away = 'LASK Linz'
    AND substr(time, 1, 10) = '2026-09-08'
""").fetchone()[0]

if existing == 0:

    conn.execute("""
        INSERT INTO matches (
            home, away, home_score, away_score,
            status, status_text, live_minute,
            time, url
        )
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
    """, (
        "AEK Athens",
        "LASK Linz",
        "1",
        "0",
        "finished",
        "Finished",
        None,
        "2026-09-08T16:45:00+00:00",
        source
    ))

    conn.commit()

    print("MISSING MATCH ADDED SUCCESSFULLY")

else:
    print("Match already exists. No duplicate added.")

total = conn.execute("""
    SELECT COUNT(*) FROM matches
    WHERE status = 'finished'
""").fetchone()[0]

print("Total completed matches:", total)

conn.close()
