import asyncio
import logging
import weakref

from app.core.config import settings

logger = logging.getLogger("pipookids.telegram")

# Telegram botlarga turli foydalanuvchilarga sekundiga ~30 ta xabar yuborishga ruxsat
# beradi. Biroz pastroq chegara olamiz — chegaraga tegib 429 olishdan ko'ra, biroz
# sekinroq, lekin ishonchli yuborgan afzal.
MESSAGES_PER_SECOND = 25

# 429 (Too Many Requests) kelganda Telegram aytgan muddat kutilib, qayta urinamiz.
MAX_RETRY_AFTER_ATTEMPTS = 3
# Telegram juda uzoq kutishni so'rasa, kutib o'tirmaymiz — xabar yo'qoladi, lekin
# butun navbat soatlab osilib qolmaydi.
MAX_RETRY_AFTER_SECONDS = 60


class _RateLimiter:
    """Global "sekundiga N ta" cheklovi — parallel yuborilayotgan xabarlarni ham
    ketma-ket vaqt oralig'iga taqsimlaydi."""

    def __init__(self, rate_per_second: int) -> None:
        self._min_interval = 1.0 / rate_per_second
        self._lock = asyncio.Lock()
        self._next_slot = 0.0

    async def acquire(self) -> None:
        loop = asyncio.get_running_loop()
        async with self._lock:
            now = loop.time()
            slot = max(now, self._next_slot)
            self._next_slot = slot + self._min_interval
        delay = slot - now
        if delay > 0:
            await asyncio.sleep(delay)


class _LoopState:
    """Bot sessiyasi va cheklagich event loop'ga bog'langan bo'ladi, shuning uchun
    ular har bir loop uchun alohida saqlanadi (test muhitida har testda yangi loop)."""

    def __init__(self, bot) -> None:
        self.bot = bot
        self.limiter = _RateLimiter(MESSAGES_PER_SECOND)


_loop_states: "weakref.WeakKeyDictionary[asyncio.AbstractEventLoop, _LoopState]" = (
    weakref.WeakKeyDictionary()
)


def _get_state() -> _LoopState:
    """Joriy event loop uchun umumiy Bot obyektini qaytaradi.

    Har bir xabar uchun yangi Bot ochish — har safar yangi TLS ulanish degani; 250 ta
    ota-onaga xabar yuborilganda bu sezilarli sekinlik va ortiqcha yuk beradi. Shuning
    uchun bitta sessiya qayta ishlatiladi.
    """
    from aiogram import Bot

    loop = asyncio.get_running_loop()
    state = _loop_states.get(loop)
    if state is None:
        state = _LoopState(Bot(token=settings.telegram_bot_token))
        _loop_states[loop] = state
    return state


async def close_telegram_session() -> None:
    """Jarayon to'xtayotganda ochiq sessiyani yopadi."""
    loop = asyncio.get_running_loop()
    state = _loop_states.pop(loop, None)
    if state is not None:
        await state.bot.session.close()


async def _call_with_retry(state: _LoopState, action, *, chat_id: str):
    """Telegram chaqiruvini cheklov va 429 qayta urinishlari bilan bajaradi."""
    from aiogram.exceptions import TelegramRetryAfter

    for attempt in range(1, MAX_RETRY_AFTER_ATTEMPTS + 1):
        await state.limiter.acquire()
        try:
            return await action(state.bot)
        except TelegramRetryAfter as exc:
            if attempt == MAX_RETRY_AFTER_ATTEMPTS or exc.retry_after > MAX_RETRY_AFTER_SECONDS:
                logger.warning(
                    "Telegram cheklovi oshib ketdi, xabar yuborilmadi (chat_id=%s, retry_after=%s)",
                    chat_id,
                    exc.retry_after,
                )
                raise
            logger.info(
                "Telegram 429 qaytardi, %s soniyadan so'ng qayta urinamiz (chat_id=%s)",
                exc.retry_after,
                chat_id,
            )
            await asyncio.sleep(exc.retry_after)

    return None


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

    from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup

    reply_markup = None
    if button_text and button_url:
        reply_markup = InlineKeyboardMarkup(
            inline_keyboard=[[InlineKeyboardButton(text=button_text, url=button_url)]]
        )

    state = _get_state()

    async def _send(bot):
        return await bot.send_message(
            chat_id=chat_id, text=text, parse_mode=parse_mode, reply_markup=reply_markup
        )

    try:
        sent = await _call_with_retry(state, _send, chat_id=chat_id)
        return sent.message_id if sent is not None else None
    except Exception:
        logger.exception("Telegram xabarini yuborishda xatolik (chat_id=%s)", chat_id)
        return None


async def delete_telegram_message(chat_id: str, message_id: int) -> bool:
    if not settings.telegram_bot_token:
        return False

    state = _get_state()

    async def _delete(bot):
        return await bot.delete_message(chat_id=chat_id, message_id=message_id)

    try:
        await _call_with_retry(state, _delete, chat_id=chat_id)
        return True
    except Exception:
        # Xabar allaqachon o'chirilgan yoki foydalanuvchi botni bloklagan bo'lishi mumkin —
        # bu kutilgan holat, eslatmani yangilashni to'xtatib qo'ymasligi kerak.
        logger.info("Telegram xabarini o'chirib bo'lmadi (chat_id=%s, message_id=%s)", chat_id, message_id)
        return False


async def broadcast_telegram_message(
    chat_ids: list[str],
    text: str,
    *,
    parse_mode: str | None = None,
    button_text: str | None = None,
    button_url: str | None = None,
) -> tuple[int, int]:
    """Ko'p chatga xabar yuboradi va (muvaffaqiyatli, muvaffaqiyatsiz) sonini qaytaradi.

    Yuborish parallel boshlanadi, lekin global cheklagich ularni sekundiga
    MESSAGES_PER_SECOND tezlikda navbatga qo'yadi — shu tufayli 250 ta ota-onaga
    yuborilganda ham Telegram 429 bilan javob bermaydi.
    """
    if not chat_ids:
        return 0, 0

    results = await asyncio.gather(
        *[
            send_telegram_message(
                chat_id, text, parse_mode=parse_mode, button_text=button_text, button_url=button_url
            )
            for chat_id in chat_ids
        ]
    )

    sent = sum(1 for message_id in results if message_id is not None)
    failed = len(results) - sent
    if failed:
        logger.warning("Telegram tarqatmasi: %s ta yuborildi, %s ta yuborilmadi", sent, failed)
    return sent, failed
