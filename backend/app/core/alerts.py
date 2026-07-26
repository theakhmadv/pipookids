import logging
from datetime import datetime, timezone

from fastapi import Request

from app.core.config import settings
from app.core.redis import redis_client
from app.core.telegram import send_telegram_message

logger = logging.getLogger("pipookids.alerts")

ALERT_COOLDOWN_SECONDS = 300


async def alert_unhandled_error(request: Request, exc: Exception) -> None:
    logger.exception("Unhandled exception on %s %s", request.method, request.url.path)

    if not settings.admin_alert_chat_id:
        return

    error_key = f"error_alert:{type(exc).__name__}:{request.url.path}"
    try:
        was_set = await redis_client.set(error_key, "1", ex=ALERT_COOLDOWN_SECONDS, nx=True)
    except Exception:
        logger.exception("Redis orqali xato-alert cooldown tekshiruvida muammo")
        was_set = True

    if not was_set:
        return

    text = (
        f"🔴 {settings.brand_name} backend xatosi\n"
        f"Yo'l: {request.method} {request.url.path}\n"
        f"Xato turi: {type(exc).__name__}\n"
        f"Xabar: {str(exc)[:300]}\n"
        f"Vaqt (UTC): {datetime.now(timezone.utc).strftime('%Y-%m-%d %H:%M:%S')}"
    )
    await send_telegram_message(settings.admin_alert_chat_id, text)
