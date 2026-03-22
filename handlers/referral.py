from aiogram import Router, F, Bot
from aiogram.types import CallbackQuery, Message
from aiogram.filters import Command
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup

from database import db
from keyboards import referral_keyboard, back_to_plans_keyboard
from config import config

router = Router()


class WithdrawFSM(StatesGroup):
    waiting_amount = State()
    waiting_details = State()


def _user_display(user: dict) -> str:
    if user.get("username"):
        return f"@{user['username']}"
    return user.get("full_name") or f"id{user['user_id']}"


async def _get_bot_username(bot: Bot) -> str:
    me = await bot.get_me()
    return me.username


@router.callback_query(F.data == "referral")
async def show_referral(callback: CallbackQuery, bot: Bot):
    user = await db.get_user(callback.from_user.id)
    stats = await db.get_referral_stats(callback.from_user.id)
    bot_username = await _get_bot_username(bot)

    ref_code = user.get("ref_code", "")
    ref_link = f"https://t.me/{bot_username}?start=ref_{ref_code}"

    text = (
        "👥 <b>Реферальная программа</b>\n\n"
        f"Вы получаете <b>{config.REFERRAL_PERCENT}% от каждой оплаты</b> приглашённого.\n"
        f"Деньги зачисляются на баланс бота — можно вывести от {config.REFERRAL_MIN_WITHDRAW} ₽.\n\n"
        "━━━━━━━━━━━━━━━━━━\n"
        f"🔗 Ваша ссылка:\n<code>{ref_link}</code>\n"
        "━━━━━━━━━━━━━━━━━━\n\n"
        f"👤 Приглашено: <b>{stats['invited']}</b> чел.\n"
        f"💳 Из них оплатили: <b>{stats['paid_refs']}</b> чел.\n"
        f"💰 Заработано всего: <b>{stats['earned_total']} ₽</b>\n"
        f"💼 Доступно к выводу: <b>{stats['balance']} ₽</b>\n\n"
        "<i>Поделитесь ссылкой — и зарабатывайте пассивно!</i>"
    )
    await callback.message.edit_text(
        text,
        reply_markup=referral_keyboard(ref_link),
        parse_mode="HTML"
    )


@router.callback_query(F.data == "ref_leaderboard")
async def show_leaderboard(callback: CallbackQuery):
    top = await db.get_top_referrers(limit=10)

    if not top:
        await callback.answer("Пока никто не привёл рефералов", show_alert=True)
        return

    medals = ["🥇", "🥈", "🥉"] + ["4️⃣", "5️⃣", "6️⃣", "7️⃣", "8️⃣", "9️⃣", "🔟"]
    lines = []
    for i, row in enumerate(top):
        name = f"@{row['username']}" if row["username"] else (row["full_name"] or f"User{row['user_id']}")
        lines.append(
            f"{medals[i]} {name} — <b>{row['refs_count']}</b> реф. · <b>{row['earned']} ₽</b>"
        )

    from aiogram.types import InlineKeyboardMarkup, InlineKeyboardButton
    kb = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="◀️ Назад", callback_data="referral")]
    ])
    await callback.message.edit_text(
        "🏆 <b>Топ рефереров</b>\n\n" + "\n".join(lines),
        reply_markup=kb,
        parse_mode="HTML"
    )


@router.callback_query(F.data == "ref_withdraw")
async def withdraw_start(callback: CallbackQuery, state: FSMContext):
    stats = await db.get_referral_stats(callback.from_user.id)
    balance = stats["balance"]

    if balance < config.REFERRAL_MIN_WITHDRAW:
        await callback.answer(
            f"Минимальная сумма для вывода — {config.REFERRAL_MIN_WITHDRAW} ₽.\n"
            f"Ваш баланс: {balance} ₽",
            show_alert=True
        )
        return

    await state.set_state(WithdrawFSM.waiting_amount)
    await state.update_data(balance=balance)

    from aiogram.types import InlineKeyboardMarkup, InlineKeyboardButton
    kb = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="◀️ Отмена", callback_data="referral")]
    ])
    await callback.message.edit_text(
        f"💸 <b>Вывод средств</b>\n\n"
        f"Ваш баланс: <b>{balance} ₽</b>\n"
        f"Минимальная сумма: <b>{config.REFERRAL_MIN_WITHDRAW} ₽</b>\n\n"
        f"Введите сумму для вывода:",
        reply_markup=kb,
        parse_mode="HTML"
    )


@router.message(WithdrawFSM.waiting_amount)
async def withdraw_amount(message: Message, state: FSMContext):
    try:
        amount = int(message.text.strip())
    except ValueError:
        await message.answer("❌ Введите целое число, например: 200")
        return

    data = await state.get_data()
    balance = data.get("balance", 0)

    if amount < config.REFERRAL_MIN_WITHDRAW:
        await message.answer(f"❌ Минимум {config.REFERRAL_MIN_WITHDRAW} ₽")
        return
    if amount > balance:
        await message.answer(f"❌ Недостаточно средств. Доступно: {balance} ₽")
        return

    await state.update_data(withdraw_amount=amount)
    await state.set_state(WithdrawFSM.waiting_details)
    await message.answer(
        f"✅ Сумма: <b>{amount} ₽</b>\n\n"
        "Укажите реквизиты для перевода:\n"
        "<i>Например: «СБП, Сбербанк, +7 900 000-00-00, Иван И.»</i>",
        parse_mode="HTML"
    )


@router.message(WithdrawFSM.waiting_details)
async def withdraw_details(message: Message, state: FSMContext, bot: Bot):
    details = message.text.strip()
    data = await state.get_data()
    amount = data.get("withdraw_amount", 0)

    ok = await db.request_withdrawal(message.from_user.id, amount, details)
    await state.clear()

    if not ok:
        await message.answer("❌ Ошибка. Попробуйте позже.")
        return

    from keyboards import main_menu
    is_prem = await db.is_premium(message.from_user.id)
    is_pro = await db.is_pro(message.from_user.id)

    await message.answer(
        f"✅ <b>Заявка на вывод отправлена!</b>\n\n"
        f"Сумма: <b>{amount} ₽</b>\n"
        f"Реквизиты: <code>{details}</code>\n\n"
        f"Администратор обработает заявку в течение 24 часов.",
        reply_markup=main_menu(is_prem, is_pro),
        parse_mode="HTML"
    )

    # Уведомить админов
    user = await db.get_user(message.from_user.id)
    name = _user_display(user)
    for admin_id in config.ADMIN_IDS:
        try:
            from aiogram.types import InlineKeyboardMarkup, InlineKeyboardButton
            kb = InlineKeyboardMarkup(inline_keyboard=[
                [InlineKeyboardButton(text="💸 Заявки на вывод", callback_data="admin_withdrawals")]
            ])
            await bot.send_message(
                admin_id,
                f"💸 <b>Новая заявка на вывод</b>\n\n"
                f"От: {name} (id: <code>{message.from_user.id}</code>)\n"
                f"Сумма: <b>{amount} ₽</b>\n"
                f"Реквизиты: <code>{details}</code>",
                parse_mode="HTML",
                reply_markup=kb
            )
        except Exception:
            pass
