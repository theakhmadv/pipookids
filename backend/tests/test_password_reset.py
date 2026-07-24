import pytest

from app.core.redis import redis_client
from app.core.security import hash_password, verify_password
from app.modules.users.repository import get_by_email
from app.modules.users.service import (
    PASSWORD_RESET_KEY_PREFIX,
    AuthError,
    confirm_password_reset,
    request_password_reset,
)
from tests.conftest import make_user


@pytest.fixture(autouse=True)
async def _clear_redis():
    await redis_client.connection_pool.disconnect()
    yield
    keys = (
        await redis_client.keys("password_reset:*")
        + await redis_client.keys("requests:password_reset:*")
    )
    if keys:
        await redis_client.delete(*keys)
    await redis_client.connection_pool.disconnect()


async def _admin_with_password(db, tenant, *, email="reset-target@test.uz", password="OldPass123"):
    return await make_user(
        db, tenant_id=tenant.id, role="tenant_admin", email=email, password_hash=hash_password(password)
    )


async def test_request_password_reset_creates_token_for_existing_admin(db, tenant):
    await _admin_with_password(db, tenant)

    await request_password_reset(db, email="reset-target@test.uz")

    keys = await redis_client.keys(f"{PASSWORD_RESET_KEY_PREFIX}*")
    assert len(keys) == 1


async def test_request_password_reset_silent_for_unknown_email(db, tenant):
    await request_password_reset(db, email="does-not-exist@test.uz")

    keys = await redis_client.keys(f"{PASSWORD_RESET_KEY_PREFIX}*")
    assert len(keys) == 0


async def test_confirm_password_reset_changes_password(db, tenant):
    user = await _admin_with_password(db, tenant)
    await request_password_reset(db, email=user.email)

    keys = await redis_client.keys(f"{PASSWORD_RESET_KEY_PREFIX}*")
    token = keys[0].removeprefix(PASSWORD_RESET_KEY_PREFIX)

    await confirm_password_reset(db, token=token, new_password="NewPass456")

    refreshed = await get_by_email(db, user.email)
    assert verify_password("NewPass456", refreshed.password_hash)
    assert not verify_password("OldPass123", refreshed.password_hash)


async def test_confirm_password_reset_token_is_single_use(db, tenant):
    user = await _admin_with_password(db, tenant)
    await request_password_reset(db, email=user.email)

    keys = await redis_client.keys(f"{PASSWORD_RESET_KEY_PREFIX}*")
    token = keys[0].removeprefix(PASSWORD_RESET_KEY_PREFIX)

    await confirm_password_reset(db, token=token, new_password="NewPass456")

    with pytest.raises(AuthError):
        await confirm_password_reset(db, token=token, new_password="AnotherPass789")


async def test_confirm_password_reset_invalid_token_fails(db, tenant):
    with pytest.raises(AuthError):
        await confirm_password_reset(db, token="not-a-real-token", new_password="NewPass456")
