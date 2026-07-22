import asyncio
import logging

from aiogram import Bot, Dispatcher, F
from aiogram.filters import CommandStart
from aiogram.types import (
    KeyboardButton,
    MenuButtonWebApp,
    Message,
    ReplyKeyboardMarkup,
    ReplyKeyboardRemove,
    WebAppInfo,
)

from app import models_registry  # noqa: F401  (barcha modellarni ro'yxatga oladi)
from app.core.config import settings
from app.core.database import async_session_maker
from app.core.phone import normalize_phone
from app.modules.users.repository import set_telegram_chat_id

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("pipookids.telegram_bot")

CONTACT_KEYBOARD = ReplyKeyboardMarkup(
    keyboard=[[KeyboardButton(text="📱 Telefon raqamni yuborish", request_contact=True)]],
    resize_keyboard=True,
    one_time_keyboard=True,
)


async def handle_start(message: Message) -> None:
    await message.answer(
        "Salom! PipooKids hisobingizni ushbu Telegram bilan bog'lash uchun "
        "telefon raqamingizni yuboring. Kirish kodlari shu yerga keladi.",
        reply_markup=CONTACT_KEYBOARD,
    )


async def handle_contact(message: Message, bot: Bot) -> None:
    if message.contact is None or message.contact.user_id != message.from_user.id:
        await message.answer("Iltimos, o'zingizning kontaktingizni yuboring.")
        return

    phone = normalize_phone(message.contact.phone_number)

    async with async_session_maker() as db:
        user = await set_telegram_chat_id(db, phone=phone, chat_id=str(message.chat.id))

    if user is None:
        await message.answer(
            "Bu raqam bog'cha tizimida topilmadi. Avval bog'cha admini sizni tizimga qo'shishi kerak.",
            reply_markup=ReplyKeyboardRemove(),
        )
        return

    await bot.set_chat_menu_button(
        chat_id=message.chat.id,
        menu_button=MenuButtonWebApp(
            text="Ochish",
            web_app=WebAppInfo(url=f"{settings.frontend_base_url}/telegram-app"),
        ),
    )

    await message.answer(
        "Hisobingiz muvaffaqiyatli bog'landi! Endi pastdagi \"Ochish\" tugmasi orqali "
        "ilovaga to'g'ridan-to'g'ri kirishingiz mumkin.",
        reply_markup=ReplyKeyboardRemove(),
    )


async def main() -> None:
    if not settings.telegram_bot_token:
        raise RuntimeError("TELEGRAM_BOT_TOKEN sozlanmagan")

    bot = Bot(token=settings.telegram_bot_token)
    dp = Dispatcher()
    dp.message.register(handle_start, CommandStart())
    dp.message.register(handle_contact, F.contact)

    await bot.set_chat_menu_button(
        menu_button=MenuButtonWebApp(
            text="Ochish",
            web_app=WebAppInfo(url=f"{settings.frontend_base_url}/telegram-app"),
        )
    )

    logger.info("PipooKids Telegram bot ishga tushdi (polling)")
    await dp.start_polling(bot)


if __name__ == "__main__":
    asyncio.run(main())
