"""Background JobQueue tasks for per-user timezone-aware workout reminders."""

from __future__ import annotations

import logging

from telegram import InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import ContextTypes

from bot.handlers import get_local_now, get_services

logger = logging.getLogger(__name__)


async def check_daily_reminders(context: ContextTypes.DEFAULT_TYPE) -> None:
    """Scan users every minute and send workout reminders matching their local HH:MM."""
    svc = get_services(context)
    users = svc.db.get_users_with_reminders()

    for profile in users:
        try:
            now = get_local_now(profile.timezone, svc.settings.default_timezone)
            current_hhmm = now.strftime("%H:%M")
            today_str = now.date().isoformat()

            if profile.reminder_time != current_hhmm:
                continue
            if profile.last_reminded_date == today_str:
                continue

            plan = svc.db.get_weekly_plan(profile.user_id)
            day_plan = plan["days"].get(str(now.weekday())) if plan else None
            if not day_plan:
                # Skip reminder on recovery/rest days
                svc.db.mark_reminded(profile.user_id, today_str)
                continue

            lang = profile.language
            day_name = svc.i18n.t(f"labels.days.{now.weekday()}", lang)
            text = svc.i18n.t(
                "reminder.message",
                lang,
                day_name=day_name,
                session_name=day_plan["session_name"],
            )
            markup = InlineKeyboardMarkup(
                [[InlineKeyboardButton(svc.i18n.t("buttons.open_today", lang), callback_data="wk_open")]]
            )
            await context.bot.send_message(
                chat_id=profile.user_id,
                text=text,
                reply_markup=markup,
                parse_mode="Markdown",
            )
            svc.db.mark_reminded(profile.user_id, today_str)
            logger.info("Sent daily reminder to user %s at %s (%s)", profile.user_id, current_hhmm, profile.timezone)
        except Exception as exc:
            logger.warning("Failed to send reminder to user %s: %s", profile.user_id, exc)
