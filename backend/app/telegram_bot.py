import asyncio
import logging

from aiogram import Bot, Dispatcher
from aiogram.filters import CommandStart
from aiogram.filters.command import CommandObject
from aiogram.types import Message

from app.core.config import settings
from app.core.database import async_session_maker
from app.modules.messages.repository import upsert_telegram_link
from app.modules.messages.service import resolve_telegram_link_code

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("pipookids.telegram_bot")


async def handle_start(message: Message, command: CommandObject) -> None:
    code = command.args
    if not code:
        await message.answer(
            "Salom! PipooKids hisobingizni bog'lash uchun ilovadagi \"Telegram bog'lash\" havolasidan foydalaning."
        )
        return

    user_id = await resolve_telegram_link_code(code=code)
    if user_id is None:
        await message.answer("Havola muddati o'tgan yoki allaqachon ishlatilgan. Ilovadan qaytadan urinib ko'ring.")
        return

    async with async_session_maker() as db:
        await upsert_telegram_link(db, user_id=user_id, chat_id=str(message.chat.id))
        await db.commit()

    await message.answer("Hisobingiz muvaffaqiyatli bog'landi! Endi bildirishnomalarni shu yerda olasiz.")


async def main() -> None:
    if not settings.telegram_bot_token:
        raise RuntimeError("TELEGRAM_BOT_TOKEN sozlanmagan")

    bot = Bot(token=settings.telegram_bot_token)
    dp = Dispatcher()
    dp.message.register(handle_start, CommandStart())

    logger.info("PipooKids Telegram bot ishga tushdi (polling)")
    await dp.start_polling(bot)


if __name__ == "__main__":
    asyncio.run(main())
