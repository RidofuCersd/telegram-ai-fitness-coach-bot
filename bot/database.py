"""SQLite persistence layer for multi-user profiles, plans, logs, and weight history."""

from __future__ import annotations

import json
import logging
import sqlite3
from contextlib import contextmanager
from dataclasses import dataclass
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Iterator

logger = logging.getLogger(__name__)


@dataclass
class UserProfile:
    """Represents a user's fitness profile."""

    user_id: int
    username: str | None
    language: str
    gender: str
    age: int
    height_cm: float
    weight_kg: float
    goal: str
    environment: str
    equipment: list[str]
    days_per_week: int
    reminder_time: str | None
    timezone: str
    last_reminded_date: str | None = None


class Database:
    """Thread-safe SQLite wrapper using short-lived connections per operation."""

    def __init__(self, db_path: Path) -> None:
        self.db_path = db_path
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._init_schema()

    @contextmanager
    def _connect(self) -> Iterator[sqlite3.Connection]:
        conn = sqlite3.connect(self.db_path, timeout=15.0)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA foreign_keys = ON;")
        try:
            yield conn
            conn.commit()
        except Exception:
            conn.rollback()
            raise
        finally:
            conn.close()

    def _init_schema(self) -> None:
        with self._connect() as conn:
            conn.executescript(
                """
                CREATE TABLE IF NOT EXISTS users (
                    user_id INTEGER PRIMARY KEY,
                    username TEXT,
                    language TEXT NOT NULL DEFAULT 'vi',
                    gender TEXT NOT NULL,
                    age INTEGER NOT NULL,
                    height_cm REAL NOT NULL,
                    weight_kg REAL NOT NULL,
                    goal TEXT NOT NULL,
                    environment TEXT NOT NULL,
                    equipment_json TEXT NOT NULL,
                    days_per_week INTEGER NOT NULL,
                    reminder_time TEXT,
                    timezone TEXT NOT NULL DEFAULT 'Asia/Ho_Chi_Minh',
                    last_reminded_date TEXT,
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS weekly_plans (
                    user_id INTEGER PRIMARY KEY,
                    plan_json TEXT NOT NULL,
                    updated_at TEXT NOT NULL,
                    FOREIGN KEY (user_id) REFERENCES users(user_id) ON DELETE CASCADE
                );

                CREATE TABLE IF NOT EXISTS workout_logs (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    user_id INTEGER NOT NULL,
                    workout_date TEXT NOT NULL,
                    weekday INTEGER NOT NULL,
                    completed_exercises_json TEXT NOT NULL DEFAULT '[]',
                    is_completed INTEGER NOT NULL DEFAULT 0,
                    completed_at TEXT,
                    UNIQUE (user_id, workout_date),
                    FOREIGN KEY (user_id) REFERENCES users(user_id) ON DELETE CASCADE
                );

                CREATE TABLE IF NOT EXISTS weight_history (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    user_id INTEGER NOT NULL,
                    weight_kg REAL NOT NULL,
                    recorded_at TEXT NOT NULL,
                    FOREIGN KEY (user_id) REFERENCES users(user_id) ON DELETE CASCADE
                );
                """
            )
        logger.info("SQLite database initialized at %s", self.db_path)

    def upsert_user(self, profile: UserProfile) -> None:
        now = datetime.now(timezone.utc).isoformat()
        with self._connect() as conn:
            conn.execute(
                """
                INSERT INTO users (
                    user_id, username, language, gender, age, height_cm, weight_kg,
                    goal, environment, equipment_json, days_per_week, reminder_time,
                    timezone, last_reminded_date, created_at, updated_at
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(user_id) DO UPDATE SET
                    username = excluded.username,
                    language = excluded.language,
                    gender = excluded.gender,
                    age = excluded.age,
                    height_cm = excluded.height_cm,
                    weight_kg = excluded.weight_kg,
                    goal = excluded.goal,
                    environment = excluded.environment,
                    equipment_json = excluded.equipment_json,
                    days_per_week = excluded.days_per_week,
                    reminder_time = excluded.reminder_time,
                    timezone = excluded.timezone,
                    updated_at = excluded.updated_at
                """,
                (
                    profile.user_id,
                    profile.username,
                    profile.language,
                    profile.gender,
                    profile.age,
                    profile.height_cm,
                    profile.weight_kg,
                    profile.goal,
                    profile.environment,
                    json.dumps(profile.equipment),
                    profile.days_per_week,
                    profile.reminder_time,
                    profile.timezone,
                    profile.last_reminded_date,
                    now,
                    now,
                ),
            )
            # Record initial weight if user has no weight history yet
            existing = conn.execute(
                "SELECT COUNT(*) FROM weight_history WHERE user_id = ?",
                (profile.user_id,),
            ).fetchone()[0]
            if existing == 0:
                conn.execute(
                    "INSERT INTO weight_history (user_id, weight_kg, recorded_at) VALUES (?, ?, ?)",
                    (profile.user_id, profile.weight_kg, now),
                )

    def get_user(self, user_id: int) -> UserProfile | None:
        with self._connect() as conn:
            row = conn.execute(
                "SELECT * FROM users WHERE user_id = ?",
                (user_id,),
            ).fetchone()
        if row is None:
            return None
        return self._row_to_user(row)

    def get_user_language(self, user_id: int, default: str = "vi") -> str:
        with self._connect() as conn:
            row = conn.execute(
                "SELECT language FROM users WHERE user_id = ?",
                (user_id,),
            ).fetchone()
        return str(row["language"]) if row else default

    def set_user_language(self, user_id: int, language: str) -> bool:
        now = datetime.now(timezone.utc).isoformat()
        with self._connect() as conn:
            cur = conn.execute(
                "UPDATE users SET language = ?, updated_at = ? WHERE user_id = ?",
                (language, now, user_id),
            )
            return cur.rowcount > 0

    def get_users_with_reminders(self) -> list[UserProfile]:
        with self._connect() as conn:
            rows = conn.execute(
                "SELECT * FROM users WHERE reminder_time IS NOT NULL AND reminder_time != ''"
            ).fetchall()
        return [self._row_to_user(r) for r in rows]

    def mark_reminded(self, user_id: int, local_date_str: str) -> None:
        with self._connect() as conn:
            conn.execute(
                "UPDATE users SET last_reminded_date = ? WHERE user_id = ?",
                (local_date_str, user_id),
            )

    def save_weekly_plan(self, user_id: int, plan: dict[str, Any]) -> None:
        now = datetime.now(timezone.utc).isoformat()
        with self._connect() as conn:
            conn.execute(
                """
                INSERT INTO weekly_plans (user_id, plan_json, updated_at)
                VALUES (?, ?, ?)
                ON CONFLICT(user_id) DO UPDATE SET
                    plan_json = excluded.plan_json,
                    updated_at = excluded.updated_at
                """,
                (user_id, json.dumps(plan, ensure_ascii=False), now),
            )

    def get_weekly_plan(self, user_id: int) -> dict[str, Any] | None:
        with self._connect() as conn:
            row = conn.execute(
                "SELECT plan_json FROM weekly_plans WHERE user_id = ?",
                (user_id,),
            ).fetchone()
        if row is None:
            return None
        return json.loads(row["plan_json"])

    def get_or_create_workout_log(
        self, user_id: int, workout_date: str, weekday: int
    ) -> dict[str, Any]:
        with self._connect() as conn:
            row = conn.execute(
                "SELECT * FROM workout_logs WHERE user_id = ? AND workout_date = ?",
                (user_id, workout_date),
            ).fetchone()
            if row is None:
                conn.execute(
                    """
                    INSERT INTO workout_logs (user_id, workout_date, weekday, completed_exercises_json, is_completed)
                    VALUES (?, ?, ?, '[]', 0)
                    """,
                    (user_id, workout_date, weekday),
                )
                return {
                    "completed_exercises": [],
                    "is_completed": False,
                }
            return {
                "completed_exercises": json.loads(row["completed_exercises_json"]),
                "is_completed": bool(row["is_completed"]),
            }

    def toggle_exercise_completion(
        self, user_id: int, workout_date: str, weekday: int, exercise_id: str
    ) -> dict[str, Any]:
        log = self.get_or_create_workout_log(user_id, workout_date, weekday)
        completed: list[str] = log["completed_exercises"]
        if exercise_id in completed:
            completed.remove(exercise_id)
        else:
            completed.append(exercise_id)

        with self._connect() as conn:
            conn.execute(
                """
                UPDATE workout_logs
                SET completed_exercises_json = ?
                WHERE user_id = ? AND workout_date = ?
                """,
                (json.dumps(completed), user_id, workout_date),
            )
        log["completed_exercises"] = completed
        return log

    def complete_workout(
        self, user_id: int, workout_date: str, weekday: int, all_exercise_ids: list[str]
    ) -> bool:
        """Mark today's workout completed. Returns True if newly completed, False if already completed."""
        log = self.get_or_create_workout_log(user_id, workout_date, weekday)
        if log["is_completed"]:
            return False

        now = datetime.now(timezone.utc).isoformat()
        with self._connect() as conn:
            conn.execute(
                """
                UPDATE workout_logs
                SET is_completed = 1, completed_exercises_json = ?, completed_at = ?
                WHERE user_id = ? AND workout_date = ?
                """,
                (json.dumps(all_exercise_ids), now, user_id, workout_date),
            )
        return True

    def log_weight(self, user_id: int, new_weight_kg: float) -> float | None:
        """Update user weight and append to weight_history. Returns previous weight if available."""
        now = datetime.now(timezone.utc).isoformat()
        with self._connect() as conn:
            prev_row = conn.execute(
                """
                SELECT weight_kg FROM weight_history
                WHERE user_id = ?
                ORDER BY id DESC LIMIT 1
                """,
                (user_id,),
            ).fetchone()
            prev_weight = float(prev_row["weight_kg"]) if prev_row else None

            conn.execute(
                "INSERT INTO weight_history (user_id, weight_kg, recorded_at) VALUES (?, ?, ?)",
                (user_id, new_weight_kg, now),
            )
            conn.execute(
                "UPDATE users SET weight_kg = ?, updated_at = ? WHERE user_id = ?",
                (new_weight_kg, now, user_id),
            )
        return prev_weight

    def get_stats(self, user_id: int, today: date) -> dict[str, Any]:
        """Compute weekly count, monthly count, total count, streak, and latest weight delta."""
        week_start = (today - timedelta(days=today.weekday())).isoformat()
        month_start = today.replace(day=1).isoformat()

        with self._connect() as conn:
            rows = conn.execute(
                """
                SELECT workout_date FROM workout_logs
                WHERE user_id = ? AND is_completed = 1
                ORDER BY workout_date DESC
                """,
                (user_id,),
            ).fetchall()
            dates = [r["workout_date"] for r in rows]

            weight_rows = conn.execute(
                """
                SELECT weight_kg FROM weight_history
                WHERE user_id = ?
                ORDER BY id DESC LIMIT 2
                """,
                (user_id,),
            ).fetchall()

        week_count = sum(1 for d in dates if d >= week_start)
        month_count = sum(1 for d in dates if d >= month_start)
        total_count = len(dates)
        streak = self._compute_streak(dates, today)

        current_weight = float(weight_rows[0]["weight_kg"]) if weight_rows else 0.0
        weight_diff = (
            round(float(weight_rows[0]["weight_kg"]) - float(weight_rows[1]["weight_kg"]), 2)
            if len(weight_rows) >= 2
            else None
        )

        return {
            "week_count": week_count,
            "month_count": month_count,
            "total_count": total_count,
            "streak": streak,
            "current_weight": current_weight,
            "weight_diff": weight_diff,
        }

    @staticmethod
    def _compute_streak(completed_dates_desc: list[str], today: date) -> int:
        if not completed_dates_desc:
            return 0
        date_set = {date.fromisoformat(d) for d in completed_dates_desc}
        cursor = today if today in date_set else today - timedelta(days=1)
        streak = 0
        while cursor in date_set:
            streak += 1
            cursor -= timedelta(days=1)
        return streak

    @staticmethod
    def _row_to_user(row: sqlite3.Row) -> UserProfile:
        return UserProfile(
            user_id=int(row["user_id"]),
            username=row["username"],
            language=str(row["language"]),
            gender=str(row["gender"]),
            age=int(row["age"]),
            height_cm=float(row["height_cm"]),
            weight_kg=float(row["weight_kg"]),
            goal=str(row["goal"]),
            environment=str(row["environment"]),
            equipment=json.loads(row["equipment_json"]),
            days_per_week=int(row["days_per_week"]),
            reminder_time=row["reminder_time"],
            timezone=str(row["timezone"]),
            last_reminded_date=row["last_reminded_date"],
        )
