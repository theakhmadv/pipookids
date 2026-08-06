"""Nofaol qilingan hisob tizimga kira olmasligini tekshiradi.

Ilgari refresh token is_active ni tekshirmasdi — ishdan bo'shagan xodim refresh
token muddati tugagunicha (30 kun) yangi access token olib turaverardi.
"""

import pytest

from app.core.security import create_refresh_token
from app.modules.users.service import AuthError, refresh_session


async def test_active_user_can_refresh(db, teacher_user):
    token = create_refresh_token(user_id=str(teacher_user.id))

    tokens = await refresh_session(db, token)

    # Ikkalasi ham qaytadi: access token ishlash uchun, refresh token esa
    # sessiya soatini noldan boshlash uchun.
    #
    # Yangi token ESKISIDAN FARQ QILISHI shart emas: JWT vaqti butun soniyada
    # yoziladi, ya'ni bir soniya ichida bir foydalanuvchiga berilgan ikki token
    # bayt-bayt bir xil bo'ladi. Muhimi — qaytgan narsa haqiqiy refresh token
    # va o'sha odamniki. Muddat cookie orqali uzayadi; buni
    # test_refresh_cookie.py tekshiradi.
    from app.core.security import decode_token

    assert tokens["access_token"]
    refreshed = decode_token(tokens["refresh_token"])
    assert refreshed["type"] == "refresh"
    assert refreshed["sub"] == str(teacher_user.id)


async def test_deactivated_user_cannot_refresh(db, teacher_user):
    token = create_refresh_token(user_id=str(teacher_user.id))
    teacher_user.is_active = False
    await db.commit()

    with pytest.raises(AuthError):
        await refresh_session(db, token)


async def test_access_token_is_not_accepted_as_refresh_token(db, teacher_user):
    from app.core.security import create_access_token

    access_token = create_access_token(
        user_id=str(teacher_user.id), tenant_id=str(teacher_user.tenant_id), role=teacher_user.role
    )

    with pytest.raises(AuthError):
        await refresh_session(db, access_token)
