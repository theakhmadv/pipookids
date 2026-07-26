"""Chiqish va parol tiklashda sessiyalar bekor qilinishini tekshiradi.

JWT holatsiz bo'lgani uchun tokenning o'zini o'chirib bo'lmaydi — bekor qilingan
vaqt Redis'da saqlanadi va undan oldin berilgan tokenlar rad etiladi.
"""

import asyncio

import pytest

from app.core.security import create_refresh_token
from app.modules.users.service import (
    AuthError,
    confirm_password_reset,
    refresh_access_token,
    revoke_user_sessions,
)


async def test_token_works_before_logout(db, teacher_user):
    token = create_refresh_token(user_id=str(teacher_user.id))

    assert await refresh_access_token(db, token)


async def test_token_is_rejected_after_logout(db, teacher_user):
    token = create_refresh_token(user_id=str(teacher_user.id))
    # iat sekundlarda saqlanadi — bekor qilish keyingi soniyaga tushishi uchun
    await asyncio.sleep(1.1)

    await revoke_user_sessions(teacher_user.id)

    with pytest.raises(AuthError, match="Sessiya tugatilgan"):
        await refresh_access_token(db, token)


async def test_new_login_after_logout_works(db, teacher_user):
    await revoke_user_sessions(teacher_user.id)
    await asyncio.sleep(1.1)

    # Chiqishdan keyin qaytadan kirgan foydalanuvchining tokeni ishlashi kerak
    fresh = create_refresh_token(user_id=str(teacher_user.id))

    assert await refresh_access_token(db, fresh)


async def test_logout_does_not_affect_other_users(db, teacher_user, parent_user):
    other_token = create_refresh_token(user_id=str(parent_user.id))
    await asyncio.sleep(1.1)

    await revoke_user_sessions(teacher_user.id)

    assert await refresh_access_token(db, other_token)


async def test_password_reset_revokes_old_sessions(db, admin_user):
    from app.core.redis import redis_client
    from app.modules.users.service import PASSWORD_RESET_KEY_PREFIX

    token = create_refresh_token(user_id=str(admin_user.id))
    await asyncio.sleep(1.1)

    reset_token = "test-reset-token"
    await redis_client.set(f"{PASSWORD_RESET_KEY_PREFIX}{reset_token}", str(admin_user.id), ex=300)
    await confirm_password_reset(db, token=reset_token, new_password="YangiParol123")

    # Parolni o'g'irlagan odam tiklashdan keyin kirib turaverishi mumkin emas
    with pytest.raises(AuthError, match="Sessiya tugatilgan"):
        await refresh_access_token(db, token)
