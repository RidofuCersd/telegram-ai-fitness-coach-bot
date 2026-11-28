"""Unit tests for SQLite Database multi-user isolation, workout logs, and weight history."""

from __future__ import annotations

import tempfile
import unittest
from datetime import date, timedelta
from pathlib import Path

from bot.database import Database, UserProfile


class TestDatabase(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp_dir = tempfile.TemporaryDirectory()
        self.db = Database(Path(self.tmp_dir.name) / "test.db")

    def tearDown(self) -> None:
        self.tmp_dir.cleanup()

    def test_multi_user_isolation_and_stats(self) -> None:
        u1 = UserProfile(
            user_id=1,
            username="alice",
            language="vi",
            gender="female",
            age=26,
            height_cm=162.0,
            weight_kg=55.0,
            goal="cut",
            environment="home",
            equipment=["bodyweight"],
            days_per_week=3,
            reminder_time="06:30",
            timezone="Asia/Ho_Chi_Minh",
        )
        u2 = UserProfile(
            user_id=2,
            username="bob",
            language="en",
            gender="male",
            age=30,
            height_cm=180.0,
            weight_kg=80.0,
            goal="bulk",
            environment="gym",
            equipment=["gym_barbell"],
            days_per_week=4,
            reminder_time=None,
            timezone="UTC",
        )
        self.db.upsert_user(u1)
        self.db.upsert_user(u2)

        today = date(2026, 11, 28)
        yesterday = today - timedelta(days=1)

        self.db.complete_workout(1, yesterday.isoformat(), yesterday.weekday(), ["push_up"])
        self.db.complete_workout(1, today.isoformat(), today.weekday(), ["push_up", "plank"])
        self.db.log_weight(1, 54.2)

        stats_u1 = self.db.get_stats(1, today)
        stats_u2 = self.db.get_stats(2, today)

        self.assertEqual(stats_u1["streak"], 2)
        self.assertEqual(stats_u1["total_count"], 2)
        self.assertEqual(stats_u1["current_weight"], 54.2)
        self.assertEqual(stats_u1["weight_diff"], -0.8)

        self.assertEqual(stats_u2["streak"], 0)
        self.assertEqual(stats_u2["total_count"], 0)
        self.assertEqual(stats_u2["current_weight"], 80.0)


if __name__ == "__main__":
    unittest.main()
