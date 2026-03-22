import asyncio
import logging
from aiogram import Router, F, Bot
from aiogram.types import Message, CallbackQuery, InlineKeyboardMarkup, InlineKeyboardButton
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup

from config import config
from database import db
from keyboards import broadcast_confirm_keyboard, admin_keyboard

router = Router()
logger = logging.getLogger(__name__)

TARGET_LABELS = {
    "all": "всем пользователям",
    "premium": "только платным",
    "free": "только free-пользователям",
}


class BroadcastFSM(StatesGroup):
    waiting_text = State()
    waiting_confirm = State()


def is_admin(user_id: int) -> bool:
    return user_id in config.ADMIN_IDS


# ── Запуск рассылки ────────────────────────────────────────────────────────────

@router.callback_query(F.data.in_({"broadcast_all", "broadcast_premium", "broadcast_free"}))
async def broadcast_start(callback: CallbackQuery, state: FSMContext):
    if not is_admin(callback.from_user.id):
        return
    target = callback.data.replace("broadcast_", "")
    await state.set_state(BroadcastFSM.waiting_text)
    await state.update_data(target=target)

    kb = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="❌ Отмена", callback_data="admin_cancel_broadcast")]
    ])
    await callback.message.edit_text(
        f"📢 <b>Рассылка — {TARGET_LABELS[target]}</b>\n\n"
        "Отправьте текст сообщения.\n"
        "Поддерживается HTML-форматирование: <b>жирный</b>, <i>курсив</i>, <code>код</code>.\n\n"
        "Можно добавить кнопку в формате:\n"
        "<code>[Текст кнопки|https://ссылка.ru]</code> — в конце текста.",
        reply_markup=kb,
        parse_mode="HTML"
    )


@router.message(BroadcastFSM.waiting_text)
async def broadcast_got_text(message: Message, state: FSMContext):
    if not is_admin(message.from_user.id):
        return

    text = message.text or message.caption or ""
    await state.update_data(text=text)
    await state.set_state(BroadcastFSM.waiting_confirm)

    data = await state.get_data()
    target = data["target"]
    user_ids = await db.get_all_user_ids(target)

    # Парсим кнопку из текста, если есть
    clean_text, inline_kb = _parse_button(text)

    await message.answer(
        f"📋 <b>Предпросмотр рассылки</b>\n"
        f"Получателей: <b>{len(user_ids)}</b> ({TARGET_LABELS[target]})\n\n"
        "── Сообщение будет выглядеть так ──",
        parse_mode="HTML"
    )
    await message.answer(clean_text, reply_markup=inline_kb, parse_mode="HTML")
    await message.answer(
        "Всё верно? Отправляем?",
        reply_markup=broadcast_confirm_keyboard(target)
    )


@router.callback_query(F.data.startswith("broadcast_send_"))
async def broadcast_send(callback: CallbackQuery, state: FSMContext, bot: Bot):
    if not is_admin(callback.from_user.id):
        return

    data = await state.get_data()
    text = data.get("text", "")
    target = callback.data.replace("broadcast_send_", "")
    await state.clear()

    user_ids = await db.get_all_user_ids(target)
    clean_text, inline_kb = _parse_button(text)

    await callback.message.edit_text(
        f"⏳ Отправляю {len(user_ids)} сообщений..."
    )

    sent, fail = 0, 0
    for uid in user_ids:
        try:
            await bot.send_message(uid, clean_text, reply_markup=inline_kb, parse_mode="HTML")
            sent += 1
        except Exception:
            fail += 1
        await asyncio.sleep(0.05)  # ~20 msg/sec, безопасно

    await db.save_broadcast(callback.from_user.id, text, target, sent, fail)

    await callback.message.edit_text(
        f"✅ <b>Рассылка завершена!</b>\n\n"
        f"📨 Отправлено: <b>{sent}</b>\n"
        f"❌ Ошибок: <b>{fail}</b>",
        reply_markup=admin_keyboard(),
        parse_mode="HTML"
    )


@router.callback_query(F.data == "admin_cancel_broadcast")
async def cancel_broadcast(callback: CallbackQuery, state: FSMContext):
    if not is_admin(callback.from_user.id):
        return
    await state.clear()
    await callback.message.edit_text(
        "❌ Рассылка отменена.",
        reply_markup=admin_keyboard()
    )


# ── Заявки на вывод ───────────────────────────────────────────────────────────

@router.callback_query(F.data == "admin_withdrawals")
async def show_withdrawals(callback: CallbackQuery):
    if not is_admin(callback.from_user.id):
        return
    pending = await db.get_pending_withdrawals()

    if not pending:
        await callback.message.edit_text(
            "💸 Заявок на вывод нет.",
            reply_markup=admin_keyboard()
        )
        return

    rows = []
    buttons = []
    for w in pending:
        name = f"@{w['username']}" if w.get("username") else w.get("full_name", f"id{w['user_id']}")
        rows.append(
            f"• #{w['id']} {name} — <b>{w['amount_rub']} ₽</b>\n"
            f"  <code>{w['details']}</code>"
        )
        buttons.append([InlineKeyboardButton(
            text=f"✅ Выплатил #{w['id']} ({w['amount_rub']} ₽)",
            callback_data=f"approve_withdraw_{w['id']}"
        )])
    buttons.append([InlineKeyboardButton(text="◀️ Назад", callback_data="admin_panel")])

    await callback.message.edit_text(
        "💸 <b>Заявки на вывод</b>\n\n" + "\n\n".join(rows),
        reply_markup=InlineKeyboardMarkup(inline_keyboard=buttons),
        parse_mode="HTML"
    )


@router.callback_query(F.data.startswith("approve_withdraw_"))
async def approve_withdrawal(callback: CallbackQuery, bot: Bot):
    if not is_admin(callback.from_user.id):
        return
    wid = int(callback.data.replace("approve_withdraw_", ""))
    pending = await db.get_pending_withdrawals()
    w = next((x for x in pending if x["id"] == wid), None)
    if not w:
        await callback.answer("Заявка не найдена или уже обработана", show_alert=True)
        return

    await db.approve_withdrawal(wid)
    await callback.answer(f"✅ Выплата #{wid} подтверждена")

    # Уведомить пользователя
    try:
        await bot.send_message(
            w["user_id"],
            f"✅ <b>Ваш вывод одобрен!</b>\n\n"
            f"Сумма: <b>{w['amount_rub']} ₽</b>\n"
            f"Деньги переведены на указанные реквизиты.",
            parse_mode="HTML"
        )
    except Exception:
        pass

    # Обновить список
    await show_withdrawals(callback)


# ── Вспомогательные функции ────────────────────────────────────────────────────

def _parse_button(text: str) -> tuple[str, InlineKeyboardMarkup | None]:
    """Парсит кнопку из текста формата [Текст|https://url] в конце."""
    import re
    pattern = r'\[([^\]]+)\|((https?://)[^\]]+)\]\s*$'
    match = re.search(pattern, text)
    if match:
        btn_text = match.group(1)
        btn_url = match.group(2)
        clean = text[:match.start()].strip()
        kb = InlineKeyboardMarkup(inline_keyboard=[
            [InlineKeyboardButton(text=btn_text, url=btn_url)]
        ])
        return clean, kb
    return text, None
