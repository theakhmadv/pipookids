import asyncio
import logging

import httpx

from app.core.config import settings

logger = logging.getLogger("pipookids.email")

# Bitta o'tkinchi uzilish adminni tizimdan tashqarida qoldirmasligi kerak.
#
# Kirish kodi faqat pochta orqali keladi, ya'ni bu yagona kanal. 2026-08-08
# da Resend bir marta 10 soniyada javob bermadi va shu bitta uzilish kod
# umuman yetkazilmasligiga yetdi — admin sababini bilmay qoldi.
#
# Urinishlar soni va kutish vaqti ataylab kichik: kod Redis'da allaqachon
# turibdi va kirish jarayoni to'xtamaydi, shuning uchun bu yerda uzoq
# kutishning ma'nosi yo'q — kutayotgan odam kirish formasida turibdi.
EMAIL_ATTEMPTS = 2
EMAIL_TIMEOUT_SECONDS = 8
EMAIL_RETRY_DELAY_SECONDS = 1


async def send_email(to: str, subject: str, html: str) -> bool:
    if not settings.resend_api_key:
        logger.info("RESEND_API_KEY sozlanmagan, email yuborilmadi (to=%s)", to)
        return False

    payload = {
        "from": settings.email_from_address,
        "to": [to],
        "subject": subject,
        "html": html,
    }

    for attempt in range(1, EMAIL_ATTEMPTS + 1):
        try:
            async with httpx.AsyncClient(timeout=EMAIL_TIMEOUT_SECONDS) as client:
                response = await client.post(
                    "https://api.resend.com/emails",
                    headers={"Authorization": f"Bearer {settings.resend_api_key}"},
                    json=payload,
                )
        except httpx.HTTPError as exc:
            # Tarmoq yoki kutish vaqti — qaytadan urinib ko'rishga arziydi.
            logger.warning(
                "Email urinishi %s/%s muvaffaqiyatsiz (to=%s): %s", attempt, EMAIL_ATTEMPTS, to, exc
            )
        else:
            if response.is_success:
                return True

            # Resend NIMA UCHUN rad etganini yozamiz.
            #
            # Ilgari bu yerda faqat `raise_for_status()` turardi va log'da
            # javob tanasi ko'rinmasdi — "kalit yaroqsiz" bilan "domen
            # tasdiqlanmagan" bir xil ko'rinardi va sababni topish uchun
            # Resend'ga qo'lda so'rov yuborishga to'g'ri kelardi.
            logger.error(
                "Resend rad etdi (to=%s, status=%s): %s", to, response.status_code, response.text[:300]
            )
            # 4xx — sozlama xatosi: kalit, domen yoki manzil. Qayta urinish
            # buni tuzatmaydi, faqat kutish vaqtini uzaytiradi.
            if response.status_code < 500:
                return False

        if attempt < EMAIL_ATTEMPTS:
            await asyncio.sleep(EMAIL_RETRY_DELAY_SECONDS)

    logger.error("Email yuborilmadi (to=%s) — %s urinishdan keyin", to, EMAIL_ATTEMPTS)
    return False
