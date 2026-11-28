"""Main entrypoint for the Telegram Personalized Fitness Coach Bot."""

from __future__ import annotations

import logging
import sys

from telegram.ext import ApplicationBuilder

from bot.ai_assistant import FitnessAssistant
from bot.config import load_settings, setup_logging
from bot.database import Database
from bot.handlers import Services
from bot.handlers.chat import register_chat_handlers
from bot.handlers.jobs import check_daily_reminders
from bot.handlers.onboarding import build_onboarding_handler
from bot.handlers.tracking import register_tracking_handlers
from bot.handlers.workout import register_workout_handlers
from bot.i18n import I18n
from bot.planner import ExercisePlanner

logger = logging.getLogger(__name__)


def main() -> None:
    settings = load_settings()
    setup_logging(settings.logs_dir)

    if not settings.telegram_bot_token:
        logger.error("TELEGRAM_BOT_TOKEN is missing! Copy .env.example to .env and set your token.")
        sys.exit(1)

    db = Database(settings.db_path)
    i18n = I18n(settings.locales_dir)
    planner = ExercisePlanner(settings.exercises_path)
    assistant = FitnessAssistant(
        api_key=settings.gemini_api_key,
        model=settings.gemini_model,
        i18n=i18n,
    )

    app = ApplicationBuilder().token(settings.telegram_bot_token).build()
    app.bot_data["services"] = Services(
        settings=settings,
        db=db,
        i18n=i18n,
        planner=planner,
        assistant=assistant,
    )

    # Register handlers (ConversationHandler first, then commands, then fallback chat)
    app.add_handler(build_onboarding_handler())
    register_workout_handlers(app)
    register_tracking_handlers(app)
    register_chat_handlers(app)

    if app.job_queue is not None:
        app.job_queue.run_repeating(check_daily_reminders, interval=60, first=15)
        logger.info("Scheduled daily reminder scanner (every 60s)")
    else:
        logger.warning("JobQueue unavailable! Install python-telegram-bot[job-queue].")

    logger.info("Bot started and polling for updates...")
    app.run_polling(drop_pending_updates=True)


if __name__ == "__main__":
    main()
