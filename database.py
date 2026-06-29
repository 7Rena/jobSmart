import sqlite3
from pathlib import Path

DB_PATH = Path(__file__).parent / "vacancies.db"
SEEN_EXPIRY_DAYS = 3  # Re-show vacancies after 3 days


def init_db():
    with sqlite3.connect(DB_PATH) as conn:
        conn.execute("""
            CREATE TABLE IF NOT EXISTS seen_vacancies (
                id TEXT PRIMARY KEY,
                added_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        """)


def clear_expired():
    """Remove seen entries older than SEEN_EXPIRY_DAYS so they appear as new again."""
    with sqlite3.connect(DB_PATH) as conn:
        deleted = conn.execute(
            f"DELETE FROM seen_vacancies WHERE added_at < datetime('now', '-{SEEN_EXPIRY_DAYS} days')"
        ).rowcount
    if deleted:
        print(f"[DB] Cleared {deleted} expired seen entries")
    return deleted


def is_seen(vacancy_id: str) -> bool:
    with sqlite3.connect(DB_PATH) as conn:
        row = conn.execute(
            "SELECT 1 FROM seen_vacancies WHERE id = ?", (vacancy_id,)
        ).fetchone()
        return row is not None


def mark_seen(vacancy_id: str):
    with sqlite3.connect(DB_PATH) as conn:
        conn.execute(
            "INSERT OR IGNORE INTO seen_vacancies (id) VALUES (?)", (vacancy_id,)
        )


def count_seen() -> int:
    with sqlite3.connect(DB_PATH) as conn:
        return conn.execute("SELECT COUNT(*) FROM seen_vacancies").fetchone()[0]
