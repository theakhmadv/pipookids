"""Refresh tokenni brauzerga cookie orqali berish.

Ilgari ikkala token ham `localStorage` da yotardi. Sahifaga begona skript kirsa
(XSS) u refresh tokenni o'qib olib, o'z kompyuteridan uzoq vaqt kirib turishi
mumkin edi. `httpOnly` cookie'ni JavaScript umuman ko'ra olmaydi, shuning uchun
uni o'g'irlab chiqib bo'lmaydi.

Access token esa javob tanasida qaytadi va frontend uni faqat xotirada saqlaydi —
u 30 daqiqada eskiradi va sahifa yangilanishi bilan yo'qoladi.
"""

from fastapi import Response

from app.core.config import settings

# Frontend va API bitta domenda (`pipookids.com` → nginx `/api/*` ni backendga
# uzatadi), shuning uchun eng qattiq variant ishlaydi va CSRF yo'lini yopadi.
# SameSite sayt bo'yicha ishlaydi, port hisobga olinmaydi — lokal dev'da ham
# (localhost:3001 → localhost:8000) cookie yuboriladi.
SAMESITE = "strict"

REFRESH_PATH = "/"


def set_refresh_cookie(response: Response, refresh_token: str) -> None:
    response.set_cookie(
        key=settings.refresh_cookie_name,
        value=refresh_token,
        max_age=settings.refresh_token_expire_days * 24 * 3600,
        httponly=True,
        # Lokal dev HTTP orqali ishlaydi; production'da har doim HTTPS.
        secure=settings.is_production,
        samesite=SAMESITE,
        path=REFRESH_PATH,
    )


def clear_refresh_cookie(response: Response) -> None:
    response.delete_cookie(
        key=settings.refresh_cookie_name,
        httponly=True,
        secure=settings.is_production,
        samesite=SAMESITE,
        path=REFRESH_PATH,
    )
