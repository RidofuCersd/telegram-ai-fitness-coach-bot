"""Natural language message handler and global error handler."""

from __future__ import annotations

import logging

from telegram import Update
from telegram.ext import ContextTypes, MessageHandler, filters

from bot.handlers import get_services

logger = logging.getLogger(__name__)


async def on_natural_message(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Handle free-text messages via Gemini AI or rule-based assistant."""
    svc = get_services(context)
    user = update.effective_user
    if not user or not update.message or not update.message.text:
        return

    profile = svc.db.get_user(user.id)
    lang = profile.language if profile else "vi"
    reply_text = await svc.assistant.reply(update.message.text, profile, lang)
    await update.message.reply_text(reply_text, parse_mode="Markdown")


async def global_error_handler(update: object, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Log errors and notify the affected user without crashing the bot for others."""
    logger.exception("Unhandled exception while processing update %s", update, exc_info=context.error)

    if isinstance(update, Update) and update.effective_message:
        svc = context.bot_data.get("services")
        lang = "vi"
        if svc and update.effective_user:
            try:
                lang = svc.db.get_user_language(update.effective_user.id)
            except Exception:
                lang = "vi"
        msg = svc.i18n.t("errors.generic", lang) if svc else "An error occurred. Please try again."
        try:
            await update.effective_message.reply_text(msg)
        except Exception:
            pass


def register_chat_handlers(app) -> None:
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, on_natural_message))
    app.add_error_handler(global_error_handler)
