import logging

from app.core.config import settings

logger = logging.getLogger("pipookids.telegram")


async def send_telegram_message(
    chat_id: str,
    text: str,
    *,
    parse_mode: str | None = None,
    button_text: str | None = None,
    button_url: str | None = None,
) -> bool:
    if not settings.telegram_bot_token:
        logger.info("TELEGRAM_BOT_TOKEN sozlanmagan, xabar yuborilmadi (chat_id=%s)", chat_id)
        return False

    from aiogram import Bot
    from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup

    reply_markup = None
    if button_text and button_url:
        reply_markup = InlineKeyboardMarkup(
            inline_keyboard=[[InlineKeyboardButton(text=button_text, url=button_url)]]
        )

    bot = Bot(token=settings.telegram_bot_token)
    try:
        await bot.send_message(chat_id=chat_id, text=text, parse_mode=parse_mode, reply_markup=reply_markup)
        return True
    except Exception:
        logger.exception("Telegram xabarini yuborishda xatolik (chat_id=%s)", chat_id)
        return False
    finally:
        await bot.session.close()


async def broadcast_telegram_message(chat_ids: list[str], text: str) -> None:
    for chat_id in chat_ids:
        await send_telegram_message(chat_id, text)
