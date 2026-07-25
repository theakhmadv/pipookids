import uuid

import pytest

from app.core.phone import normalize_phone
from app.core.redis import redis_client
from app.core.security import hash_password
from app.modules.users.repository import get_by_email, update_user
from app.modules.users.service import (
    MAX_VERIFY_ATTEMPTS,
    OTP_KEY_PREFIX,
    OTP_REQUEST_LIMIT,
    AuthError,
    RateLimitError,
    authenticate,
    request_otp,
    verify_otp,
)
from tests.conftest import make_user


@pytest.fixture(autouse=True)
async def _clear_redis_after():
    # redis_client global singleton bo'lgani uchun, har bir test o'z event loop'ida
    # ishlashi uchun ulanish poolini majburan qayta ochamiz.
    await redis_client.connection_pool.disconnect()
    yield
    keys = (
        await redis_client.keys("attempts:*")
        + await redis_client.keys("lockout:*")
        + await redis_client.keys("requests:*")
    )
    if keys:
        await redis_client.delete(*keys)
    await redis_client.connection_pool.disconnect()


async def _fresh_admin(db, tenant):
    email = f"ratelimit-{uuid.uuid4().hex}@test.uz"
    await make_user(
        db,
        tenant_id=tenant.id,
        role="tenant_admin",
        email=email,
        password_hash=hash_password("CorrectPass123"),
    )
    return email


async def test_locks_out_after_max_failed_attempts(db, tenant):
    email = await _fresh_admin(db, tenant)

    for _ in range(MAX_VERIFY_ATTEMPTS):
        with pytest.raises(AuthError):
            await authenticate(db, email, "wrong-password")

    with pytest.raises(AuthError, match="Juda ko'p noto'g'ri urinish"):
        await authenticate(db, email, "CorrectPass123")


async def test_fewer_than_max_attempts_does_not_lock(db, tenant):
    email = await _fresh_admin(db, tenant)

    for _ in range(MAX_VERIFY_ATTEMPTS - 1):
        with pytest.raises(AuthError):
            await authenticate(db, email, "wrong-password")

    user = await authenticate(db, email, "CorrectPass123")
    assert user.email == email


async def test_successful_login_clears_previous_failed_attempts(db, tenant):
    email = await _fresh_admin(db, tenant)

    with pytest.raises(AuthError):
        await authenticate(db, email, "wrong-password")
    await authenticate(db, email, "CorrectPass123")

    assert await redis_client.get(f"attempts:password:{email}") is None


async def test_otp_request_is_throttled_after_limit(db, tenant, teacher_user):
    for _ in range(OTP_REQUEST_LIMIT):
        with pytest.raises(AuthError):
            # telegram_chat_id yo'q, shuning uchun har bir urinish shu xatoga tushadi,
            # lekin so'rov hisoblagichi baribir oshib boradi
            await request_otp(db, phone=teacher_user.phone)

    with pytest.raises(RateLimitError, match="Juda ko'p so'rov"):
        await request_otp(db, phone=teacher_user.phone)


async def test_deactivated_user_cannot_authenticate_with_password(db, tenant):
    email = await _fresh_admin(db, tenant)

    user = await get_by_email(db, email)
    await update_user(db, user=user, is_active=False)
    await db.commit()

    with pytest.raises(AuthError, match="Email yoki parol noto'g'ri"):
        await authenticate(db, email, "CorrectPass123")


async def test_deactivated_user_cannot_request_otp(db, tenant, teacher_user):
    await update_user(db, user=teacher_user, is_active=False)
    await db.commit()

    with pytest.raises(AuthError, match="Bu raqam ro'yxatdan o'tmagan"):
        await request_otp(db, phone=teacher_user.phone)


async def test_deactivated_user_cannot_verify_otp(db, tenant, teacher_user):
    normalized = normalize_phone(teacher_user.phone)
    await redis_client.set(f"{OTP_KEY_PREFIX}{normalized}", "123456", ex=300)
    await update_user(db, user=teacher_user, is_active=False)
    await db.commit()

    with pytest.raises(AuthError, match="Bu raqam ro'yxatdan o'tmagan"):
        await verify_otp(db, phone=teacher_user.phone, code="123456")
