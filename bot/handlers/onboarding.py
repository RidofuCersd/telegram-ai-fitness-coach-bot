"""Onboarding & profile update ConversationHandler (/start, /profile)."""

from __future__ import annotations

import logging
import re

from telegram import InlineKeyboardButton, InlineKeyboardMarkup, Update
from telegram.ext import (
    CallbackQueryHandler,
    CommandHandler,
    ContextTypes,
    ConversationHandler,
    MessageHandler,
    filters,
)

from bot.database import UserProfile
from bot.handlers import get_services
from bot.nutrition import calculate_nutrition

logger = logging.getLogger(__name__)

(
    STATE_LANG,
    STATE_GENDER,
    STATE_AGE,
    STATE_HEIGHT,
    STATE_WEIGHT,
    STATE_GOAL,
    STATE_ENV,
    STATE_EQUIPMENT,
    STATE_FREQ,
    STATE_REMINDER,
    STATE_CUSTOM_TIME,
) = range(11)

EQUIPMENT_KEYS = [
    "bodyweight",
    "backpack",
    "dumbbells",
    "pullup_bar",
    "bands",
    "bench",
]

TIME_PATTERN = re.compile(r"^([01]?\d|2[0-3]):([0-5]\d)$")


def _get_draft(context: ContextTypes.DEFAULT_TYPE) -> dict:
    return context.user_data.setdefault("onboarding", {})


def _build_equipment_keyboard(selected: set[str], i18n, lang: str) -> InlineKeyboardMarkup:
    rows: list[list[InlineKeyboardButton]] = []
    for key in EQUIPMENT_KEYS:
        mark = "✅" if key in selected else "⬜"
        label = i18n.t(f"buttons.eq_{key}", lang)
        rows.append([InlineKeyboardButton(f"{mark} {label}", callback_data=f"ob_eq:{key}")])
    rows.append([InlineKeyboardButton(i18n.t("buttons.done", lang), callback_data="ob_eq:DONE")])
    return InlineKeyboardMarkup(rows)


async def start_onboarding(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    """Entry point for /start and /profile."""
    svc = get_services(context)
    user = update.effective_user
    if not user or not update.message:
        return ConversationHandler.END

    existing = svc.db.get_user(user.id)
    lang = existing.language if existing else "vi"
    draft = context.user_data["onboarding"] = {"lang": lang}

    keyboard = InlineKeyboardMarkup(
        [
            [
                InlineKeyboardButton(svc.i18n.t("buttons.lang_vi", "vi"), callback_data="ob_lang:vi"),
                InlineKeyboardButton(svc.i18n.t("buttons.lang_en", "en"), callback_data="ob_lang:en"),
            ]
        ]
    )
    await update.message.reply_text(
        svc.i18n.t("onboarding.welcome", draft["lang"]),
        reply_markup=keyboard,
        parse_mode="Markdown",
    )
    return STATE_LANG


async def on_lang_selected(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    svc = get_services(context)
    query = update.callback_query
    await query.answer()

    lang = query.data.split(":", 1)[1]
    draft = _get_draft(context)
    draft["lang"] = lang

    keyboard = InlineKeyboardMarkup(
        [
            [
                InlineKeyboardButton(svc.i18n.t("buttons.male", lang), callback_data="ob_gender:male"),
                InlineKeyboardButton(svc.i18n.t("buttons.female", lang), callback_data="ob_gender:female"),
            ]
        ]
    )
    await query.edit_message_text(
        svc.i18n.t("onboarding.choose_gender", lang),
        reply_markup=keyboard,
        parse_mode="Markdown",
    )
    return STATE_GENDER


async def on_gender_selected(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    svc = get_services(context)
    query = update.callback_query
    await query.answer()

    gender = query.data.split(":", 1)[1]
    draft = _get_draft(context)
    draft["gender"] = gender
    lang = draft.get("lang", "vi")

    await query.edit_message_text(
        svc.i18n.t("onboarding.ask_age", lang),
        parse_mode="Markdown",
    )
    return STATE_AGE


async def on_age_input(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    svc = get_services(context)
    draft = _get_draft(context)
    lang = draft.get("lang", "vi")
    raw = (update.message.text or "").strip()

    try:
        age = int(raw)
        if not (13 <= age <= 90):
            raise ValueError
    except ValueError:
        await update.message.reply_text(svc.i18n.t("onboarding.invalid_age", lang), parse_mode="Markdown")
        return STATE_AGE

    draft["age"] = age
    await update.message.reply_text(svc.i18n.t("onboarding.ask_height", lang), parse_mode="Markdown")
    return STATE_HEIGHT


async def on_height_input(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    svc = get_services(context)
    draft = _get_draft(context)
    lang = draft.get("lang", "vi")
    raw = (update.message.text or "").strip().replace(",", ".")

    try:
        height = float(raw)
        if not (100.0 <= height <= 250.0):
            raise ValueError
    except ValueError:
        await update.message.reply_text(svc.i18n.t("onboarding.invalid_height", lang), parse_mode="Markdown")
        return STATE_HEIGHT

    draft["height_cm"] = round(height, 1)
    await update.message.reply_text(svc.i18n.t("onboarding.ask_weight", lang), parse_mode="Markdown")
    return STATE_WEIGHT


async def on_weight_input(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    svc = get_services(context)
    draft = _get_draft(context)
    lang = draft.get("lang", "vi")
    raw = (update.message.text or "").strip().replace(",", ".")

    try:
        weight = float(raw)
        if not (30.0 <= weight <= 250.0):
            raise ValueError
    except ValueError:
        await update.message.reply_text(svc.i18n.t("onboarding.invalid_weight", lang), parse_mode="Markdown")
        return STATE_WEIGHT

    draft["weight_kg"] = round(weight, 1)
    keyboard = InlineKeyboardMarkup(
        [
            [InlineKeyboardButton(svc.i18n.t("buttons.goal_bulk", lang), callback_data="ob_goal:bulk")],
            [InlineKeyboardButton(svc.i18n.t("buttons.goal_cut", lang), callback_data="ob_goal:cut")],
            [InlineKeyboardButton(svc.i18n.t("buttons.goal_maintain", lang), callback_data="ob_goal:maintain")],
        ]
    )
    await update.message.reply_text(
        svc.i18n.t("onboarding.choose_goal", lang),
        reply_markup=keyboard,
        parse_mode="Markdown",
    )
    return STATE_GOAL


async def on_goal_selected(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    svc = get_services(context)
    query = update.callback_query
    await query.answer()

    draft = _get_draft(context)
    draft["goal"] = query.data.split(":", 1)[1]
    lang = draft.get("lang", "vi")

    keyboard = InlineKeyboardMarkup(
        [
            [InlineKeyboardButton(svc.i18n.t("buttons.env_home", lang), callback_data="ob_env:home")],
            [InlineKeyboardButton(svc.i18n.t("buttons.env_gym", lang), callback_data="ob_env:gym")],
        ]
    )
    await query.edit_message_text(
        svc.i18n.t("onboarding.choose_env", lang),
        reply_markup=keyboard,
        parse_mode="Markdown",
    )
    return STATE_ENV


async def on_env_selected(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    svc = get_services(context)
    query = update.callback_query
    await query.answer()

    env = query.data.split(":", 1)[1]
    draft = _get_draft(context)
    draft["environment"] = env
    lang = draft.get("lang", "vi")

    if env == "gym":
        draft["equipment"] = ["gym_barbell", "dumbbells", "gym_cable", "gym_machine", "pullup_bar", "bench"]
        return await _prompt_frequency(query, svc, lang)

    selected = set(draft.get("equipment", ["bodyweight"]))
    draft["equipment"] = list(selected)
    await query.edit_message_text(
        svc.i18n.t("onboarding.choose_equipment", lang),
        reply_markup=_build_equipment_keyboard(selected, svc.i18n, lang),
        parse_mode="Markdown",
    )
    return STATE_EQUIPMENT


async def on_equipment_toggled(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    svc = get_services(context)
    query = update.callback_query
    draft = _get_draft(context)
    lang = draft.get("lang", "vi")

    action = query.data.split(":", 1)[1]
    selected = set(draft.get("equipment", []))

    if action == "DONE":
        if not selected:
            await query.answer(svc.i18n.t("onboarding.equipment_required", lang), show_alert=True)
            return STATE_EQUIPMENT
        await query.answer()
        draft["equipment"] = sorted(selected)
        return await _prompt_frequency(query, svc, lang)

    await query.answer()
    if action in selected:
        selected.remove(action)
    else:
        selected.add(action)
    draft["equipment"] = list(selected)

    await query.edit_message_reply_markup(
        reply_markup=_build_equipment_keyboard(selected, svc.i18n, lang)
    )
    return STATE_EQUIPMENT


async def _prompt_frequency(query, svc, lang: str) -> int:
    keyboard = InlineKeyboardMarkup(
        [
            [
                InlineKeyboardButton(svc.i18n.t("buttons.freq_3", lang), callback_data="ob_freq:3"),
                InlineKeyboardButton(svc.i18n.t("buttons.freq_4", lang), callback_data="ob_freq:4"),
                InlineKeyboardButton(svc.i18n.t("buttons.freq_5", lang), callback_data="ob_freq:5"),
            ]
        ]
    )
    await query.edit_message_text(
        svc.i18n.t("onboarding.choose_frequency", lang),
        reply_markup=keyboard,
        parse_mode="Markdown",
    )
    return STATE_FREQ


async def on_freq_selected(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    svc = get_services(context)
    query = update.callback_query
    await query.answer()

    draft = _get_draft(context)
    draft["days_per_week"] = int(query.data.split(":", 1)[1])
    lang = draft.get("lang", "vi")

    keyboard = InlineKeyboardMarkup(
        [
            [
                InlineKeyboardButton(svc.i18n.t("buttons.rem_0630", lang), callback_data="ob_rem:06:30"),
                InlineKeyboardButton(svc.i18n.t("buttons.rem_1700", lang), callback_data="ob_rem:17:00"),
            ],
            [
                InlineKeyboardButton(svc.i18n.t("buttons.rem_1730", lang), callback_data="ob_rem:17:30"),
                InlineKeyboardButton(svc.i18n.t("buttons.rem_1830", lang), callback_data="ob_rem:18:30"),
            ],
            [
                InlineKeyboardButton(svc.i18n.t("buttons.rem_custom", lang), callback_data="ob_rem:CUSTOM"),
                InlineKeyboardButton(svc.i18n.t("buttons.rem_off", lang), callback_data="ob_rem:OFF"),
            ],
        ]
    )
    await query.edit_message_text(
        svc.i18n.t("onboarding.choose_reminder", lang, tz=svc.settings.default_timezone),
        reply_markup=keyboard,
        parse_mode="Markdown",
    )
    return STATE_REMINDER


async def on_reminder_selected(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    svc = get_services(context)
    query = update.callback_query
    await query.answer()

    choice = query.data.split(":", 1)[1]
    draft = _get_draft(context)
    lang = draft.get("lang", "vi")

    if choice == "CUSTOM":
        await query.edit_message_text(
            svc.i18n.t("onboarding.ask_custom_time", lang),
            parse_mode="Markdown",
        )
        return STATE_CUSTOM_TIME

    reminder_time = None if choice == "OFF" else choice
    return await _finalize_onboarding(query, update, context, reminder_time, is_callback=True)


async def on_custom_time_input(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    svc = get_services(context)
    draft = _get_draft(context)
    lang = draft.get("lang", "vi")
    raw = (update.message.text or "").strip()

    match = TIME_PATTERN.match(raw)
    if not match:
        await update.message.reply_text(svc.i18n.t("onboarding.invalid_time", lang), parse_mode="Markdown")
        return STATE_CUSTOM_TIME

    hh, mm = int(match.group(1)), int(match.group(2))
    normalized = f"{hh:02d}:{mm:02d}"
    return await _finalize_onboarding(update.message, update, context, normalized, is_callback=False)


async def _finalize_onboarding(
    target,
    update: Update,
    context: ContextTypes.DEFAULT_TYPE,
    reminder_time: str | None,
    is_callback: bool,
) -> int:
    svc = get_services(context)
    draft = _get_draft(context)
    user = update.effective_user
    lang = draft.get("lang", "vi")

    profile = UserProfile(
        user_id=user.id,
        username=user.username,
        language=lang,
        gender=draft["gender"],
        age=draft["age"],
        height_cm=draft["height_cm"],
        weight_kg=draft["weight_kg"],
        goal=draft["goal"],
        environment=draft["environment"],
        equipment=draft["equipment"],
        days_per_week=draft["days_per_week"],
        reminder_time=reminder_time,
        timezone=svc.settings.default_timezone,
    )

    svc.db.upsert_user(profile)
    plan = svc.planner.generate_weekly_plan(profile)
    svc.db.save_weekly_plan(user.id, plan)

    nutri = calculate_nutrition(profile)
    eq_names = (
        svc.i18n.t("labels.env_gym", lang)
        if profile.environment == "gym"
        else ", ".join(svc.i18n.t(f"buttons.eq_{eq}", lang) for eq in profile.equipment)
    )
    summary_text = (
        f"{svc.i18n.t('onboarding.summary_title', lang)}\n\n"
        + svc.i18n.t(
            "onboarding.summary_body",
            lang,
            gender=svc.i18n.t(f"labels.gender_{profile.gender}", lang),
            age=profile.age,
            height=profile.height_cm,
            weight=profile.weight_kg,
            bmi=nutri.bmi,
            bmi_status=svc.i18n.t(nutri.bmi_key, lang),
            tdee=nutri.tdee,
            goal=svc.i18n.t(f"labels.goal_{profile.goal}", lang),
            target_kcal=nutri.target_kcal,
            protein_g=nutri.protein_g,
            env=svc.i18n.t(f"labels.env_{profile.environment}", lang),
            equipment=eq_names,
            freq=profile.days_per_week,
            split_name=svc.i18n.t(f"labels.split_{profile.days_per_week}", lang),
            reminder=reminder_time or svc.i18n.t("labels.reminder_off", lang),
        )
    )

    context.user_data.pop("onboarding", None)
    if is_callback:
        await target.edit_message_text(summary_text, parse_mode="Markdown")
    else:
        await target.reply_text(summary_text, parse_mode="Markdown")

    logger.info("User %s completed onboarding (env=%s, freq=%s)", user.id, profile.environment, profile.days_per_week)
    return ConversationHandler.END


async def cancel_onboarding(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    svc = get_services(context)
    user = update.effective_user
    lang = _get_draft(context).get("lang") or (svc.db.get_user_language(user.id) if user else "vi")
    context.user_data.pop("onboarding", None)
    if update.message:
        await update.message.reply_text(svc.i18n.t("onboarding.cancelled", lang))
    return ConversationHandler.END


def build_onboarding_handler() -> ConversationHandler:
    return ConversationHandler(
        entry_points=[
            CommandHandler("start", start_onboarding),
            CommandHandler("profile", start_onboarding),
        ],
        states={
            STATE_LANG: [CallbackQueryHandler(on_lang_selected, pattern=r"^ob_lang:")],
            STATE_GENDER: [CallbackQueryHandler(on_gender_selected, pattern=r"^ob_gender:")],
            STATE_AGE: [MessageHandler(filters.TEXT & ~filters.COMMAND, on_age_input)],
            STATE_HEIGHT: [MessageHandler(filters.TEXT & ~filters.COMMAND, on_height_input)],
            STATE_WEIGHT: [MessageHandler(filters.TEXT & ~filters.COMMAND, on_weight_input)],
            STATE_GOAL: [CallbackQueryHandler(on_goal_selected, pattern=r"^ob_goal:")],
            STATE_ENV: [CallbackQueryHandler(on_env_selected, pattern=r"^ob_env:")],
            STATE_EQUIPMENT: [CallbackQueryHandler(on_equipment_toggled, pattern=r"^ob_eq:")],
            STATE_FREQ: [CallbackQueryHandler(on_freq_selected, pattern=r"^ob_freq:")],
            STATE_REMINDER: [CallbackQueryHandler(on_reminder_selected, pattern=r"^ob_rem:")],
            STATE_CUSTOM_TIME: [MessageHandler(filters.TEXT & ~filters.COMMAND, on_custom_time_input)],
        },
        fallbacks=[CommandHandler("cancel", cancel_onboarding)],
        allow_reentry=True,
    )
