import logging

import httpx

from app.core.config import settings

logger = logging.getLogger("pipookids.email")


async def send_email(to: str, subject: str, html: str) -> bool:
    if not settings.resend_api_key:
        logger.info("RESEND_API_KEY sozlanmagan, email yuborilmadi (to=%s)", to)
        return False

    try:
        async with httpx.AsyncClient(timeout=10) as client:
            response = await client.post(
                "https://api.resend.com/emails",
                headers={"Authorization": f"Bearer {settings.resend_api_key}"},
                json={
                    "from": settings.email_from_address,
                    "to": [to],
                    "subject": subject,
                    "html": html,
                },
            )
            response.raise_for_status()
        return True
    except Exception:
        logger.exception("Email yuborishda xatolik (to=%s)", to)
        return False
