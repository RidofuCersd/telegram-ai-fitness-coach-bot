"""Unit tests for ExercisePlanner filtering, 3/4/5-day splits, and swap."""

from __future__ import annotations

import unittest
from pathlib import Path

from bot.database import UserProfile
from bot.planner import ExercisePlanner

EXERCISES_PATH = Path(__file__).resolve().parent.parent / "data" / "exercises.json"


def _make_profile(environment: str, equipment: list[str], days: int, goal: str = "bulk") -> UserProfile:
    return UserProfile(
        user_id=1001,
        username="tester",
        language="vi",
        gender="male",
        age=25,
        height_cm=175.0,
        weight_kg=70.0,
        goal=goal,
        environment=environment,
        equipment=equipment,
        days_per_week=days,
        reminder_time="17:30",
        timezone="Asia/Ho_Chi_Minh",
    )


class TestExercisePlanner(unittest.TestCase):
    def setUp(self) -> None:
        self.planner = ExercisePlanner(EXERCISES_PATH)

    def test_exercise_count_minimum(self) -> None:
        self.assertGreaterEqual(len(self.planner._exercises), 35)

    def test_home_bodyweight_never_includes_dumbbells_or_pullup_bar(self) -> None:
        profile = _make_profile("home", ["bodyweight"], days=3)
        plan = self.planner.generate_weekly_plan(profile)
        for day_data in plan["days"].values():
            if not day_data:
                continue
            for item in day_data["exercises"]:
                ex = self.planner.get_exercise(item["id"])
                self.assertIsNotNone(ex)
                self.assertEqual(ex["required_equipment"], ["bodyweight"])
                self.assertIn(ex["environment"], ("home", "both"))

    def test_splits_active_days_match_frequency(self) -> None:
        for freq in (3, 4, 5):
            profile = _make_profile("gym", ["gym_barbell", "dumbbells", "gym_cable", "gym_machine"], days=freq)
            plan = self.planner.generate_weekly_plan(profile)
            active_days = [d for d in plan["days"].values() if d is not None]
            self.assertEqual(len(active_days), freq)

    def test_swap_candidate_matches_muscle_and_equipment(self) -> None:
        profile = _make_profile("home", ["bodyweight", "dumbbells"], days=3)
        candidate = self.planner.find_swap_candidate(profile, "push_up", {"push_up"})
        self.assertIsNotNone(candidate)
        self.assertEqual(candidate["muscle_group"], "chest")
        self.assertTrue(set(candidate["required_equipment"]).issubset({"bodyweight", "dumbbells"}))


if __name__ == "__main__":
    unittest.main()
