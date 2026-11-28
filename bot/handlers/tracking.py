"""Tracking & utility handlers: /nutrition, /stats, /weight, /lang, /help."""

from __future__ import annotations

import logging

from telegram import InlineKeyboardButton, InlineKeyboardMarkup, Update
from telegram.ext import CallbackQueryHandler, CommandHandler, ContextTypes

from bot.handlers import get_local_now, get_services
from bot.nutrition import calculate_nutrition

logger = logging.getLogger(__name__)


async def cmd_help(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    svc = get_services(context)
    user = update.effective_user
    lang = svc.db.get_user_language(user.id) if user else "vi"
    await update.message.reply_text(svc.i18n.t("help.text", lang), parse_mode="Markdown")


async def cmd_nutrition(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    svc = get_services(context)
    user = update.effective_user
    if not user or not update.message:
        return

    profile = svc.db.get_user(user.id)
    if not profile:
        await update.message.reply_text(svc.i18n.t("workout.no_profile", "vi"))
        return

    lang = profile.language
    nutri = calculate_nutrition(profile)
    menu_key = f"nutrition.menu_{profile.goal}"

    text = (
        f"{svc.i18n.t('nutrition.header', lang)}\n\n"
        + svc.i18n.t(
            "nutrition.metrics",
            lang,
            bmi=nutri.bmi,
            bmi_status=svc.i18n.t(nutri.bmi_key, lang),
            bmr=nutri.bmr,
            tdee=nutri.tdee,
            goal=svc.i18n.t(f"labels.goal_{profile.goal}", lang),
            target_kcal=nutri.target_kcal,
            protein_g=nutri.protein_g,
            carbs_g=nutri.carbs_g,
            fat_g=nutri.fat_g,
        )
        + svc.i18n.t(menu_key, lang)
    )
    await update.message.reply_text(text, parse_mode="Markdown")


async def cmd_stats(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    svc = get_services(context)
    user = update.effective_user
    if not user or not update.message:
        return

    profile = svc.db.get_user(user.id)
    if not profile:
        await update.message.reply_text(svc.i18n.t("workout.no_profile", "vi"))
        return

    lang = profile.language
    now = get_local_now(profile.timezone, svc.settings.default_timezone)
    stats = svc.db.get_stats(user.id, now.date())

    diff = stats["weight_diff"]
    if diff is None:
        diff_str = svc.i18n.t("stats.no_weight_diff", lang)
    elif diff > 0:
        diff_str = f"+{diff} kg"
    else:
        diff_str = f"{diff} kg"

    text = (
        f"{svc.i18n.t('stats.header', lang)}\n\n"
        + svc.i18n.t(
            "stats.body",
            lang,
            streak=stats["streak"],
            week_count=stats["week_count"],
            month_count=stats["month_count"],
            total_count=stats["total_count"],
            current_weight=stats["current_weight"] or profile.weight_kg,
            weight_diff=diff_str,
        )
    )
    await update.message.reply_text(text, parse_mode="Markdown")


async def cmd_weight(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    svc = get_services(context)
    user = update.effective_user
    if not user or not update.message:
        return

    profile = svc.db.get_user(user.id)
    if not profile:
        await update.message.reply_text(svc.i18n.t("workout.no_profile", "vi"))
        return

    lang = profile.language
    if not context.args:
        await update.message.reply_text(svc.i18n.t("stats.weight_usage", lang), parse_mode="Markdown")
        return

    raw = context.args[0].strip().replace(",", ".")
    try:
        new_weight = float(raw)
        if not (30.0 <= new_weight <= 250.0):
            raise ValueError
    except ValueError:
        await update.message.reply_text(svc.i18n.t("stats.weight_invalid", lang), parse_mode="Markdown")
        return

    new_weight = round(new_weight, 1)
    prev_weight = svc.db.log_weight(user.id, new_weight)
    if prev_weight is None:
        diff_text = svc.i18n.t("stats.no_weight_diff", lang)
    else:
        delta = round(new_weight - prev_weight, 1)
        diff_text = f"+{delta} kg" if delta > 0 else f"{delta} kg"

    await update.message.reply_text(
        svc.i18n.t("stats.weight_updated", lang, weight=new_weight, diff_text=diff_text),
        parse_mode="Markdown",
    )


async def cmd_lang(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    svc = get_services(context)
    user = update.effective_user
    lang = svc.db.get_user_language(user.id) if user else "vi"

    keyboard = InlineKeyboardMarkup(
        [
            [
                InlineKeyboardButton(svc.i18n.t("buttons.lang_vi", "vi"), callback_data="set_lang:vi"),
                InlineKeyboardButton(svc.i18n.t("buttons.lang_en", "en"), callback_data="set_lang:en"),
            ]
        ]
    )
    await update.message.reply_text(svc.i18n.t("lang.choose", lang), reply_markup=keyboard)


async def on_lang_switch(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    svc = get_services(context)
    query = update.callback_query
    user = update.effective_user
    if not query or not user:
        return

    await query.answer()
    new_lang = query.data.split(":", 1)[1]
    svc.db.set_user_language(user.id, new_lang)
    await query.edit_message_text(svc.i18n.t("lang.updated", new_lang), parse_mode="Markdown")


def register_tracking_handlers(app) -> None:
    app.add_handler(CommandHandler("help", cmd_help))
    app.add_handler(CommandHandler("nutrition", cmd_nutrition))
    app.add_handler(CommandHandler("stats", cmd_stats))
    app.add_handler(CommandHandler("weight", cmd_weight))
    app.add_handler(CommandHandler("lang", cmd_lang))
    app.add_handler(CallbackQueryHandler(on_lang_switch, pattern=r"^set_lang:"))
