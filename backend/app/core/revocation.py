"""Sessiyani bekor qilish — chiqish, parol almashtirish, xodimni bo'shatish.

JWT holatsiz: berilgan tokenni "o'chirib" bo'lmaydi. Buning o'rniga bekor
qilingan payt Redis'da saqlanadi va undan OLDIN berilgan tokenlar rad etiladi
(`iat` bo'yicha). Shu bitta yozuv odamning barcha qurilmalaridagi barcha
tokenlarini bir yo'la yopadi.

Tekshiruv ikki joyda bajariladi: refresh tokenni yangilashda va har bir so'rov
kelganda (`app.core.deps`). Ikkinchisi bo'lmasa, bo'shatilgan xodim qo'lidagi
access token muddati tugagunicha (30 daqiqa) ishlayverardi — davomat
belgilashga ham, ma'lumot ko'rishga ham yetadigan vaqt.

**Redis ishlamasa yo'l ochiq qoladi.** Aks holda kesh serverining uzilishi
butun bog'chani tizimdan chiqarib yuborardi — bu hal qilinayotgan muammodan
ancha katta zarar. Himoya bunda ham butunlay yo'qolmaydi: refresh qilishda
`is_active` bazadan o'qiladi, ya'ni kirish eng ko'pi bilan access token
muddati o'tguncha davom etadi.
"""

import logging
import uuid
from datetime import datetime, timezone

from app.core.config import settings
from app.core.redis import redis_client

logger = logging.getLogger("pipookids.revocation")

REVOKED_BEFORE_KEY_PREFIX = "auth:revoked_before:"


async def revoke_user_sessions(user_id: uuid.UUID) -> None:
    """Foydalanuvchiga shu paytgacha berilgan barcha tokenlarni bekor qiladi.

    Kalit refresh token muddatidan keyin o'zi eskiradi — undan keyin bekor
    qilinadigan token ham qolmaydi.
    """
    # Vaqt soniyaning kasr qismi bilan saqlanadi. Ilgari u butun soniyaga
    # yaxlitlanardi va JWT'ning `iat` i ham soniyalarda bo'lgani uchun, aynan
    # chiqish soniyasida berilgan token "bekor qilingandan oldin emas" deb
    # hisoblanib, ishlab qolaverardi.
    try:
        await redis_client.set(
            f"{REVOKED_BEFORE_KEY_PREFIX}{user_id}",
            str(datetime.now(timezone.utc).timestamp()),
            ex=settings.refresh_token_expire_hours * 3600,
        )
    except Exception:
        # Yozib bo'lmadi — eski token o'z muddati tugaguncha ishlaydi. Buni
        # jimgina o'tkazib yubormaymiz.
        logger.exception("Sessiyani bekor qilish yozuvi saqlanmadi (user_id=%s)", user_id)


async def is_revoked(user_id: str, issued_at: int | None) -> bool:
    try:
        revoked_before = await redis_client.get(f"{REVOKED_BEFORE_KEY_PREFIX}{user_id}")
    except Exception:
        logger.exception("Sessiya holatini o'qib bo'lmadi (user_id=%s)", user_id)
        return False

    if revoked_before is None:
        return False
    if issued_at is None:
        # Eski formatdagi token — ehtiyot yuzasidan bekor qilingan deb hisoblanadi
        return True
    # Shubhali holatda (token chiqish bilan bir soniyada berilgan) token bekor
    # qilingan deb hisoblanadi — xavfsiz tomonga og'ish shu.
    return issued_at < float(revoked_before)
