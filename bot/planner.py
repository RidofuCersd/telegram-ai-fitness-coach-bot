"""Exercise repository and personalized weekly workout plan generator."""

from __future__ import annotations

import json
import logging
import random
from pathlib import Path
from typing import Any

from bot.database import UserProfile

logger = logging.getLogger(__name__)

GYM_EQUIPMENT_SET = {
    "bodyweight",
    "dumbbells",
    "pullup_bar",
    "bench",
    "gym_barbell",
    "gym_cable",
    "gym_machine",
}

GOAL_VOLUME: dict[str, dict[str, Any]] = {
    "bulk": {"sets": 4, "reps": "8-12", "rest_sec": 90},
    "cut": {"sets": 3, "reps": "12-15", "rest_sec": 60},
    "maintain": {"sets": 3, "reps": "10-12", "rest_sec": 75},
}

# Weekday indices: 0=Mon, 1=Tue, 2=Wed, 3=Thu, 4=Fri, 5=Sat, 6=Sun
SPLITS: dict[int, dict[int, tuple[str, list[str]]]] = {
    3: {
        0: ("Full Body A", ["chest", "back", "legs", "shoulders", "core"]),
        2: ("Full Body B", ["legs", "chest", "back", "arms", "core"]),
        4: ("Full Body C", ["back", "legs", "shoulders", "arms", "core"]),
    },
    4: {
        0: ("Upper Body A", ["chest", "back", "shoulders", "arms"]),
        1: ("Lower Body A", ["legs", "legs", "legs", "core"]),
        3: ("Upper Body B", ["back", "chest", "shoulders", "arms"]),
        4: ("Lower Body B", ["legs", "legs", "legs", "core"]),
    },
    5: {
        0: ("Push (Chest / Shoulders / Triceps)", ["chest", "chest", "shoulders", "arms"]),
        1: ("Pull (Back / Biceps)", ["back", "back", "shoulders", "arms"]),
        2: ("Legs & Core", ["legs", "legs", "legs", "core"]),
        3: ("Upper Body", ["chest", "back", "shoulders", "arms"]),
        4: ("Lower Body & Core", ["legs", "legs", "core", "core"]),
    },
}


class ExercisePlanner:
    """Loads exercises and generates/modifies personalized weekly plans."""

    def __init__(self, exercises_path: Path) -> None:
        self.exercises_path = exercises_path
        self._exercises: list[dict[str, Any]] = []
        self._by_id: dict[str, dict[str, Any]] = {}
        self._load_exercises()

    def _load_exercises(self) -> None:
        with self.exercises_path.open("r", encoding="utf-8") as fh:
            self._exercises = json.load(fh)
        self._by_id = {ex["id"]: ex for ex in self._exercises}
        logger.info("Loaded %d exercises from %s", len(self._exercises), self.exercises_path)

    def get_exercise(self, exercise_id: str) -> dict[str, Any] | None:
        return self._by_id.get(exercise_id)

    def get_available_exercises(
        self,
        environment: str,
        user_equipment: list[str],
        muscle_group: str | None = None,
    ) -> list[dict[str, Any]]:
        """Filter exercises strictly matching environment and available equipment."""
        if environment == "gym":
            allowed_eq = GYM_EQUIPMENT_SET
        else:
            allowed_eq = set(user_equipment) | {"bodyweight"}

        matched: list[dict[str, Any]] = []
        for ex in self._exercises:
            ex_env = ex["environment"]
            if ex_env != "both" and ex_env != environment:
                continue
            if muscle_group and ex["muscle_group"] != muscle_group:
                continue
            req = set(ex["required_equipment"])
            if req.issubset(allowed_eq):
                matched.append(ex)
        return matched

    def generate_weekly_plan(self, profile: UserProfile) -> dict[str, Any]:
        """Build a 7-day plan dictionary keyed by weekday ('0'..'6')."""
        freq = profile.days_per_week if profile.days_per_week in SPLITS else 3
        split_def = SPLITS[freq]
        volume = GOAL_VOLUME.get(profile.goal, GOAL_VOLUME["maintain"])

        days_plan: dict[str, Any] = {}
        used_recently: set[str] = set()

        for weekday in range(7):
            if weekday not in split_def:
                days_plan[str(weekday)] = None
                continue

            session_name, muscle_slots = split_def[weekday]
            session_exercises: list[dict[str, Any]] = []
            picked_today: set[str] = set()

            for muscle in muscle_slots:
                candidates = self.get_available_exercises(
                    environment=profile.environment,
                    user_equipment=profile.equipment,
                    muscle_group=muscle,
                )
                if not candidates:
                    continue

                # Prefer exercises not picked today and not used in the previous session
                fresh = [
                    c for c in candidates if c["id"] not in picked_today and c["id"] not in used_recently
                ]
                if not fresh:
                    fresh = [c for c in candidates if c["id"] not in picked_today]
                if not fresh:
                    fresh = candidates

                # Prioritize equipment-specific exercises over pure bodyweight when user has gear
                non_bw = [c for c in fresh if c["required_equipment"] != ["bodyweight"]]
                pool = non_bw if non_bw else fresh
                chosen = random.choice(pool)

                picked_today.add(chosen["id"])
                session_exercises.append(
                    {
                        "id": chosen["id"],
                        "muscle_group": chosen["muscle_group"],
                        "sets": volume["sets"],
                        "reps": volume["reps"],
                        "rest_sec": volume["rest_sec"],
                    }
                )

            used_recently = picked_today
            days_plan[str(weekday)] = {
                "session_name": session_name,
                "rest_sec": volume["rest_sec"],
                "exercises": session_exercises,
            }

        return {
            "frequency": freq,
            "goal": profile.goal,
            "days": days_plan,
        }

    def find_swap_candidate(
        self,
        profile: UserProfile,
        current_exercise_id: str,
        exclude_ids: set[str],
    ) -> dict[str, Any] | None:
        """Find an alternative exercise in the same muscle group matching user's equipment."""
        current = self.get_exercise(current_exercise_id)
        if not current:
            return None

        candidates = self.get_available_exercises(
            environment=profile.environment,
            user_equipment=profile.equipment,
            muscle_group=current["muscle_group"],
        )
        alternatives = [
            c for c in candidates if c["id"] != current_exercise_id and c["id"] not in exclude_ids
        ]
        if not alternatives:
            alternatives = [c for c in candidates if c["id"] != current_exercise_id]
        if not alternatives:
            return None
        return random.choice(alternatives)
