from aiogram import Router, F
from aiogram.types import Message, CallbackQuery
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
import logging

from database import db
from keyboards import (
    platform_keyboard, tone_keyboard, confirm_keyboard,
    after_plan_keyboard, main_menu, pricing_keyboard
)
from ai_service import generate_content_plan, expand_post

router = Router()
logger = logging.getLogger(__name__)

PLATFORM_NAMES = {
    "instagram": "📸 Instagram",
    "telegram": "✈️ Telegram",
    "vk": "🔵 ВКонтакте",
    "tiktok": "🎵 TikTok",
    "youtube": "▶️ YouTube",
}

TONE_NAMES = {
    "expert": "🎓 Эксперт",
    "friendly": "🤝 Дружелюбный",
    "bold": "🔥 Дерзкий",
    "funny": "😄 Юморной",
    "story": "📖 Истории",
}


class PlanFSM(StatesGroup):
    waiting_niche = State()
    waiting_platform = State()
    waiting_tone = State()
    waiting_confirm = State()
    waiting_post_topic = State()


class PostFSM(StatesGroup):
    waiting_topic = State()


@router.callback_query(F.data == "create_plan")
async def start_plan(callback: CallbackQuery, state: FSMContext):
    await state.clear()
    await state.set_state(PlanFSM.waiting_niche)
    await callback.message.edit_text(
        "✨ <b>Создание контент-плана</b>\n\n"
        "Шаг 1 из 3\n\n"
        "📝 Напишите вашу нишу:\n\n"
        "<i>Примеры: фитнес для женщин, юридические услуги, кулинария, криптовалюты, детская психология, ремонт квартир...</i>",
        parse_mode="HTML"
    )


@router.message(PlanFSM.waiting_niche)
async def got_niche(message: Message, state: FSMContext):
    niche = message.text.strip()
    if len(niche) < 2:
        await message.answer("❌ Слишком короткое название. Попробуйте ещё раз:")
        return
    if len(niche) > 100:
        await message.answer("❌ Слишком длинное. Опишите нишу в 2-5 словах:")
        return

    await state.update_data(niche=niche)
    await state.set_state(PlanFSM.waiting_platform)
    await message.answer(
        f"✅ Ниша: <b>{niche}</b>\n\n"
        "Шаг 2 из 3\n\n"
        "📱 Выберите платформу:",
        reply_markup=platform_keyboard(),
        parse_mode="HTML"
    )


@router.callback_query(F.data.startswith("platform_"))
async def got_platform(callback: CallbackQuery, state: FSMContext):
    platform = callback.data.replace("platform_", "")
    await state.update_data(platform=platform)
    await state.set_state(PlanFSM.waiting_tone)

    data = await state.get_data()
    await callback.message.edit_text(
        f"✅ Ниша: <b>{data['niche']}</b>\n"
        f"✅ Платформа: <b>{PLATFORM_NAMES.get(platform, platform)}</b>\n\n"
        "Шаг 3 из 3\n\n"
        "🎭 Выберите тон общения:",
        reply_markup=tone_keyboard(),
        parse_mode="HTML"
    )


@router.callback_query(F.data == "back_platform")
async def back_to_platform(callback: CallbackQuery, state: FSMContext):
    await state.set_state(PlanFSM.waiting_platform)
    await callback.message.edit_text(
        "📱 Выберите платформу:",
        reply_markup=platform_keyboard()
    )


@router.callback_query(F.data.startswith("tone_"))
async def got_tone(callback: CallbackQuery, state: FSMContext):
    tone = callback.data.replace("tone_", "")
    await state.update_data(tone=tone)
    await state.set_state(PlanFSM.waiting_confirm)

    data = await state.get_data()
    can_gen, reason = await db.can_generate(callback.from_user.id)
    is_free = (reason == "free")

    plan_info = (
        "⚠️ <b>Демо-режим</b> — вы получите 3 идеи из 30\n"
        "Для полного плана оформите подписку 👇"
        if is_free else
        "✅ <b>Полный план</b> — 30 дней контента"
    )

    await callback.message.edit_text(
        f"📋 <b>Параметры вашего плана:</b>\n\n"
        f"🏷 Ниша: <b>{data['niche']}</b>\n"
        f"📱 Платформа: <b>{PLATFORM_NAMES.get(data['platform'], data['platform'])}</b>\n"
        f"🎭 Тон: <b>{TONE_NAMES.get(tone, tone)}</b>\n\n"
        f"{plan_info}",
        reply_markup=confirm_keyboard(is_free=is_free),
        parse_mode="HTML"
    )


@router.callback_query(F.data == "back_tone")
async def back_to_tone(callback: CallbackQuery, state: FSMContext):
    await state.set_state(PlanFSM.waiting_tone)
    data = await state.get_data()
    await callback.message.edit_text(
        f"✅ Ниша: <b>{data.get('niche', '—')}</b>\n"
        f"✅ Платформа: <b>{PLATFORM_NAMES.get(data.get('platform', ''), '—')}</b>\n\n"
        "🎭 Выберите тон общения:",
        reply_markup=tone_keyboard(),
        parse_mode="HTML"
    )


@router.callback_query(F.data == "confirm_generate")
async def do_generate(callback: CallbackQuery, state: FSMContext):
    can_gen, reason = await db.can_generate(callback.from_user.id)

    if reason == "limit":
        await callback.message.edit_text(
            "⚡️ <b>Лимит исчерпан</b>\n\n"
            "Вы уже использовали бесплатный план.\n"
            "Оформите подписку, чтобы создавать неограниченное количество планов каждый месяц!",
            reply_markup=pricing_keyboard(),
            parse_mode="HTML"
        )
        return

    data = await state.get_data()
    niche = data.get("niche", "")
    platform = data.get("platform", "instagram")
    tone = data.get("tone", "friendly")
    is_free = (reason == "free")

    await callback.message.edit_text(
        "⏳ <b>Генерирую ваш контент-план...</b>\n\n"
        "🤖 ИИ анализирует нишу и составляет темы\n"
        "📋 Обычно занимает 10-20 секунд",
        parse_mode="HTML"
    )

    plan_text = await generate_content_plan(niche, platform, tone, is_free=is_free)

    if not plan_text:
        await callback.message.edit_text(
            "❌ <b>Ошибка генерации</b>\n\n"
            "Что-то пошло не так. Попробуйте снова через минуту.",
            reply_markup=main_menu(),
            parse_mode="HTML"
        )
        return

    await db.increment_plans_used(callback.from_user.id)
    await db.save_plan(callback.from_user.id, niche, platform, tone, plan_text)
    await state.clear()

    is_prem = await db.is_premium(callback.from_user.id)

    # Telegram message limit is 4096 chars — split if needed
    if len(plan_text) > 3800:
        chunks = [plan_text[i:i+3800] for i in range(0, len(plan_text), 3800)]
        await callback.message.edit_text(chunks[0], parse_mode=None)
        for chunk in chunks[1:]:
            await callback.message.answer(chunk, parse_mode=None)
        await callback.message.answer(
            "✅ <b>Готово!</b> Ваш контент-план создан.",
            reply_markup=after_plan_keyboard(is_premium=is_prem),
            parse_mode="HTML"
        )
    else:
        # Send as new message with menu below
        await callback.message.delete()
        await callback.message.answer(plan_text, parse_mode=None)
        await callback.message.answer(
            "✅ <b>Готово!</b> Ваш контент-план создан.\n\n"
            + ("⚡️ Хотите получить полный план на 30 дней? Оформите подписку!" if is_free else ""),
            reply_markup=after_plan_keyboard(is_premium=is_prem),
            parse_mode="HTML"
        )


@router.callback_query(F.data == "write_post")
async def ask_post_topic(callback: CallbackQuery, state: FSMContext):
    is_prem = await db.is_premium(callback.from_user.id)
    if not is_prem:
        await callback.message.edit_text(
            "⭐️ <b>Эта функция доступна в подписке</b>\n\n"
            "Подпишитесь, чтобы получать готовые тексты постов!",
            reply_markup=pricing_keyboard(),
            parse_mode="HTML"
        )
        return

    await state.set_state(PostFSM.waiting_topic)
    data = await state.get_data()
    hint = ""
    if data.get("niche"):
        hint = f"\n\n<i>Ваша последняя ниша: {data['niche']}</i>"

    await callback.message.edit_text(
        "✍️ <b>Написать пост</b>\n\n"
        "Укажите тему поста и для какой платформы:\n\n"
        "<i>Пример: «Почему кардио не сжигает жир, Instagram, фитнес»</i>"
        + hint,
        parse_mode="HTML"
    )


@router.message(PostFSM.waiting_topic)
async def generate_post(message: Message, state: FSMContext):
    topic = message.text.strip()
    data = await state.get_data()

    await message.answer("⏳ Пишу пост...")

    post = await expand_post(
        niche=data.get("niche", "общая тема"),
        platform=data.get("platform", "telegram"),
        tone=data.get("tone", "friendly"),
        post_topic=topic
    )

    if not post:
        await message.answer("❌ Ошибка. Попробуйте ещё раз.")
        return

    await state.clear()
    from aiogram.types import InlineKeyboardMarkup, InlineKeyboardButton
    kb = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="✍️ Написать ещё пост", callback_data="write_post")],
        [InlineKeyboardButton(text="🏠 Главная", callback_data="back_main")],
    ])
    await message.answer(post, parse_mode=None)
    await message.answer("✅ Готово!", reply_markup=kb)
