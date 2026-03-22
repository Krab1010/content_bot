from aiogram import Router, F
from aiogram.filters import CommandStart
from aiogram.types import Message, CallbackQuery
from aiogram.fsm.context import FSMContext
from datetime import datetime

from database import db
from keyboards import main_menu, profile_keyboard, back_to_plans_keyboard

router = Router()

WELCOME_TEXT = """
╔═══════════════════════════╗
║  ✨ ContentPlan AI Bot    ║
╚═══════════════════════════╝

Привет, <b>{name}</b>! 👋

Я создаю готовые контент-планы на <b>30 дней</b> за секунды — с темами, форматами, хуками и хэштегами.

<b>Платформы:</b> 📸 Instagram · ✈️ Telegram · 🔵 ВК · 🎵 TikTok · ▶️ YouTube

<b>Тарифы:</b>
🆓 <b>Free</b> — 3 идеи (1 раз)
✅ <b>Basic</b> — полный план, безлимит · 150⭐/199₽/мес
⭐️ <b>Pro</b> — план + посты · 300⭐/399₽/мес

👥 Реферальная программа — <b>20% с каждой оплаты</b> друга

Нажми кнопку ниже, чтобы начать 👇
"""

PROFILE_TEXT = """
👤 <b>Ваш профиль</b>

🆔 ID: <code>{user_id}</code>
📅 С нами с: <b>{joined}</b>

<b>Подписка:</b> {plan_badge}
{plan_until}

<b>Статистика:</b>
📋 Создано планов: <b>{total_plans}</b>
💼 Реферальный баланс: <b>{balance} ₽</b>
"""


@router.message(CommandStart())
async def cmd_start(message: Message, state: FSMContext):
    await state.clear()

    # Парсим реферальный код из /start ref_XXXX
    ref_code = None
    args = message.text.split()
    if len(args) > 1 and args[1].startswith("ref_"):
        ref_code = args[1][4:]

    user = await db.get_or_create_user(
        message.from_user.id,
        message.from_user.username,
        message.from_user.full_name,
        ref_code=ref_code
    )

    # Если пришёл по реф-ссылке — сообщить тому, кто пригласил
    if ref_code and user.get("referred_by"):
        from aiogram import Bot
        # Уведомление отправим через bot из контекста
        pass

    is_prem = await db.is_premium(message.from_user.id)
    is_pro = await db.is_pro(message.from_user.id)
    text = WELCOME_TEXT.format(name=message.from_user.first_name)
    await message.answer(text, reply_markup=main_menu(is_prem, is_pro), parse_mode="HTML")


@router.callback_query(F.data == "back_main")
async def back_to_main(callback: CallbackQuery, state: FSMContext):
    await state.clear()
    is_prem = await db.is_premium(callback.from_user.id)
    is_pro = await db.is_pro(callback.from_user.id)
    text = WELCOME_TEXT.format(name=callback.from_user.first_name)
    await callback.message.edit_text(text, reply_markup=main_menu(is_prem, is_pro), parse_mode="HTML")


@router.callback_query(F.data == "profile")
async def show_profile(callback: CallbackQuery):
    user = await db.get_user(callback.from_user.id)
    is_prem = await db.is_premium(callback.from_user.id)
    is_pro = await db.is_pro(callback.from_user.id)

    plan_badge = "⭐️ Pro" if is_pro else ("✅ Basic" if is_prem else "🆓 Free")
    plan_until = ""
    if user.get("plan_until"):
        until = datetime.fromisoformat(user["plan_until"])
        plan_until = f"⏳ Действует до: <b>{until.strftime('%d.%m.%Y')}</b>"

    joined = datetime.fromisoformat(user["joined_at"]).strftime("%d.%m.%Y")

    text = PROFILE_TEXT.format(
        user_id=callback.from_user.id,
        joined=joined,
        plan_badge=plan_badge,
        plan_until=plan_until,
        total_plans=user.get("total_plans", 0),
        balance=user.get("balance_rub", 0),
    )
    await callback.message.edit_text(text, reply_markup=profile_keyboard(is_prem), parse_mode="HTML")


@router.callback_query(F.data == "my_plans")
async def show_my_plans(callback: CallbackQuery):
    plans = await db.get_user_plans(callback.from_user.id, limit=5)

    if not plans:
        from aiogram.types import InlineKeyboardMarkup, InlineKeyboardButton
        kb = InlineKeyboardMarkup(inline_keyboard=[
            [InlineKeyboardButton(text="✨ Создать первый план", callback_data="create_plan")],
            [InlineKeyboardButton(text="🏠 Главная", callback_data="back_main")],
        ])
        await callback.message.edit_text(
            "📁 <b>Ваши планы</b>\n\nУ вас пока нет сохранённых планов.\nСоздайте первый прямо сейчас!",
            reply_markup=kb, parse_mode="HTML"
        )
        return

    text = "📁 <b>Ваши последние планы</b>\n\n"
    icons = {"instagram": "📸", "telegram": "✈️", "vk": "🔵", "tiktok": "🎵", "youtube": "▶️"}
    for i, p in enumerate(plans, 1):
        created = datetime.fromisoformat(p["created_at"]).strftime("%d.%m.%Y")
        icon = icons.get(p["platform"], "📋")
        text += f"{i}. {icon} <b>{p['niche']}</b> · {p['platform'].upper()} · {created}\n"

    from aiogram.types import InlineKeyboardMarkup, InlineKeyboardButton
    kb = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="🔄 Создать новый план", callback_data="create_plan")],
        [InlineKeyboardButton(text="🏠 Главная", callback_data="back_main")],
    ])
    await callback.message.edit_text(text, reply_markup=kb, parse_mode="HTML")
