from aiogram.types import InlineKeyboardMarkup, InlineKeyboardButton


def main_menu(is_premium: bool = False, is_pro: bool = False) -> InlineKeyboardMarkup:
    plan_label = "⭐️ PRO активен" if is_pro else ("✅ Подписка активна" if is_premium else "🔓 Получить доступ")
    rows = [
        [InlineKeyboardButton(text="✨ Создать контент-план", callback_data="create_plan")],
        [InlineKeyboardButton(text="📁 Мои планы", callback_data="my_plans"),
         InlineKeyboardButton(text="👤 Профиль", callback_data="profile")],
        [InlineKeyboardButton(text="👥 Реферальная программа", callback_data="referral")],
        [InlineKeyboardButton(text=plan_label, callback_data="pricing")],
    ]
    if is_premium:
        rows.insert(1, [InlineKeyboardButton(text="✍️ Написать пост по теме", callback_data="write_post")])
    return InlineKeyboardMarkup(inline_keyboard=rows)


def platform_keyboard() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="📸 Instagram", callback_data="platform_instagram"),
         InlineKeyboardButton(text="✈️ Telegram", callback_data="platform_telegram")],
        [InlineKeyboardButton(text="🔵 ВКонтакте", callback_data="platform_vk"),
         InlineKeyboardButton(text="🎵 TikTok", callback_data="platform_tiktok")],
        [InlineKeyboardButton(text="▶️ YouTube", callback_data="platform_youtube")],
        [InlineKeyboardButton(text="◀️ Назад", callback_data="back_main")],
    ])


def tone_keyboard() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="🎓 Эксперт", callback_data="tone_expert"),
         InlineKeyboardButton(text="🤝 Дружелюбный", callback_data="tone_friendly")],
        [InlineKeyboardButton(text="🔥 Дерзкий", callback_data="tone_bold"),
         InlineKeyboardButton(text="😄 Юморной", callback_data="tone_funny")],
        [InlineKeyboardButton(text="📖 Истории", callback_data="tone_story")],
        [InlineKeyboardButton(text="◀️ Назад", callback_data="back_platform")],
    ])


def confirm_keyboard(is_free: bool = False) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(
            text="🚀 Генерировать!" if not is_free else "🚀 Получить демо (3 идеи)",
            callback_data="confirm_generate"
        )],
        [InlineKeyboardButton(text="✏️ Изменить параметры", callback_data="back_tone")],
        [InlineKeyboardButton(text="🏠 Главная", callback_data="back_main")],
    ])


def after_plan_keyboard(is_premium: bool = False) -> InlineKeyboardMarkup:
    rows = []
    if is_premium:
        rows.append([InlineKeyboardButton(text="✍️ Написать пост по теме", callback_data="write_post")])
    rows.append([InlineKeyboardButton(text="🔄 Создать новый план", callback_data="create_plan")])
    rows.append([InlineKeyboardButton(text="🏠 Главное меню", callback_data="back_main")])
    if not is_premium:
        rows.append([InlineKeyboardButton(text="⚡️ Получить полный план на 30 дней", callback_data="pricing")])
    return InlineKeyboardMarkup(inline_keyboard=rows)


def pricing_keyboard() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="━━━ ⭐ Telegram Stars ━━━", callback_data="noop")],
        [InlineKeyboardButton(text="✅ Basic — 150 Stars / мес", callback_data="buy_basic_stars")],
        [InlineKeyboardButton(text="⭐️ Pro — 300 Stars / мес", callback_data="buy_pro_stars")],
        [InlineKeyboardButton(text="━━━ 💎 Крипто (USDT) ━━━", callback_data="noop")],
        [InlineKeyboardButton(text="✅ Basic — $1.99 USDT", callback_data="buy_basic_crypto")],
        [InlineKeyboardButton(text="⭐️ Pro — $3.99 USDT", callback_data="buy_pro_crypto")],
        [InlineKeyboardButton(text="━━━ 🇷🇺 Рубли (ЮKassa) ━━━", callback_data="noop")],
        [InlineKeyboardButton(text="✅ Basic — 199 ₽ / мес", callback_data="buy_basic_rub")],
        [InlineKeyboardButton(text="⭐️ Pro — 399 ₽ / мес", callback_data="buy_pro_rub")],
        [InlineKeyboardButton(text="◀️ Назад", callback_data="back_main")],
    ])


def payment_check_keyboard(invoice_url: str, invoice_id: str) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="💳 Оплатить", url=invoice_url)],
        [InlineKeyboardButton(text="✅ Я оплатил — проверить", callback_data=f"check_payment_{invoice_id}")],
        [InlineKeyboardButton(text="❌ Отменить", callback_data="back_main")],
    ])


def profile_keyboard(is_premium: bool) -> InlineKeyboardMarkup:
    rows = [
        [InlineKeyboardButton(text="📁 Мои планы", callback_data="my_plans")],
        [InlineKeyboardButton(text="👥 Реферальная программа", callback_data="referral")],
    ]
    if not is_premium:
        rows.append([InlineKeyboardButton(text="⚡️ Улучшить план", callback_data="pricing")])
    rows.append([InlineKeyboardButton(text="🏠 Главная", callback_data="back_main")])
    return InlineKeyboardMarkup(inline_keyboard=rows)


def referral_keyboard(ref_link: str) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="📤 Поделиться ссылкой", switch_inline_query=ref_link)],
        [InlineKeyboardButton(text="🏆 Топ рефереров", callback_data="ref_leaderboard")],
        [InlineKeyboardButton(text="💸 Вывести средства", callback_data="ref_withdraw")],
        [InlineKeyboardButton(text="🏠 Главная", callback_data="back_main")],
    ])


def back_to_plans_keyboard() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="◀️ К списку планов", callback_data="my_plans")],
        [InlineKeyboardButton(text="🏠 Главная", callback_data="back_main")],
    ])


def admin_keyboard() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="📢 Рассылка всем", callback_data="broadcast_all")],
        [InlineKeyboardButton(text="💎 Рассылка платным", callback_data="broadcast_premium")],
        [InlineKeyboardButton(text="🆓 Рассылка free-юзерам", callback_data="broadcast_free")],
        [InlineKeyboardButton(text="💸 Заявки на вывод", callback_data="admin_withdrawals")],
        [InlineKeyboardButton(text="🏆 Топ рефереров", callback_data="ref_leaderboard")],
    ])


def broadcast_confirm_keyboard(target: str) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="✅ Отправить", callback_data=f"broadcast_send_{target}")],
        [InlineKeyboardButton(text="❌ Отменить", callback_data="admin_cancel_broadcast")],
    ])
