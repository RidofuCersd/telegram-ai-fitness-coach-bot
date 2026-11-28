"""Shared handler utilities and service accessors."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from zoneinfo import ZoneInfo

from telegram.ext import ContextTypes

from bot.ai_assistant import FitnessAssistant
from bot.config import Settings
from bot.database import Database
from bot.i18n import I18n
from bot.planner import ExercisePlanner


@dataclass(frozen=True)
class Services:
    """Container for application-wide singleton services stored in bot_data."""

    settings: Settings
    db: Database
    i18n: I18n
    planner: ExercisePlanner
    assistant: FitnessAssistant


def get_services(context: ContextTypes.DEFAULT_TYPE) -> Services:
    """Retrieve Services from application bot_data."""
    return context.bot_data["services"]


def get_local_now(tz_name: str, fallback: str = "Asia/Ho_Chi_Minh") -> datetime:
    """Return current datetime in the user's timezone."""
    try:
        return datetime.now(ZoneInfo(tz_name))
    except Exception:
        return datetime.now(ZoneInfo(fallback))
