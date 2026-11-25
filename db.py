"""Demo bank database (SQLite). No server, no credentials.

    from db import get_db, reset_db

    db = get_db()                                  # builds data/bank.db from data/bank.sql on first use
    card = db.execute("SELECT * FROM cards WHERE id = ? AND customer_id = ?", ("card1", "c1")).fetchone()
    print(card["status"])

    reset_db()                                     # throw away demo changes, back to the seed data

Always filter by customer_id so actions only touch the signed-in customer's data.
"""

import sqlite3
from pathlib import Path

ROOT = Path(__file__).resolve().parent
SQL_PATH = ROOT / "data" / "bank.sql"
DB_PATH = ROOT / "data" / "bank.db"


def get_db(path=DB_PATH):
    """Open the database, building it from data/bank.sql if it doesn't exist yet."""
    path = Path(path)
    new = not path.exists()
    db = sqlite3.connect(path)
    db.row_factory = sqlite3.Row
    db.execute("PRAGMA foreign_keys = ON")
    if new:
        try:
            db.executescript(SQL_PATH.read_text(encoding="utf-8"))
        except Exception:
            db.close()
            path.unlink(missing_ok=True)
            raise
    return db


def reset_db(path=DB_PATH):
    """Delete the database file and rebuild it from data/bank.sql."""
    Path(path).unlink(missing_ok=True)
    return get_db(path)


if __name__ == "__main__":
    db = reset_db()
    for (name,) in db.execute("SELECT name FROM sqlite_master WHERE type = 'table' AND name NOT LIKE 'sqlite_%' ORDER BY name"):
        count = db.execute(f"SELECT COUNT(*) FROM {name}").fetchone()[0]
        print(f"{name:20} {count:3} rows")
