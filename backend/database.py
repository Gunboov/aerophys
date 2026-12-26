"""
AeroPhys — слой SQLite.
Хранит: профиль (очки, ранг), открытые/пройденные уровни,
телеметрию ошибок («чёрный ящик»), активные сессии.
"""
from __future__ import annotations

import json
import os
import sqlite3
import threading
import time
from typing import Any

DB_PATH = os.environ.get("AEROPHYS_DB", "aerophys.db")
_LOCK = threading.Lock()


def _conn() -> sqlite3.Connection:
    conn = sqlite3.connect(DB_PATH, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


def init_db() -> None:
    with _LOCK, _conn() as conn:
        conn.executescript(
            """
            CREATE TABLE IF NOT EXISTS profile (
                id INTEGER PRIMARY KEY CHECK (id = 1),
                total_score INTEGER NOT NULL DEFAULT 0,
                unlocked_levels TEXT NOT NULL DEFAULT '[1]',
                completed_levels TEXT NOT NULL DEFAULT '{}'
            );

            CREATE TABLE IF NOT EXISTS errors (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                level_id INTEGER NOT NULL,
                step INTEGER NOT NULL,
                error_type TEXT NOT NULL,
                trap TEXT NOT NULL,
                question TEXT NOT NULL,
                your_answer TEXT NOT NULL,
                correct_answer TEXT NOT NULL,
                created_at REAL NOT NULL
            );

            CREATE TABLE IF NOT EXISTS sessions (
                id TEXT PRIMARY KEY,
                level_id INTEGER NOT NULL,
                step INTEGER NOT NULL DEFAULT 1,
                seed INTEGER NOT NULL,
                created_at REAL NOT NULL
            );
            """
        )
        cur = conn.execute("SELECT id FROM profile WHERE id = 1")
        if cur.fetchone() is None:
            conn.execute(
                "INSERT INTO profile (id, total_score, unlocked_levels, completed_levels) "
                "VALUES (1, 0, '[1]', '{}')"
            )


def _row_to_profile(row: sqlite3.Row) -> dict[str, Any]:
    return {
        "total_score": int(row["total_score"]),
        "unlocked_levels": json.loads(row["unlocked_levels"]),
        "completed_levels": json.loads(row["completed_levels"]),
    }


def get_profile() -> dict[str, Any]:
    with _LOCK, _conn() as conn:
        row = conn.execute("SELECT * FROM profile WHERE id = 1").fetchone()
        return _row_to_profile(row)


def save_profile(profile: dict[str, Any]) -> None:
    with _LOCK, _conn() as conn:
        conn.execute(
            "UPDATE profile SET total_score = ?, unlocked_levels = ?, "
            "completed_levels = ? WHERE id = 1",
            (
                int(profile["total_score"]),
                json.dumps(profile["unlocked_levels"]),
                json.dumps(profile["completed_levels"]),
            ),
        )


def reset_profile() -> None:
    with _LOCK, _conn() as conn:
        conn.execute("DELETE FROM sessions")
        conn.execute("DELETE FROM errors")
        conn.execute(
            "UPDATE profile SET total_score = 0, "
            "unlocked_levels = '[1]', completed_levels = '{}' WHERE id = 1"
        )


def create_session(session_id: str, level_id: int, seed: int) -> None:
    with _LOCK, _conn() as conn:
        conn.execute(
            "INSERT INTO sessions (id, level_id, step, seed, created_at) "
            "VALUES (?, ?, 1, ?, ?)",
            (session_id, level_id, seed, time.time()),
        )


def get_session(session_id: str) -> dict[str, Any] | None:
    with _LOCK, _conn() as conn:
        row = conn.execute(
            "SELECT * FROM sessions WHERE id = ?", (session_id,)
        ).fetchone()
        if row is None:
            return None
        return {
            "id": row["id"],
            "level_id": int(row["level_id"]),
            "step": int(row["step"]),
            "seed": int(row["seed"]),
        }


def update_session(session_id: str, *, step: int, seed: int) -> None:
    with _LOCK, _conn() as conn:
        conn.execute(
            "UPDATE sessions SET step = ?, seed = ? WHERE id = ?",
            (step, seed, session_id),
        )


def delete_session(session_id: str) -> None:
    with _LOCK, _conn() as conn:
        conn.execute("DELETE FROM sessions WHERE id = ?", (session_id,))


def log_error(
    *,
    level_id: int,
    step: int,
    error_type: str,
    trap: str,
    question: str,
    your_answer: str,
    correct_answer: str,
) -> None:
    with _LOCK, _conn() as conn:
        conn.execute(
            "INSERT INTO errors (level_id, step, error_type, trap, question, "
            "your_answer, correct_answer, created_at) "
            "VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
            (
                level_id,
                step,
                error_type,
                trap,
                question,
                your_answer,
                correct_answer,
                time.time(),
            ),
        )


def get_error_summary() -> dict[str, Any]:
    with _LOCK, _conn() as conn:
        by_type = {
            r["error_type"]: r["cnt"]
            for r in conn.execute(
                "SELECT error_type, COUNT(*) AS cnt FROM errors GROUP BY error_type"
            ).fetchall()
        }
        by_level = [
            {"level_id": r["level_id"], "name": r["name"], "count": r["cnt"]}
            for r in conn.execute(
                """
                SELECT e.level_id AS level_id,
                       COALESCE(l.name, 'Уровень ' || e.level_id) AS name,
                       COUNT(*) AS cnt
                FROM errors e
                LEFT JOIN (
                    SELECT 1 AS id, 'Равномерное движение' AS name
                    UNION ALL SELECT 2, 'Средняя скорость'
                    UNION ALL SELECT 3, 'Ускорение при разбеге'
                    UNION ALL SELECT 4, 'Скорость при равноускоренном'
                    UNION ALL SELECT 5, 'Длина разбега по ВПП'
                    UNION ALL SELECT 6, 'Путь без времени'
                    UNION ALL SELECT 7, 'Свободное падение груза'
                    UNION ALL SELECT 8, 'Горизонтальный бросок'
                    UNION ALL SELECT 9, 'Вращение винта'
                    UNION ALL SELECT 10, 'Линейная скорость лопасти'
                    UNION ALL SELECT 11, 'Центростремительное ускорение'
                    UNION ALL SELECT 12, 'Плотность топлива и сплавов'
                    UNION ALL SELECT 13, 'Сила тяжести и перегрузка'
                    UNION ALL SELECT 14, 'Второй закон Ньютона: тяга'
                    UNION ALL SELECT 15, 'Сила трения шасси'
                    UNION ALL SELECT 16, 'Давление в гидросистеме'
                    UNION ALL SELECT 17, 'Барометрический высотомер'
                    UNION ALL SELECT 18, 'Сила Архимеда для дирижаблей'
                    UNION ALL SELECT 19, 'Импульс и реактивная тяга'
                    UNION ALL SELECT 20, 'Работа, мощность и КПД'
                ) l ON l.id = e.level_id
                GROUP BY e.level_id
                ORDER BY cnt DESC
                LIMIT 10
                """
            ).fetchall()
        ]
        total = conn.execute("SELECT COUNT(*) AS c FROM errors").fetchone()["c"]
        recent = [
            {
                "level_id": r["level_id"],
                "step": r["step"],
                "error_type": r["error_type"],
                "trap": r["trap"],
                "question": r["question"],
                "your_answer": r["your_answer"],
                "correct_answer": r["correct_answer"],
                "created_at": r["created_at"],
            }
            for r in conn.execute(
                "SELECT * FROM errors ORDER BY id DESC LIMIT 20"
            ).fetchall()
        ]
    return {
        "total": total,
        "by_type": by_type,
        "by_level": by_level,
        "recent": recent,
    }


def classify_error(user_value: float | None, correct: float, task_trap: str) -> str:
    if user_value is None:
        return "other"
    if abs(user_value - correct) <= max(0.5, abs(correct) * 0.001):
        return "other"
    if user_value == 0:
        return "other"
    ratio = user_value / correct if correct != 0 else 0
    for factor in (3.6, 1 / 3.6, 60, 1 / 60, 1000, 1 / 1000,
                   100, 1 / 100, 10000, 1 / 10000):
        if abs(ratio - factor) < 0.05:
            return "units"
    if abs(ratio - 2) < 0.05 or abs(ratio - 0.5) < 0.05:
        return "calc"
    return "formula"
