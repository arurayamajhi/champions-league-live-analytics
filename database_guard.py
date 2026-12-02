import sqlite3
from pathlib import Path
from contextlib import closing

DATABASE = Path("champions_league.db")
BACKUP = Path("champions_league_backup.db")

def ensure_match_database():

    with closing(sqlite3.connect(DATABASE)) as conn:
        with conn:
            conn.execute("BEGIN IMMEDIATE")

            exists = conn.execute(
                "SELECT name FROM sqlite_master "
                "WHERE type='table' AND name='matches'"
            ).fetchone()

            if exists:
                return "healthy"

            if not BACKUP.exists():
                return "unavailable"

            conn.execute(
                "ATTACH DATABASE ? AS backup",
                (str(BACKUP),)
            )

            schema = conn.execute(
                "SELECT sql FROM backup.sqlite_master "
                "WHERE type='table' AND name='matches'"
            ).fetchone()

            if not schema or not schema[0]:
                return "unavailable"

            integrity = conn.execute(
                "PRAGMA backup.quick_check"
            ).fetchone()

            if integrity[0] != "ok":
                return "unavailable"

            count = conn.execute(
                "SELECT COUNT(*) FROM backup.matches"
            ).fetchone()[0]

            if count == 0:
                return "unavailable"

            conn.execute(schema[0])

            conn.execute(
                "INSERT INTO main.matches "
                "SELECT * FROM backup.matches"
            )

            return "restored"




def backup_database():

    temporary = BACKUP.with_suffix(".tmp.db")

    with closing(sqlite3.connect(DATABASE)) as source:
        with closing(sqlite3.connect(temporary)) as destination:
            source.backup(destination)

            integrity = destination.execute(
                "PRAGMA quick_check"
            ).fetchone()[0]

            count = destination.execute(
                "SELECT COUNT(*) FROM matches"
            ).fetchone()[0]

            if integrity != "ok" or count == 0:
                raise RuntimeError("Backup validation failed.")

    temporary.replace(BACKUP)

    return count


if __name__ == "__main__":
    print("Database status:", ensure_match_database())
