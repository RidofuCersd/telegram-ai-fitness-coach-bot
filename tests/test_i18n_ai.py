"""Unit tests for i18n parity, nutrition calculations, and rule-based AI fallback."""

from __future__ import annotations

import unittest
from pathlib import Path

from bot.ai_assistant import FitnessAssistant
from bot.database import UserProfile
from bot.i18n import I18n
from bot.nutrition import calculate_nutrition

LOCALES_DIR = Path(__file__).resolve().parent.parent / "locales"


class TestI18nNutritionAI(unittest.TestCase):
    def setUp(self) -> None:
        self.i18n = I18n(LOCALES_DIR)
        self.profile = UserProfile(
            user_id=99,
            username="demo",
            language="vi",
            gender="male",
            age=25,
            height_cm=175.0,
            weight_kg=70.0,
            goal="bulk",
            environment="home",
            equipment=["dumbbells"],
            days_per_week=4,
            reminder_time="17:30",
            timezone="Asia/Ho_Chi_Minh",
        )

    def test_i18n_translations_load(self) -> None:
        self.assertIn("AI Fitness Coach Bot", self.i18n.t("onboarding.welcome", "vi"))
        self.assertIn("AI Fitness Coach Bot", self.i18n.t("onboarding.welcome", "en"))

    def test_nutrition_mifflin_st_jeor(self) -> None:
        nutri = calculate_nutrition(self.profile)
        self.assertEqual(nutri.bmi, 22.9)
        self.assertEqual(nutri.bmr, 1674)
        self.assertGreater(nutri.target_kcal, nutri.tdee)
        self.assertEqual(nutri.protein_g, 140)

    def test_rule_based_assistant_without_api_key(self) -> None:
        assistant = FitnessAssistant(api_key=None, model="gemini-2.5-flash", i18n=self.i18n)
        resp_vi = assistant.rule_based_reply("hôm nay tập gì", self.profile, "vi")
        resp_en = assistant.rule_based_reply("what should I eat", self.profile, "en")
        self.assertIn("/today", resp_vi)
        self.assertIn("/nutrition", resp_en)


if __name__ == "__main__":
    unittest.main()
