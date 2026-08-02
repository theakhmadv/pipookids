import logging
from datetime import datetime, timezone

from fastapi import Request

from app.core.config import settings
from app.core.redis import redis_client
from app.core.telegram import send_telegram_message

logger = logging.getLogger("pipookids.alerts")

ALERT_COOLDOWN_SECONDS = 300


async def alert_error(*, source: str, context: str, exc: Exception) -> None:
    """Kutilmagan xatoni logga yozadi va adminga Telegram orqali xabar beradi.

    Ilgari bu faqat backend uchun ishlardi. Bot butunlay jim edi: handler xato
    bersa ota-ona hech qanday javob olmasdi va admin ham bilmasdi. Shuning
    uchun mexanizm shu yerga ko'chirildi va ikkala jarayon ham undan
    foydalanadi.

    `context` — xato qayerda bo'lgani (backend uchun yo'l, bot uchun buyruq).
    Cooldown kaliti shu yerdan quriladi: bitta buzilgan buyruq minutiga o'nlab
    bir xil ogohlantirish yubormasligi kerak.
    """
    logger.exception("%s xatosi: %s", source, context)

    if not settings.admin_alert_chat_id:
        return

    error_key = f"error_alert:{source}:{type(exc).__name__}:{context}"
    try:
        was_set = await redis_client.set(error_key, "1", ex=ALERT_COOLDOWN_SECONDS, nx=True)
    except Exception:
        logger.exception("Redis orqali xato-alert cooldown tekshiruvida muammo")
        was_set = True

    if not was_set:
        return

    text = (
        f"🔴 {settings.brand_name} {source} xatosi\n"
        f"Qayerda: {context}\n"
        f"Xato turi: {type(exc).__name__}\n"
        f"Xabar: {str(exc)[:300]}\n"
        f"Vaqt (UTC): {datetime.now(timezone.utc).strftime('%Y-%m-%d %H:%M:%S')}"
    )
    await send_telegram_message(settings.admin_alert_chat_id, text)


async def alert_unhandled_error(request: Request, exc: Exception) -> None:
    await alert_error(source="backend", context=f"{request.method} {request.url.path}", exc=exc)
