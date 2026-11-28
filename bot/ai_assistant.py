"""Optional Gemini AI assistant with 100% reliable rule-based fallback."""

from __future__ import annotations

import asyncio
import logging
from typing import Any

from bot.database import UserProfile
from bot.i18n import I18n
from bot.nutrition import calculate_nutrition

logger = logging.getLogger(__name__)

try:
    from google import genai  # type: ignore[import-untyped]
except ImportError:  # pragma: no cover - optional dependency
    genai = None  # type: ignore[assignment]


class FitnessAssistant:
    """Answers natural-language fitness questions via Gemini or rule-based fallback."""

    def __init__(self, api_key: str | None, model: str, i18n: I18n) -> None:
        self.i18n = i18n
        self.model = model
        self._client: Any = None
        if api_key and genai is not None:
            try:
                self._client = genai.Client(api_key=api_key)
                logger.info("Gemini AI assistant enabled (model=%s)", model)
            except Exception as exc:
                logger.warning("Failed to initialize Gemini client, falling back to rules: %s", exc)
        else:
            logger.info("GEMINI_API_KEY not set — running in 100%% rule-based mode")

    async def reply(self, user_message: str, profile: UserProfile | None, lang: str) -> str:
        """Return a helpful response using Gemini if configured, else rule-based."""
        if self._client is not None:
            try:
                return await asyncio.to_thread(self._ask_gemini, user_message, profile, lang)
            except Exception as exc:
                logger.warning("Gemini API error, falling back to rule-based: %s", exc)

        return self.rule_based_reply(user_message, profile, lang)

    def _ask_gemini(self, user_message: str, profile: UserProfile | None, lang: str) -> str:
        lang_instruction = "Respond concisely in Vietnamese." if lang == "vi" else "Respond concisely in English."
        context = ""
        if profile is not None:
            nutri = calculate_nutrition(profile)
            context = (
                f"User profile: gender={profile.gender}, age={profile.age}, "
                f"height={profile.height_cm}cm, weight={profile.weight_kg}kg, "
                f"goal={profile.goal}, environment={profile.environment}, "
                f"equipment={profile.equipment}, days_per_week={profile.days_per_week}, "
                f"TDEE={nutri.tdee}kcal, target={nutri.target_kcal}kcal, protein={nutri.protein_g}g."
            )

        prompt = (
            "You are a certified personal trainer & sports nutritionist on Telegram. "
            f"{lang_instruction} Keep formatting clean with short bullet points (max 180 words). "
            f"{context}\n\nUser question: {user_message}"
        )
        response = self._client.models.generate_content(
            model=self.model,
            contents=prompt,
        )
        text = getattr(response, "text", None)
        if not text:
            raise ValueError("Empty Gemini response")
        return text.strip()

    def rule_based_reply(self, user_message: str, profile: UserProfile | None, lang: str) -> str:
        """Deterministic keyword-based assistant that works offline without any API key."""
        msg = user_message.lower().strip()

        today_keywords = ("hôm nay", "hom nay", "tập gì", "tap gi", "today", "workout", "schedule", "lịch")
        food_keywords = ("ăn gì", "an gi", "menu", "thực đơn", "thuc don", "eat", "food", "calo", "protein", "macro")
        sore_keywords = ("đau", "dau", "mỏi", "moi", "sore", "pain", "doms", "injury", "chấn thương")

        if any(k in msg for k in today_keywords):
            return self.i18n.t("ai.rule_today", lang)
        if any(k in msg for k in food_keywords):
            return self.i18n.t("ai.rule_nutrition", lang)
        if any(k in msg for k in sore_keywords):
            protein_g = calculate_nutrition(profile).protein_g if profile else 120
            return self.i18n.t("ai.rule_soreness", lang, protein_g=protein_g)

        return self.i18n.t("ai.rule_fallback", lang)
