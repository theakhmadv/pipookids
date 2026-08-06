"""Refresh token httpOnly cookie'da yuriladi.

Ilgari ikkala token ham brauzerning `localStorage` ida yotardi — sahifaga
begona skript kirsa, refresh tokenni o'qib olib uzoq muddat kirib turishi
mumkin edi. Cookie `httpOnly` bo'lgani uchun JavaScript uni ko'ra olmaydi;
shu xususiyat yo'qolib qolmasligi uchun HTTP darajasida tekshiriladi.
"""

import uuid
from http.cookies import SimpleCookie

import httpx
import pytest

from app.core.config import settings
from app.core.database import get_db
from app.core.security import create_refresh_token
from app.main import app
from app.modules.users.service import LOGIN_OTP_KEY_PREFIX, revoke_user_sessions
from app.core.redis import redis_client
from app.core.security import hash_password
from tests.conftest import make_user

COOKIE = settings.refresh_cookie_name


@pytest.fixture
async def client(db):
    """So'rovlar test sessiyasidan foydalanadi — aks holda ular alohida ulanishda
    ketib, testda yaratilgan, hali commit qilinmagan ma'lumotni ko'rmasdi."""

    async def _get_db():
        yield db

    app.dependency_overrides[get_db] = _get_db
    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as c:
        yield c
    app.dependency_overrides.clear()


async def _admin(db):
    email = f"cookie-{uuid.uuid4().hex}@test.uz"
    user = await make_user(
        db,
        tenant_id=None,
        role="super_admin",
        email=email,
        password_hash=hash_password("CorrectPass123"),
    )
    return user, email


def _cookie_attrs(response: httpx.Response) -> dict:
    jar = SimpleCookie()
    for header in response.headers.get_list("set-cookie"):
        jar.load(header)
    assert COOKIE in jar, f"cookie o'rnatilmadi: {response.headers.get_list('set-cookie')}"
    return jar[COOKIE]


async def test_verified_login_sets_an_httponly_cookie(client, db, monkeypatch):
    from app.modules.users import service as users_service

    async def _sent(*args, **kwargs):
        return True

    monkeypatch.setattr(users_service, "send_email", _sent)
    _, email = await _admin(db)

    await client.post("/auth/login", json={"email": email, "password": "CorrectPass123"})
    code = await redis_client.get(f"{LOGIN_OTP_KEY_PREFIX}{email}")
    response = await client.post("/auth/login/verify", json={"email": email, "code": code})

    assert response.status_code == 200
    morsel = _cookie_attrs(response)
    assert morsel["httponly"], "JavaScript cookie'ni o'qiy olmasligi kerak"
    assert morsel["samesite"].lower() == "strict"
    # Muddat config'dagi qiymatga bog'liq — hozir bir soat.
    assert int(morsel["max-age"]) == settings.refresh_token_expire_hours * 3600


async def test_refresh_works_from_the_cookie_alone(client, db, teacher_user):
    """Brauzer tanada hech narsa yubormaydi — cookie yetarli bo'lishi kerak."""
    client.cookies.set(COOKIE, create_refresh_token(user_id=str(teacher_user.id)))

    response = await client.post("/auth/refresh")

    assert response.status_code == 200, response.text
    assert response.json()["access_token"]
    # Yangi cookie ham qaytishi shart: muddat "tegilmagan vaqt" ni sanashi
    # kerak, aks holda u sessiyaning umri bo'lib qolardi va ishlab o'tirgan
    # odam bir soatdan keyin ishning o'rtasida chiqarib yuborilardi.
    assert COOKIE in response.cookies, "yangilanishda refresh cookie qaytadan berilmadi"
    assert int(_cookie_attrs(response)["max-age"]) == settings.refresh_token_expire_hours * 3600


async def test_refresh_without_a_cookie_is_rejected(client):
    response = await client.post("/auth/refresh")

    assert response.status_code == 401
    assert "Sessiya topilmadi" in response.text


async def test_a_revoked_session_clears_the_cookie(client, db, teacher_user):
    """Yaroqsiz cookie brauzerda qolib ketsa, har so'rovda bekorga urinilardi."""
    token = create_refresh_token(user_id=str(teacher_user.id))
    await revoke_user_sessions(teacher_user.id)
    client.cookies.set(COOKIE, token)

    response = await client.post("/auth/refresh")

    assert response.status_code == 401
    # O'chirish — bo'sh qiymatli, muddati o'tgan cookie yuborish orqali bo'ladi.
    assert any(COOKIE in header for header in response.headers.get_list("set-cookie"))


async def test_phone_login_also_sets_the_cookie(client, db, teacher_user):
    from app.core.phone import normalize_phone

    normalized = normalize_phone(teacher_user.phone)
    await redis_client.set(f"otp:{normalized}", "123456", ex=300)

    response = await client.post(
        "/auth/otp/verify", json={"phone": f"+{normalized}", "code": "123456"}
    )

    assert response.status_code == 200, response.text
    assert _cookie_attrs(response)["httponly"]


async def test_logout_clears_the_cookie(client, db, teacher_user):
    from app.core.security import create_access_token

    access = create_access_token(
        user_id=str(teacher_user.id), tenant_id=str(teacher_user.tenant_id), role=teacher_user.role
    )
    client.cookies.set(COOKIE, create_refresh_token(user_id=str(teacher_user.id)))

    response = await client.post("/auth/logout", headers={"Authorization": f"Bearer {access}"})

    assert response.status_code == 204
    assert any(COOKIE in header for header in response.headers.get_list("set-cookie"))
