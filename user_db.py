import sqlite3
import json
from pathlib import Path
from typing import Optional, Dict, List

DB_PATH = Path(__file__).parent / "user_data.db"

DEFAULT_SETTINGS = {
    "salary_from": None,
    "salary_only": False,
    "region": "Россия",
    "education": "любое",
    "experience": "любой",
    "employment": "любой",
    "schedule": "любой",
    "max_vacancies": 10,
    "format": "удалённо или гибрид",
    "keywords": [],
}


def init():
    with sqlite3.connect(DB_PATH) as conn:
        conn.execute("""CREATE TABLE IF NOT EXISTS user_settings (
            user_id INTEGER PRIMARY KEY, settings TEXT NOT NULL)""")
        conn.execute("""CREATE TABLE IF NOT EXISTS decisions (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER, source_id TEXT, title TEXT,
            company TEXT, url TEXT, decision TEXT,
            score INTEGER, industry TEXT,
            ts TIMESTAMP DEFAULT CURRENT_TIMESTAMP)""")
        conn.execute("""CREATE TABLE IF NOT EXISTS notes (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER, source_id TEXT UNIQUE,
            vacancy_json TEXT, added_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP)""")
        conn.execute("""CREATE TABLE IF NOT EXISTS learning (
            user_id INTEGER, feature TEXT, value TEXT,
            da INTEGER DEFAULT 0, net INTEGER DEFAULT 0,
            PRIMARY KEY (user_id, feature, value))""")


# ── Settings ──────────────────────────────────────────────

def get_settings(user_id: int) -> dict:
    with sqlite3.connect(DB_PATH) as conn:
        row = conn.execute(
            "SELECT settings FROM user_settings WHERE user_id=?", (user_id,)
        ).fetchone()
    if row:
        s = DEFAULT_SETTINGS.copy()
        s.update(json.loads(row[0]))
        return s
    return DEFAULT_SETTINGS.copy()


def save_settings(user_id: int, settings: dict):
    with sqlite3.connect(DB_PATH) as conn:
        conn.execute(
            "INSERT OR REPLACE INTO user_settings VALUES (?,?)",
            (user_id, json.dumps(settings, ensure_ascii=False)),
        )


def reset_settings(user_id: int):
    save_settings(user_id, DEFAULT_SETTINGS.copy())


# ── Decisions & Notes ─────────────────────────────────────

def save_decision(user_id: int, vacancy: dict, decision: str):
    with sqlite3.connect(DB_PATH) as conn:
        conn.execute(
            "INSERT INTO decisions(user_id,source_id,title,company,url,decision,score,industry) VALUES(?,?,?,?,?,?,?,?)",
            (user_id, vacancy.get("source_id",""),
             vacancy.get("title",""), vacancy.get("company",""),
             vacancy.get("url",""), decision,
             vacancy.get("match_score",0), vacancy.get("industry","")),
        )
        if decision == "da":
            conn.execute(
                "INSERT OR IGNORE INTO notes(user_id,source_id,vacancy_json) VALUES(?,?,?)",
                (user_id, vacancy.get("source_id",""),
                 json.dumps(vacancy, ensure_ascii=False)),
            )


def remove_from_notes(user_id: int, source_id: str):
    with sqlite3.connect(DB_PATH) as conn:
        conn.execute(
            "DELETE FROM notes WHERE user_id=? AND source_id=?", (user_id, source_id)
        )
        conn.execute(
            "DELETE FROM decisions WHERE user_id=? AND source_id=? AND decision='da'",
            (user_id, source_id)
        )


def get_notes(user_id: int) -> List[dict]:
    with sqlite3.connect(DB_PATH) as conn:
        rows = conn.execute(
            "SELECT vacancy_json FROM notes WHERE user_id=? ORDER BY added_at DESC",
            (user_id,)
        ).fetchall()
    return [json.loads(r[0]) for r in rows]


def get_history(user_id: int, limit: int = 20) -> list:
    with sqlite3.connect(DB_PATH) as conn:
        rows = conn.execute(
            "SELECT title,company,decision,score,ts FROM decisions WHERE user_id=? ORDER BY ts DESC LIMIT ?",
            (user_id, limit)
        ).fetchall()
    return rows


def get_stats(user_id: int) -> dict:
    with sqlite3.connect(DB_PATH) as conn:
        total = conn.execute("SELECT COUNT(*) FROM decisions WHERE user_id=?", (user_id,)).fetchone()[0]
        da = conn.execute("SELECT COUNT(*) FROM decisions WHERE user_id=? AND decision='da'", (user_id,)).fetchone()[0]
        net = conn.execute("SELECT COUNT(*) FROM decisions WHERE user_id=? AND decision='net'", (user_id,)).fetchone()[0]
        notes = conn.execute("SELECT COUNT(*) FROM notes WHERE user_id=?", (user_id,)).fetchone()[0]
    return {"total": total, "da": da, "net": net, "notes": notes}


# ── Learning ──────────────────────────────────────────────

def update_learning(user_id: int, vacancy: dict, decision: str):
    features = {
        "industry": vacancy.get("industry", ""),
        "format": vacancy.get("schedule", ""),
        "grade": vacancy.get("grade", ""),
        "source": vacancy.get("source", "").split()[0],
    }
    with sqlite3.connect(DB_PATH) as conn:
        for feat, val in features.items():
            if not val:
                continue
            conn.execute(
                "INSERT OR IGNORE INTO learning(user_id,feature,value) VALUES(?,?,?)",
                (user_id, feat, val)
            )
            col = "da" if decision == "da" else "net"
            conn.execute(
                f"UPDATE learning SET {col}={col}+1 WHERE user_id=? AND feature=? AND value=?",
                (user_id, feat, val)
            )


def get_score_bonus(user_id: int, vacancy: dict) -> int:
    """Return score adjustment based on user's past preferences."""
    features = {
        "industry": vacancy.get("industry", ""),
        "format": vacancy.get("schedule", ""),
        "grade": vacancy.get("grade", ""),
    }
    bonus = 0
    with sqlite3.connect(DB_PATH) as conn:
        for feat, val in features.items():
            if not val:
                continue
            row = conn.execute(
                "SELECT da, net FROM learning WHERE user_id=? AND feature=? AND value=?",
                (user_id, feat, val)
            ).fetchone()
            if row and (row[0] + row[1]) >= 3:  # need at least 3 signals
                ratio = row[0] / (row[0] + row[1])
                if ratio > 0.7:
                    bonus += 10
                elif ratio < 0.3:
                    bonus -= 10
    return max(-20, min(20, bonus))
