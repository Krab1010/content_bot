from dotenv import load_dotenv
load_dotenv()
import os
from dataclasses import dataclass, field


@dataclass
class Config:
    # Telegram
    BOT_TOKEN: str = os.getenv("BOT_TOKEN", "YOUR_BOT_TOKEN")
    ADMIN_IDS: list = None

    # DeepSeek API
    DEEPSEEK_API_KEY: str = os.getenv("DEEPSEEK_API_KEY", "YOUR_DEEPSEEK_KEY")
    DEEPSEEK_BASE_URL: str = "https://api.deepseek.com"
    DEEPSEEK_MODEL: str = "deepseek-chat"

    # CryptoBot
    CRYPTOBOT_TOKEN: str = os.getenv("CRYPTOBOT_TOKEN", "YOUR_CRYPTOBOT_TOKEN")
    CRYPTOBOT_API_URL: str = "https://pay.crypt.bot/api"
    # CRYPTOBOT_API_URL: str = "https://testnet-pay.crypt.bot/api"  # для теста

    # YooKassa (рублёвые платежи)
    YOOKASSA_SHOP_ID: str = os.getenv("YOOKASSA_SHOP_ID", "")
    YOOKASSA_SECRET_KEY: str = os.getenv("YOOKASSA_SECRET_KEY", "")
    YOOKASSA_RETURN_URL: str = os.getenv("YOOKASSA_RETURN_URL", "https://t.me/YourBotUsername")

    # Prices — Telegram Stars
    PRICE_BASIC_STARS: int = 150
    PRICE_PRO_STARS: int = 300

    # Prices — USDT (CryptoBot)
    PRICE_BASIC_USDT: float = 1.99
    PRICE_PRO_USDT: float = 3.99

    # Prices — RUB (YooKassa)
    PRICE_BASIC_RUB: int = 199
    PRICE_PRO_RUB: int = 399

    # Referral
    REFERRAL_PERCENT: int = 1         # % от оплаты рефералу (начисляется на баланс)
    REFERRAL_MIN_WITHDRAW: int = 100    # минимальный вывод в рублях

    # Limits
    FREE_PLANS_LIMIT: int = 1
    FREE_IDEAS_COUNT: int = 3

    def __post_init__(self):
        if self.ADMIN_IDS is None:
            admin_str = os.getenv("ADMIN_IDS", "")
            self.ADMIN_IDS = [int(x) for x in admin_str.split(",") if x.strip()]


config = Config()
