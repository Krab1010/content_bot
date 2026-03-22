import uuid
import aiohttp
import logging
from aiogram import Router, F, Bot
from aiogram.types import (
    CallbackQuery, Message, PreCheckoutQuery,
    LabeledPrice, InlineKeyboardMarkup, InlineKeyboardButton
)

from config import config
from database import db
from keyboards import pricing_keyboard, main_menu, payment_check_keyboard

router = Router()
logger = logging.getLogger(__name__)

PLAN_INFO = {
    "basic": {"name": "Basic", "days": 30, "emoji": "✅"},
    "pro":   {"name": "Pro",   "days": 30, "emoji": "⭐️"},
}

PRICING_TEXT = """
💳 <b>Тарифы ContentPlan AI</b>

┌──────────────────────────────┐
│  🆓 <b>Free</b>                    │
│  • 3 идеи (единоразово)      │
│  • Демо всех функций         │
└──────────────────────────────┘

┌──────────────────────────────┐
│  ✅ <b>Basic</b>                   │
│  • Полный план на 30 дней    │
│  • Все 5 платформ            │
│  • Безлимит планов           │
│  150 ⭐ · $1.99 · 199 ₽/мес │
└──────────────────────────────┘

┌──────────────────────────────┐
│  ⭐️ <b>Pro</b>                    │
│  • Всё из Basic              │
│  • Написание готовых постов  │
│  • 3 ниши одновременно       │
│  • История планов            │
│  300 ⭐ · $3.99 · 399 ₽/мес │
└──────────────────────────────┘

👥 Пригласи друга — получи <b>20%</b> с его оплаты!
"""


async def _notify_admins(bot: Bot, user_id: int, plan_type: str, method: str, amount: str):
    user = await db.get_user(user_id)
    name = f"@{user['username']}" if user and user.get("username") else f"id{user_id}"
    plan = PLAN_INFO.get(plan_type, {})
    for admin_id in config.ADMIN_IDS:
        try:
            await bot.send_message(
                admin_id,
                f"💰 <b>Новая оплата!</b>\n\n"
                f"👤 {name} (<code>{user_id}</code>)\n"
                f"📦 Тариф: {plan.get('emoji','')} <b>{plan.get('name', plan_type)}</b>\n"
                f"💵 Сумма: <b>{amount}</b>\n"
                f"💳 Метод: {method}",
                parse_mode="HTML"
            )
        except Exception:
            pass


async def _finalize_payment(bot: Bot, user_id: int, plan_type: str,
                             method: str, amount_str: str,
                             amount_rub: int = 0, invoice_id: str = None):
    await db.activate_subscription(user_id, plan_type, days=30)

    if amount_rub > 0:
        pay_id = 0
        if invoice_id:
            payment = await db.confirm_payment(invoice_id)
            pay_id = payment["id"] if payment else 0
        reward = await db.process_referral_reward(user_id, amount_rub, pay_id)
        if reward:
            try:
                await bot.send_message(
                    reward["referrer_id"],
                    f"🎉 <b>Начислено реферальное вознаграждение!</b>\n\n"
                    f"Ваш реферал оплатил подписку.\n"
                    f"Вам начислено: <b>{reward['reward']} ₽</b>\n\n"
                    f"💼 Проверьте баланс: /start → Реферальная программа",
                    parse_mode="HTML"
                )
            except Exception:
                pass

    await _notify_admins(bot, user_id, plan_type, method, amount_str)


# ── PRICING ────────────────────────────────────────────────────────────────────

@router.callback_query(F.data == "pricing")
async def show_pricing(callback: CallbackQuery):
    await callback.message.edit_text(
        PRICING_TEXT, reply_markup=pricing_keyboard(), parse_mode="HTML"
    )


@router.callback_query(F.data == "noop")
async def noop(callback: CallbackQuery):
    await callback.answer()


# ── TELEGRAM STARS ─────────────────────────────────────────────────────────────

@router.callback_query(F.data.in_({"buy_basic_stars", "buy_pro_stars"}))
async def buy_stars(callback: CallbackQuery, bot: Bot):
    plan_type = "basic" if "basic" in callback.data else "pro"
    stars = config.PRICE_BASIC_STARS if plan_type == "basic" else config.PRICE_PRO_STARS
    plan = PLAN_INFO[plan_type]
    await bot.send_invoice(
        chat_id=callback.from_user.id,
        title=f"ContentPlan AI — {plan['name']}",
        description=f"Подписка {plan['name']} на 30 дней.",
        payload=f"stars_{plan_type}_{callback.from_user.id}",
        currency="XTR",
        prices=[LabeledPrice(label=f"Подписка {plan['name']}", amount=stars)],
    )
    await callback.answer()


@router.pre_checkout_query()
async def pre_checkout(query: PreCheckoutQuery):
    await query.answer(ok=True)


@router.message(F.successful_payment)
async def successful_stars_payment(message: Message, bot: Bot):
    payload = message.successful_payment.invoice_payload
    parts = payload.split("_")
    if parts[0] != "stars" or len(parts) < 2:
        return
    plan_type = parts[1]
    plan = PLAN_INFO.get(plan_type, {})
    stars = config.PRICE_BASIC_STARS if plan_type == "basic" else config.PRICE_PRO_STARS

    iid = f"stars_{message.from_user.id}_{uuid.uuid4().hex[:8]}"
    await db.save_payment(message.from_user.id, "stars", f"{stars} Stars", plan_type, iid, 0)
    await db.activate_subscription(message.from_user.id, plan_type, days=30)
    await _notify_admins(bot, message.from_user.id, plan_type, "Telegram Stars", f"{stars} ⭐")

    is_prem = await db.is_premium(message.from_user.id)
    is_pro = await db.is_pro(message.from_user.id)
    await message.answer(
        f"🎉 <b>Оплата прошла успешно!</b>\n\n"
        f"{plan.get('emoji','✅')} Подписка <b>{plan.get('name', plan_type)}</b> активирована на 30 дней.",
        reply_markup=main_menu(is_prem, is_pro),
        parse_mode="HTML"
    )


# ── CRYPTOBOT ──────────────────────────────────────────────────────────────────

async def _create_crypto_invoice(amount: float, asset: str, description: str, payload: str) -> dict | None:
    headers = {"Crypto-Pay-API-Token": config.CRYPTOBOT_TOKEN}
    try:
        async with aiohttp.ClientSession() as session:
            async with session.post(
                f"{config.CRYPTOBOT_API_URL}/createInvoice",
                headers=headers,
                json={"asset": asset, "amount": str(amount),
                      "description": description, "payload": payload, "expires_in": 3600},
                timeout=aiohttp.ClientTimeout(total=10)
            ) as resp:
                data = await resp.json()
                return data["result"] if data.get("ok") else None
    except Exception as e:
        logger.error(f"CryptoBot create: {e}")
        return None


async def _check_crypto_invoice(invoice_id: str) -> dict | None:
    headers = {"Crypto-Pay-API-Token": config.CRYPTOBOT_TOKEN}
    try:
        async with aiohttp.ClientSession() as session:
            async with session.get(
                f"{config.CRYPTOBOT_API_URL}/getInvoices",
                headers=headers, params={"invoice_ids": invoice_id},
                timeout=aiohttp.ClientTimeout(total=10)
            ) as resp:
                data = await resp.json()
                if data.get("ok") and data["result"]["items"]:
                    return data["result"]["items"][0]
                return None
    except Exception as e:
        logger.error(f"CryptoBot check: {e}")
        return None


@router.callback_query(F.data.in_({"buy_basic_crypto", "buy_pro_crypto"}))
async def buy_crypto(callback: CallbackQuery):
    plan_type = "basic" if "basic" in callback.data else "pro"
    amount = config.PRICE_BASIC_USDT if plan_type == "basic" else config.PRICE_PRO_USDT
    amount_rub = config.PRICE_BASIC_RUB if plan_type == "basic" else config.PRICE_PRO_RUB
    plan = PLAN_INFO[plan_type]

    await callback.message.edit_text("⏳ Создаю счёт...", parse_mode=None)
    invoice = await _create_crypto_invoice(
        amount=amount, asset="USDT",
        description=f"ContentPlan AI {plan['name']} 30d",
        payload=f"crypto_{plan_type}_{callback.from_user.id}"
    )
    if not invoice:
        await callback.message.edit_text(
            "❌ Ошибка. Попробуйте Stars или рубли.",
            reply_markup=pricing_keyboard(), parse_mode=None
        )
        return

    invoice_id = str(invoice["invoice_id"])
    await db.save_payment(callback.from_user.id, "crypto", f"{amount} USDT",
                           plan_type, invoice_id, amount_rub)

    await callback.message.edit_text(
        f"💎 <b>Счёт создан</b>\n\n"
        f"📦 <b>{plan['name']}</b> · ${amount} USDT\n"
        f"🔢 № <code>{invoice_id}</code>\n\n"
        f"1. Нажмите «Оплатить» → @CryptoBot\n"
        f"2. Вернитесь и нажмите «Я оплатил»",
        reply_markup=payment_check_keyboard(invoice["bot_invoice_url"], invoice_id),
        parse_mode="HTML"
    )


# ── ЮKASSA (РУБЛИ) ────────────────────────────────────────────────────────────

async def _create_yookassa_payment(amount_rub: int, description: str,
                                    return_url: str, metadata: dict) -> dict | None:
    if not config.YOOKASSA_SHOP_ID or not config.YOOKASSA_SECRET_KEY:
        return None
    idempotence_key = str(uuid.uuid4())
    payload = {
        "amount": {"value": f"{amount_rub}.00", "currency": "RUB"},
        "confirmation": {"type": "redirect", "return_url": return_url},
        "description": description,
        "metadata": metadata,
        "capture": True,
    }
    try:
        async with aiohttp.ClientSession() as session:
            async with session.post(
                "https://api.yookassa.ru/v3/payments",
                json=payload,
                auth=aiohttp.BasicAuth(config.YOOKASSA_SHOP_ID, config.YOOKASSA_SECRET_KEY),
                headers={"Idempotence-Key": idempotence_key, "Content-Type": "application/json"},
                timeout=aiohttp.ClientTimeout(total=10)
            ) as resp:
                return await resp.json() if resp.status in (200, 201) else None
    except Exception as e:
        logger.error(f"YooKassa create: {e}")
        return None


async def _check_yookassa_payment(payment_id: str) -> dict | None:
    if not config.YOOKASSA_SHOP_ID or not config.YOOKASSA_SECRET_KEY:
        return None
    try:
        async with aiohttp.ClientSession() as session:
            async with session.get(
                f"https://api.yookassa.ru/v3/payments/{payment_id}",
                auth=aiohttp.BasicAuth(config.YOOKASSA_SHOP_ID, config.YOOKASSA_SECRET_KEY),
                timeout=aiohttp.ClientTimeout(total=10)
            ) as resp:
                return await resp.json() if resp.status == 200 else None
    except Exception as e:
        logger.error(f"YooKassa check: {e}")
        return None


@router.callback_query(F.data.in_({"buy_basic_rub", "buy_pro_rub"}))
async def buy_rub(callback: CallbackQuery, bot: Bot):
    if not config.YOOKASSA_SHOP_ID:
        await callback.answer(
            "Рублёвая оплата настраивается. Пока используйте Stars или крипто.",
            show_alert=True
        )
        return

    plan_type = "basic" if "basic" in callback.data else "pro"
    amount_rub = config.PRICE_BASIC_RUB if plan_type == "basic" else config.PRICE_PRO_RUB
    plan = PLAN_INFO[plan_type]

    await callback.message.edit_text("⏳ Создаю счёт...", parse_mode=None)
    me = await bot.get_me()
    payment = await _create_yookassa_payment(
        amount_rub=amount_rub,
        description=f"ContentPlan AI {plan['name']} — 30 дней",
        return_url=f"https://t.me/{me.username}",
        metadata={"user_id": callback.from_user.id, "plan_type": plan_type}
    )
    if not payment:
        await callback.message.edit_text(
            "❌ Ошибка. Попробуйте Stars или крипто.",
            reply_markup=pricing_keyboard(), parse_mode=None
        )
        return

    payment_id = payment["id"]
    confirm_url = payment["confirmation"]["confirmation_url"]
    await db.save_payment(callback.from_user.id, "yookassa", f"{amount_rub} ₽",
                           plan_type, payment_id, amount_rub)

    await callback.message.edit_text(
        f"🇷🇺 <b>Счёт создан</b>\n\n"
        f"📦 <b>{plan['name']}</b> · {amount_rub} ₽\n\n"
        f"1. Нажмите «Оплатить» — откроется ЮKassa\n"
        f"2. Оплатите картой любого банка РФ\n"
        f"3. Вернитесь и нажмите «Я оплатил»",
        reply_markup=payment_check_keyboard(confirm_url, payment_id),
        parse_mode="HTML"
    )


# ── UNIFIED CHECK ──────────────────────────────────────────────────────────────

@router.callback_query(F.data.startswith("check_payment_"))
async def check_any_payment(callback: CallbackQuery, bot: Bot):
    invoice_id = callback.data.replace("check_payment_", "")

    # Определяем тип по формату ID
    is_yookassa = (len(invoice_id) > 20 and "-" in invoice_id)

    if is_yookassa:
        payment_data = await _check_yookassa_payment(invoice_id)
        if not payment_data:
            await callback.answer("❌ Счёт не найден", show_alert=True)
            return
        status = payment_data.get("status")
        if status == "succeeded":
            payment = await db.confirm_payment(invoice_id)
            if not payment:
                await callback.answer("✅ Уже активировано", show_alert=True)
                return
            plan_type = payment["plan_type"]
            amount_rub = payment.get("amount_rub", 0)
            await _finalize_payment(bot, callback.from_user.id, plan_type,
                                     "ЮKassa", f"{amount_rub} ₽", amount_rub, invoice_id)
            plan = PLAN_INFO.get(plan_type, {})
            is_prem = await db.is_premium(callback.from_user.id)
            is_pro = await db.is_pro(callback.from_user.id)
            await callback.message.edit_text(
                f"🎉 <b>Оплата подтверждена!</b>\n\n"
                f"{plan.get('emoji','✅')} Подписка <b>{plan.get('name', plan_type)}</b> активирована!",
                reply_markup=main_menu(is_prem, is_pro), parse_mode="HTML"
            )
        elif status in ("pending", "waiting_for_capture"):
            await callback.answer("⏳ Платёж ещё обрабатывается. Подождите и проверьте снова.", show_alert=True)
        elif status == "canceled":
            await callback.message.edit_text(
                "❌ Платёж отменён. Создайте новый счёт.",
                reply_markup=pricing_keyboard(), parse_mode=None
            )
        else:
            await callback.answer(f"Статус: {status}", show_alert=True)
    else:
        # CryptoBot
        invoice = await _check_crypto_invoice(invoice_id)
        if not invoice:
            await callback.answer("❌ Счёт не найден", show_alert=True)
            return
        status = invoice.get("status")
        if status == "paid":
            payment = await db.confirm_payment(invoice_id)
            if not payment:
                await callback.answer("✅ Уже активировано", show_alert=True)
                return
            plan_type = payment["plan_type"]
            amount_rub = payment.get("amount_rub", 0)
            await _finalize_payment(bot, callback.from_user.id, plan_type,
                                     "CryptoBot", payment["amount"], amount_rub, invoice_id)
            plan = PLAN_INFO.get(plan_type, {})
            is_prem = await db.is_premium(callback.from_user.id)
            is_pro = await db.is_pro(callback.from_user.id)
            await callback.message.edit_text(
                f"🎉 <b>Оплата подтверждена!</b>\n\n"
                f"{plan.get('emoji','✅')} Подписка <b>{plan.get('name', plan_type)}</b> активирована!",
                reply_markup=main_menu(is_prem, is_pro), parse_mode="HTML"
            )
        elif status == "active":
            await callback.answer("⏳ Ожидаем оплату. Проверьте @CryptoBot.", show_alert=True)
        elif status == "expired":
            await callback.message.edit_text(
                "❌ Счёт истёк. Создайте новый.", reply_markup=pricing_keyboard(), parse_mode=None
            )
        else:
            await callback.answer(f"Статус: {status}", show_alert=True)
