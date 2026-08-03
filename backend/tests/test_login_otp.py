"""Parol bilan kirish ikki bosqichli: emailga kod ketadi.

Super-admin ham, bog'cha admini ham parolni to'g'ri kiritgach darhol token
olmaydi — avval pochtasiga kelgan kodni tasdiqlaydi. Tarbiyachi va ota-ona bu
yo'ldan yurmaydi, ular Telegram orqali kod oladi.
"""

import uuid

import pytest

from app.core.redis import redis_client
from app.core.security import hash_password
from app.modules.users.service import (
    LOGIN_OTP_KEY_PREFIX,
    LOGIN_OTP_REQUEST_LIMIT,
    AuthError,
    RateLimitError,
    login,
    verify_login_code,
)
from tests.conftest import make_user


@pytest.fixture(autouse=True)
def _email_always_sends(monkeypatch):
    """Testlarda haqiqiy email yuborilmaydi — Resend sozlanmagan bo'lsa
    send_email False qaytaradi va login xato beradi."""
    from app.modules.users import service as users_service

    async def _sent(*args, **kwargs) -> bool:
        return True

    monkeypatch.setattr(users_service, "send_email", _sent)


async def _make_admin(db, tenant, role: str) -> str:
    email = f"{role}-{uuid.uuid4().hex}@test.uz"
    await make_user(
        db,
        tenant_id=None if role == "super_admin" else tenant.id,
        role=role,
        email=email,
        password_hash=hash_password("CorrectPass123"),
    )
    return email


async def _stored_code(email: str) -> str:
    code = await redis_client.get(f"{LOGIN_OTP_KEY_PREFIX}{email}")
    assert code is not None, "kod Redis'da saqlanmagan"
    return code


@pytest.mark.parametrize("role", ["tenant_admin", "super_admin"])
async def test_password_login_asks_for_an_email_code(db, tenant, role):
    email = await _make_admin(db, tenant, role)

    result = await login(db, email, "CorrectPass123")

    assert result["status"] == "verification_required"
    assert "access_token" not in result, "kod tasdiqlanmasdan token berilmasligi kerak"


@pytest.mark.parametrize("role", ["tenant_admin", "super_admin"])
async def test_correct_code_returns_tokens(db, tenant, role):
    email = await _make_admin(db, tenant, role)
    await login(db, email, "CorrectPass123")

    tokens = await verify_login_code(db, email=email, code=await _stored_code(email))

    assert tokens["access_token"]
    assert tokens["refresh_token"]


async def test_wrong_code_is_rejected(db, tenant):
    email = await _make_admin(db, tenant, "tenant_admin")
    await login(db, email, "CorrectPass123")
    stored = await _stored_code(email)
    wrong = "000000" if stored != "000000" else "111111"

    with pytest.raises(AuthError, match="Kod noto'g'ri"):
        await verify_login_code(db, email=email, code=wrong)


async def test_code_is_single_use(db, tenant):
    email = await _make_admin(db, tenant, "tenant_admin")
    await login(db, email, "CorrectPass123")
    code = await _stored_code(email)

    await verify_login_code(db, email=email, code=code)

    with pytest.raises(AuthError, match="Kod noto'g'ri"):
        await verify_login_code(db, email=email, code=code)


async def test_deactivated_admin_cannot_verify_a_code(db, tenant):
    from app.modules.users.repository import get_by_email, update_user

    email = await _make_admin(db, tenant, "tenant_admin")
    await login(db, email, "CorrectPass123")
    code = await _stored_code(email)

    user = await get_by_email(db, email)
    await update_user(db, user=user, is_active=False)
    await db.commit()

    with pytest.raises(AuthError, match="Foydalanuvchi topilmadi"):
        await verify_login_code(db, email=email, code=code)


async def test_repeated_code_requests_are_throttled(db, tenant):
    """Parolni bilgan odam ham adminning pochtasini kod bilan ko'mib tashlay olmaydi."""
    email = await _make_admin(db, tenant, "tenant_admin")

    for _ in range(LOGIN_OTP_REQUEST_LIMIT):
        await login(db, email, "CorrectPass123")

    with pytest.raises(RateLimitError, match="Juda ko'p so'rov"):
        await login(db, email, "CorrectPass123")


# --- Pochta ishlamay qolganda ------------------------------------------------


@pytest.fixture
def _email_never_sends(monkeypatch):
    """Resend o'chgan, kaliti eskirgan yoki hisobi to'xtatilgan holat."""
    from app.modules.users import service as users_service

    async def _failed(*args, **kwargs) -> bool:
        return False

    monkeypatch.setattr(users_service, "send_email", _failed)

    async def _no_alert(**kwargs) -> None:
        return None

    monkeypatch.setattr(users_service, "alert_error", _no_alert)


async def test_login_continues_when_email_cannot_be_sent(db, tenant, _email_never_sends):
    """Ilgari bu yerda xato ko'tarilardi va kirish shu joyda tugardi — ya'ni
    pochta xizmati o'chsa bog'chaning barcha adminlari tizimdan butunlay
    chiqib qolardi. Endi jarayon davom etadi va kod ekrani ochiladi."""
    email = await _make_admin(db, tenant, "tenant_admin")

    result = await login(db, email, "CorrectPass123")

    assert result["status"] == "verification_required"
    assert result["code_delivered"] is False, "yetkazilmagani frontendga aytilishi kerak"
    assert "access_token" not in result, "kod tasdiqlanmasdan token berilmasligi kerak"


async def test_code_still_works_when_email_failed(db, tenant, _email_never_sends):
    """Kod Redis'da turadi — uni boshqa yo'l bilan olib kirish mumkin
    (docs/02 — "Admin tizimga kira olmayapti")."""
    email = await _make_admin(db, tenant, "tenant_admin")
    await login(db, email, "CorrectPass123")

    tokens = await verify_login_code(db, email=email, code=await _stored_code(email))

    assert tokens["access_token"]


async def test_email_failure_does_not_weaken_the_code_check(db, tenant, _email_never_sends):
    """Yetkazish buzilgani kodni tekshirishni yumshatmasligi kerak."""
    email = await _make_admin(db, tenant, "tenant_admin")
    await login(db, email, "CorrectPass123")
    stored = await _stored_code(email)
    wrong = "000000" if stored != "000000" else "111111"

    with pytest.raises(AuthError, match="Kod noto'g'ri"):
        await verify_login_code(db, email=email, code=wrong)


async def test_wrong_password_still_fails_when_email_is_down(db, tenant, _email_never_sends):
    """Pochta o'chgani parolni chetlab o'tish yo'liga aylanmasligi kerak."""
    email = await _make_admin(db, tenant, "tenant_admin")

    with pytest.raises(AuthError, match="Email yoki parol noto'g'ri"):
        await login(db, email, "NotThePassword")

    assert await redis_client.get(f"{LOGIN_OTP_KEY_PREFIX}{email}") is None
