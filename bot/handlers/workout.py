"""Workout handlers: /today, /plan, check-in, guide pagination, swap, and rest timer."""

from __future__ import annotations

import logging
from typing import Any

from telegram import InlineKeyboardButton, InlineKeyboardMarkup, Update
from telegram.ext import CallbackQueryHandler, CommandHandler, ContextTypes

from bot.handlers import get_local_now, get_services

logger = logging.getLogger(__name__)


def _render_today_view(
    svc,
    user_id: int,
    lang: str,
    weekday: int,
    today_str: str,
) -> tuple[str, InlineKeyboardMarkup]:
    plan = svc.db.get_weekly_plan(user_id)
    day_plan = plan["days"].get(str(weekday)) if plan else None
    day_name = svc.i18n.t(f"labels.days.{weekday}", lang)

    if not day_plan:
        return svc.i18n.t("workout.rest_day", lang, day_name=day_name), InlineKeyboardMarkup([])

    log = svc.db.get_or_create_workout_log(user_id, today_str, weekday)
    completed_ids = set(log["completed_exercises"])

    lines = [
        svc.i18n.t(
            "workout.today_header",
            lang,
            day_name=day_name,
            session_name=day_plan["session_name"],
            rest_sec=day_plan["rest_sec"],
        ),
        "",
    ]

    toggle_buttons: list[InlineKeyboardButton] = []
    for idx, item in enumerate(day_plan["exercises"], start=1):
        ex = svc.planner.get_exercise(item["id"])
        ex_name = ex["name"][lang] if ex else item["id"]
        is_done = item["id"] in completed_ids
        status = "✅" if is_done else "⬜"
        lines.append(
            svc.i18n.t(
                "workout.exercise_line",
                lang,
                status=status,
                idx=idx,
                name=ex_name,
                sets=item["sets"],
                reps=item["reps"],
            )
        )
        toggle_buttons.append(
            InlineKeyboardButton(f"{status} {idx}", callback_data=f"wk_tog:{weekday}:{idx - 1}")
        )

    if log["is_completed"]:
        lines.append(svc.i18n.t("workout.completed_banner", lang))

    rows: list[list[InlineKeyboardButton]] = []
    for i in range(0, len(toggle_buttons), 3):
        rows.append(toggle_buttons[i : i + 3])

    rows.append(
        [
            InlineKeyboardButton(svc.i18n.t("buttons.guide", lang), callback_data=f"wk_guide:{weekday}:0"),
            InlineKeyboardButton(svc.i18n.t("buttons.swap_menu", lang), callback_data=f"wk_swapmenu:{weekday}"),
        ]
    )
    rows.append(
        [
            InlineKeyboardButton(svc.i18n.t("buttons.timer_60", lang), callback_data="wk_timer:60"),
            InlineKeyboardButton(svc.i18n.t("buttons.timer_90", lang), callback_data="wk_timer:90"),
            InlineKeyboardButton(svc.i18n.t("buttons.timer_120", lang), callback_data="wk_timer:120"),
        ]
    )
    if not log["is_completed"]:
        rows.append(
            [InlineKeyboardButton(svc.i18n.t("buttons.complete_workout", lang), callback_data=f"wk_done:{weekday}")]
        )

    return "\n".join(lines), InlineKeyboardMarkup(rows)


async def cmd_today(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    svc = get_services(context)
    user = update.effective_user
    if not user:
        return

    profile = svc.db.get_user(user.id)
    if not profile:
        await update.effective_message.reply_text(svc.i18n.t("workout.no_profile", "vi"))
        return

    now = get_local_now(profile.timezone, svc.settings.default_timezone)
    text, markup = _render_today_view(svc, user.id, profile.language, now.weekday(), now.date().isoformat())
    await update.effective_message.reply_text(
        text,
        reply_markup=markup if markup.inline_keyboard else None,
        parse_mode="Markdown",
    )


async def cmd_plan(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    svc = get_services(context)
    user = update.effective_user
    if not user or not update.message:
        return

    profile = svc.db.get_user(user.id)
    if not profile:
        await update.message.reply_text(svc.i18n.t("workout.no_profile", "vi"))
        return

    lang = profile.language
    plan = svc.db.get_weekly_plan(user.id)
    if not plan:
        plan = svc.planner.generate_weekly_plan(profile)
        svc.db.save_weekly_plan(user.id, plan)

    split_name = svc.i18n.t(f"labels.split_{profile.days_per_week}", lang)
    lines = [svc.i18n.t("workout.plan_header", lang, split_name=split_name)]

    for wd in range(7):
        day_name = svc.i18n.t(f"labels.days.{wd}", lang)
        day_data = plan["days"].get(str(wd))
        if not day_data:
            lines.append(svc.i18n.t("workout.plan_rest_day", lang, day_name=day_name))
            continue

        lines.append(
            svc.i18n.t(
                "workout.plan_day_header",
                lang,
                day_name=day_name,
                session_name=day_data["session_name"],
            )
        )
        for idx, item in enumerate(day_data["exercises"], start=1):
            ex = svc.planner.get_exercise(item["id"])
            ex_name = ex["name"][lang] if ex else item["id"]
            lines.append(f"  {idx}. {ex_name} (`{item['sets']}x{item['reps']}`)")

    await update.message.reply_text("\n".join(lines), parse_mode="Markdown")


async def on_workout_callback(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    svc = get_services(context)
    query = update.callback_query
    user = update.effective_user
    if not query or not user:
        return

    profile = svc.db.get_user(user.id)
    if not profile:
        await query.answer(svc.i18n.t("workout.no_profile", "vi"), show_alert=True)
        return

    lang = profile.language
    now = get_local_now(profile.timezone, svc.settings.default_timezone)
    today_str = now.date().isoformat()
    parts = query.data.split(":")
    action = parts[0]

    if action == "wk_open":
        await query.answer()
        text, markup = _render_today_view(svc, user.id, lang, now.weekday(), today_str)
        await query.message.reply_text(
            text,
            reply_markup=markup if markup.inline_keyboard else None,
            parse_mode="Markdown",
        )
        return

    if action == "wk_back":
        await query.answer()
        weekday = int(parts[1])
        text, markup = _render_today_view(svc, user.id, lang, weekday, today_str)
        await query.edit_message_text(text, reply_markup=markup, parse_mode="Markdown")
        return

    if action == "wk_tog":
        await query.answer()
        weekday, ex_idx = int(parts[1]), int(parts[2])
        plan = svc.db.get_weekly_plan(user.id)
        day_plan = plan["days"].get(str(weekday)) if plan else None
        if not day_plan or ex_idx >= len(day_plan["exercises"]):
            return
        ex_id = day_plan["exercises"][ex_idx]["id"]
        svc.db.toggle_exercise_completion(user.id, today_str, weekday, ex_id)
        text, markup = _render_today_view(svc, user.id, lang, weekday, today_str)
        await query.edit_message_text(text, reply_markup=markup, parse_mode="Markdown")
        return

    if action == "wk_done":
        weekday = int(parts[1])
        plan = svc.db.get_weekly_plan(user.id)
        day_plan = plan["days"].get(str(weekday)) if plan else None
        if not day_plan:
            await query.answer()
            return
        all_ids = [item["id"] for item in day_plan["exercises"]]
        newly = svc.db.complete_workout(user.id, today_str, weekday, all_ids)
        msg_key = "workout.marked_complete" if newly else "workout.already_completed"
        await query.answer(svc.i18n.t(msg_key, lang), show_alert=True)
        text, markup = _render_today_view(svc, user.id, lang, weekday, today_str)
        await query.edit_message_text(text, reply_markup=markup, parse_mode="Markdown")
        return

    if action == "wk_guide":
        await query.answer()
        weekday, ex_idx = int(parts[1]), int(parts[2])
        await _show_guide(query, svc, user.id, lang, weekday, ex_idx)
        return

    if action == "wk_swapmenu":
        await query.answer()
        weekday = int(parts[1])
        await _show_swap_menu(query, svc, user.id, lang, weekday)
        return

    if action == "wk_swap":
        weekday, ex_idx = int(parts[1]), int(parts[2])
        plan = svc.db.get_weekly_plan(user.id)
        day_plan = plan["days"].get(str(weekday)) if plan else None
        if not day_plan or ex_idx >= len(day_plan["exercises"]):
            await query.answer()
            return

        old_id = day_plan["exercises"][ex_idx]["id"]
        exclude = {item["id"] for item in day_plan["exercises"]}
        candidate = svc.planner.find_swap_candidate(profile, old_id, exclude)
        if not candidate:
            await query.answer(svc.i18n.t("workout.swap_none", lang), show_alert=True)
            return

        old_ex = svc.planner.get_exercise(old_id)
        old_name = old_ex["name"][lang] if old_ex else old_id
        new_name = candidate["name"][lang]

        day_plan["exercises"][ex_idx]["id"] = candidate["id"]
        svc.db.save_weekly_plan(user.id, plan)
        await query.answer(
            svc.i18n.t("workout.swap_success", lang, old_name=old_name, new_name=new_name).replace("*", ""),
            show_alert=True,
        )
        text, markup = _render_today_view(svc, user.id, lang, weekday, today_str)
        await query.edit_message_text(text, reply_markup=markup, parse_mode="Markdown")
        return

    if action == "wk_timer":
        seconds = int(parts[1])
        await query.answer()
        if context.job_queue is not None:
            context.job_queue.run_once(
                _rest_timer_done,
                when=seconds,
                chat_id=query.message.chat_id,
                data={"seconds": seconds, "lang": lang},
                name=f"rest_{user.id}_{seconds}",
            )
        await query.message.reply_text(
            svc.i18n.t("workout.timer_started", lang, seconds=seconds),
            parse_mode="Markdown",
        )


async def _show_guide(query, svc, user_id: int, lang: str, weekday: int, ex_idx: int) -> None:
    plan = svc.db.get_weekly_plan(user_id)
    day_plan = plan["days"].get(str(weekday)) if plan else None
    if not day_plan or not day_plan["exercises"]:
        return

    total = len(day_plan["exercises"])
    ex_idx = max(0, min(ex_idx, total - 1))
    item = day_plan["exercises"][ex_idx]
    ex = svc.planner.get_exercise(item["id"])
    if not ex:
        return

    text = svc.i18n.t(
        "workout.guide_header",
        lang,
        idx=ex_idx + 1,
        total=total,
        name=ex["name"][lang],
        muscle=svc.i18n.t(f"labels.muscles.{ex['muscle_group']}", lang),
        difficulty=ex["difficulty"].capitalize(),
        sets=item["sets"],
        reps=item["reps"],
        rest=item["rest_sec"],
        instructions=ex["instructions"][lang],
    )

    nav_row: list[InlineKeyboardButton] = []
    if ex_idx > 0:
        nav_row.append(InlineKeyboardButton(svc.i18n.t("buttons.prev", lang), callback_data=f"wk_guide:{weekday}:{ex_idx - 1}"))
    if ex_idx < total - 1:
        nav_row.append(InlineKeyboardButton(svc.i18n.t("buttons.next", lang), callback_data=f"wk_guide:{weekday}:{ex_idx + 1}"))

    rows: list[list[InlineKeyboardButton]] = []
    if nav_row:
        rows.append(nav_row)
    rows.append([InlineKeyboardButton(svc.i18n.t("buttons.back_to_workout", lang), callback_data=f"wk_back:{weekday}")])

    await query.edit_message_text(text, reply_markup=InlineKeyboardMarkup(rows), parse_mode="Markdown")


async def _show_swap_menu(query, svc, user_id: int, lang: str, weekday: int) -> None:
    plan = svc.db.get_weekly_plan(user_id)
    day_plan = plan["days"].get(str(weekday)) if plan else None
    if not day_plan:
        return

    rows: list[list[InlineKeyboardButton]] = []
    for idx, item in enumerate(day_plan["exercises"]):
        ex = svc.planner.get_exercise(item["id"])
        ex_name = ex["name"][lang] if ex else item["id"]
        rows.append([InlineKeyboardButton(f"🔄 {idx + 1}. {ex_name}", callback_data=f"wk_swap:{weekday}:{idx}")])
    rows.append([InlineKeyboardButton(svc.i18n.t("buttons.back_to_workout", lang), callback_data=f"wk_back:{weekday}")])

    await query.edit_message_text(
        svc.i18n.t("workout.swap_choose", lang),
        reply_markup=InlineKeyboardMarkup(rows),
        parse_mode="Markdown",
    )


async def _rest_timer_done(context: ContextTypes.DEFAULT_TYPE) -> None:
    svc = get_services(context)
    data: dict[str, Any] = context.job.data or {}
    seconds = data.get("seconds", 60)
    lang = data.get("lang", "vi")
    await context.bot.send_message(
        chat_id=context.job.chat_id,
        text=svc.i18n.t("workout.timer_done", lang, seconds=seconds),
        parse_mode="Markdown",
    )


def register_workout_handlers(app) -> None:
    app.add_handler(CommandHandler("today", cmd_today))
    app.add_handler(CommandHandler("plan", cmd_plan))
    app.add_handler(CallbackQueryHandler(on_workout_callback, pattern=r"^wk_"))
