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
) -> int | None:
    """Xabar yuborish. Muvaffaqiyatli bo'lsa yuborilgan xabar ID'sini qaytaradi
    (keyinchalik o'chirish/eslatmani yangilash uchun), aks holda None."""
    if not settings.telegram_bot_token:
        logger.info("TELEGRAM_BOT_TOKEN sozlanmagan, xabar yuborilmadi (chat_id=%s)", chat_id)
        return None

    from aiogram import Bot
    from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup

    reply_markup = None
    if button_text and button_url:
        reply_markup = InlineKeyboardMarkup(
            inline_keyboard=[[InlineKeyboardButton(text=button_text, url=button_url)]]
        )

    bot = Bot(token=settings.telegram_bot_token)
    try:
        sent = await bot.send_message(chat_id=chat_id, text=text, parse_mode=parse_mode, reply_markup=reply_markup)
        return sent.message_id
    except Exception:
        logger.exception("Telegram xabarini yuborishda xatolik (chat_id=%s)", chat_id)
        return None
    finally:
        await bot.session.close()


async def delete_telegram_message(chat_id: str, message_id: int) -> bool:
    if not settings.telegram_bot_token:
        return False

    from aiogram import Bot

    bot = Bot(token=settings.telegram_bot_token)
    try:
        await bot.delete_message(chat_id=chat_id, message_id=message_id)
        return True
    except Exception:
        # Xabar allaqachon o'chirilgan yoki foydalanuvchi botni bloklagan bo'lishi mumkin —
        # bu kutilgan holat, eslatmani yangilashni to'xtatib qo'ymasligi kerak.
        logger.info("Telegram xabarini o'chirib bo'lmadi (chat_id=%s, message_id=%s)", chat_id, message_id)
        return False
    finally:
        await bot.session.close()


async def broadcast_telegram_message(chat_ids: list[str], text: str) -> None:
    for chat_id in chat_ids:
        await send_telegram_message(chat_id, text)
