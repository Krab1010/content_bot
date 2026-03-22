import asyncio
import logging
import os
from aiogram import Bot, Dispatcher
from dotenv import load_dotenv
load_dotenv()
print("TOKEN:", os.getenv("BOT_TOKEN"))
from aiogram.fsm.storage.memory import MemoryStorage

from config import config
from database import db
from handlers import start, plan, payment, admin, referral, broadcast
from middlewares import ThrottlingMiddleware

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s"
)
logger = logging.getLogger(__name__)


async def main():
    await db.init()

    bot = Bot(token=config.BOT_TOKEN)
    dp = Dispatcher(storage=MemoryStorage())

    dp.message.middleware(ThrottlingMiddleware())

    dp.include_router(start.router)
    dp.include_router(plan.router)
    dp.include_router(payment.router)
    dp.include_router(referral.router)
    dp.include_router(broadcast.router)
    dp.include_router(admin.router)

    logger.info("🚀 ContentPlan AI Bot запущен")
    await dp.start_polling(bot, allowed_updates=dp.resolve_used_update_types())


if __name__ == "__main__":
    asyncio.run(main())
