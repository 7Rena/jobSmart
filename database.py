import sqlite3
from pathlib import Path

DB_PATH = Path(__file__).parent / "vacancies.db"


def init_db():
    with sqlite3.connect(DB_PATH) as conn:
        conn.execute("""
            CREATE TABLE IF NOT EXISTS seen_vacancies (
                id TEXT PRIMARY KEY,
                added_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        """)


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
