from aiogram import Router, F
from aiogram.filters import Command
from aiogram.types import Message, CallbackQuery

from config import config
from database import db
from keyboards import admin_keyboard

router = Router()


def is_admin(user_id: int) -> bool:
    return user_id in config.ADMIN_IDS


@router.message(Command("admin"))
async def admin_panel(message: Message):
    if not is_admin(message.from_user.id):
        return
    stats = await db.get_stats()
    await message.answer(
        _stats_text(stats),
        reply_markup=admin_keyboard(),
        parse_mode="HTML"
    )


@router.callback_query(F.data == "admin_panel")
async def admin_panel_cb(callback: CallbackQuery):
    if not is_admin(callback.from_user.id):
        return
    stats = await db.get_stats()
    await callback.message.edit_text(
        _stats_text(stats),
        reply_markup=admin_keyboard(),
        parse_mode="HTML"
    )


def _stats_text(stats: dict) -> str:
    conv = 0
    if stats["total_users"] > 0:
        conv = round(stats["premium_users"] / stats["total_users"] * 100, 1)
    return (
        "🛠 <b>Панель администратора</b>\n\n"
        "👥 <b>Пользователи</b>\n"
        f"  Всего: <b>{stats['total_users']}</b>\n"
        f"  Новых сегодня: <b>{stats['today_users']}</b>\n"
        f"  Платных: <b>{stats['premium_users']}</b>\n"
        f"  Конверсия: <b>{conv}%</b>\n\n"
        "📋 <b>Контент</b>\n"
        f"  Создано планов: <b>{stats['total_plans']}</b>\n\n"
        "💰 <b>Финансы</b>\n"
        f"  Оплаченных заказов: <b>{stats['paid_orders']}</b>\n"
        f"  Выручка (рубли): <b>{stats['revenue_rub']} ₽</b>\n"
        f"  Выплачено рефералам: <b>{stats['referral_paid']} ₽</b>\n"
    )


@router.message(Command("stats"))
async def admin_stats(message: Message):
    if not is_admin(message.from_user.id):
        return
    stats = await db.get_stats()
    await message.answer(_stats_text(stats), parse_mode="HTML")


@router.message(Command("give_premium"))
async def give_premium(message: Message):
    if not is_admin(message.from_user.id):
        return
    parts = message.text.split()
    if len(parts) < 3:
        await message.answer(
            "Использование: <code>/give_premium &lt;user_id&gt; &lt;basic|pro&gt; [days]</code>",
            parse_mode="HTML"
        )
        return
    try:
        target_id = int(parts[1])
        plan_type = parts[2]
        days = int(parts[3]) if len(parts) > 3 else 30
        await db.activate_subscription(target_id, plan_type, days)
        await message.answer(f"✅ Пользователю <code>{target_id}</code> выдан <b>{plan_type}</b> на {days} дней",
                              parse_mode="HTML")
    except Exception as e:
        await message.answer(f"❌ Ошибка: {e}")


@router.message(Command("balance"))
async def check_balance(message: Message):
    """Проверить баланс любого пользователя: /balance <user_id>"""
    if not is_admin(message.from_user.id):
        return
    parts = message.text.split()
    if len(parts) < 2:
        await message.answer("Использование: /balance <user_id>")
        return
    try:
        uid = int(parts[1])
        user = await db.get_user(uid)
        if not user:
            await message.answer("❌ Пользователь не найден")
            return
        stats = await db.get_referral_stats(uid)
        name = f"@{user['username']}" if user.get("username") else user.get("full_name", f"id{uid}")
        await message.answer(
            f"👤 {name}\n"
            f"Баланс: <b>{user['balance_rub']} ₽</b>\n"
            f"Рефералов: <b>{stats['invited']}</b>\n"
            f"Заработано: <b>{stats['earned_total']} ₽</b>",
            parse_mode="HTML"
        )
    except Exception as e:
        await message.answer(f"❌ Ошибка: {e}")
