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


# --- Qo'ldagi access token ------------------------------------------------
#
# Refresh yo'li yopilgani yetmaydi: bo'shatilgan xodimning qo'lida hali
# ishlaydigan access token turadi va u 30 daqiqa yashaydi. Shu vaqt davomat
# belgilashga ham, guruh ma'lumotini ko'chirib olishga ham yetadi.


@pytest.fixture
async def client(db):
    """So'rovlar test sessiyasidan foydalanadi — aks holda ular alohida
    ulanishda ketib, testda yaratilgan ma'lumotni ko'rmasdi."""
    import httpx

    from app.core.database import get_db
    from app.main import app

    async def _get_db():
        yield db

    app.dependency_overrides[get_db] = _get_db
    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as c:
        yield c
    app.dependency_overrides.clear()


def _access(user):
    from app.core.security import create_access_token

    return {
        "Authorization": f"Bearer {create_access_token(user_id=str(user.id), tenant_id=str(user.tenant_id), role=user.role)}"
    }


async def test_a_live_token_still_works(client, db, teacher_user):
    """Tekshiruv ishlayotgan odamni to'sib qo'ymasligi kerak."""
    res = await client.get("/children", headers=_access(teacher_user))

    assert res.status_code == 200, res.text


async def test_deactivating_a_user_kills_their_token_at_once(client, db, tenant, teacher_user, admin_user):
    from app.modules.users.schemas import UserUpdate
    from app.modules.users.service import update_user_detail

    headers = _access(teacher_user)
    assert (await client.get("/children", headers=headers)).status_code == 200

    await update_user_detail(
        db,
        tenant_id=tenant.id,
        user_id=teacher_user.id,
        payload=UserUpdate(is_active=False),
        actor_user_id=admin_user.id,
    )

    res = await client.get("/children", headers=headers)
    assert res.status_code == 401, res.text


async def test_deleting_a_user_kills_their_token_at_once(client, db, tenant, nurse_user, admin_user):
    from app.modules.users.service import remove_user

    headers = _access(nurse_user)
    assert (await client.get("/children", headers=headers)).status_code == 200

    await remove_user(db, tenant_id=tenant.id, user_id=nurse_user.id, actor_user_id=admin_user.id)

    res = await client.get("/children", headers=headers)
    assert res.status_code == 401, res.text
