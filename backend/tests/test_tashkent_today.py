"""Kun chegarasi Toshkent bo'yicha, server soati bo'yicha emas.

Serverlar UTC'da yuradi, bog'chalar esa yo'q. `date.today()` shu sababli
yarim tundan soat 5 gacha KECHAGI sanani beradi — va shu oynada standart
sana oynasi bir kunga surilib, o'sha kuni qo'yilgan belgilar ro'yxatga
umuman tushmasdi.

Aynan shu xato ikkita routerda qolib ketgan edi (davomat va ko'rik). Endi
"bugun" degan savolga butun tizim bitta joydan javob oladi.
"""

from datetime import date, datetime, timedelta
from zoneinfo import ZoneInfo

import httpx
import pytest

from app.core import dates
from app.core.database import get_db
from app.core.security import create_access_token
from app.main import app
from app.modules.attendance.repository import upsert_attendance
from app.modules.health.repository import upsert_health_check

UTC = ZoneInfo("UTC")


@pytest.fixture
async def client(db):
    async def _get_db():
        yield db

    app.dependency_overrides[get_db] = _get_db
    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as c:
        yield c
    app.dependency_overrides.clear()


def _admin_headers(admin_user) -> dict:
    token = create_access_token(
        user_id=str(admin_user.id), tenant_id=str(admin_user.tenant_id), role="tenant_admin"
    )
    return {"Authorization": f"Bearer {token}"}


def test_today_follows_tashkent_not_the_server_clock():
    assert dates.today() == datetime.now(dates.TASHKENT_TZ).date()


def test_the_two_clocks_disagree_inside_the_late_evening_window():
    """Xato aynan shu oynada ko'rinardi — qoidaning o'zini qayd etib qo'yamiz."""
    late_utc = datetime(2026, 8, 16, 20, 30, tzinfo=UTC)

    assert late_utc.date() == date(2026, 8, 16)
    assert late_utc.astimezone(dates.TASHKENT_TZ).date() == date(2026, 8, 17)


def test_no_module_reaches_for_the_server_date():
    """`date.today()` ilova kodida umuman chaqirilmasligi kerak.

    Bitta chaqiruv qaytib kelsa, u boshqalaridan bir kun farq qiladigan
    "bugun" ni keltirib chiqaradi va buni ko'z bilan ilg'ash qiyin.

    Tekshiruv `ast` orqali boradi, matn qidiruvi orqali emas: izohlarda bu
    nom ataylab tilga olinadi (nima uchun ishlatilmasligi shu yerda
    tushuntirilgan) va matn qidiruvi ularni ham xato deb ko'rsatardi.

    Buyruq qatori skriptlari mustasno: ular odam qo'lida, o'z serverida
    ishlaydi va faqat argumentga standart qiymat beradi.
    """
    import ast
    import pathlib

    root = pathlib.Path(dates.__file__).parent.parent
    cli_scripts = {"check_nodavlat.py", "backfill_nodavlat.py"}

    def calls_date_today(source: str) -> bool:
        for node in ast.walk(ast.parse(source)):
            if (
                isinstance(node, ast.Call)
                and isinstance(node.func, ast.Attribute)
                and node.func.attr == "today"
                and isinstance(node.func.value, ast.Name)
                and node.func.value.id == "date"
            ):
                return True
        return False

    offenders = [
        str(path.relative_to(root))
        for path in root.rglob("*.py")
        if path.name not in cli_scripts and calls_date_today(path.read_text())
    ]
    assert offenders == [], f"date.today() qolib ketgan: {offenders}"


async def test_attendance_default_window_ends_on_the_tashkent_date(
    client, db, admin_user, child, monkeypatch
):
    """Sanasiz so'rov bugungi belgini ko'rsatishi kerak — server UTC'da bo'lsa ham."""
    tashkent_today = date(2026, 8, 17)
    monkeypatch.setattr("app.modules.attendance.router.today", lambda: tashkent_today)

    await upsert_attendance(
        db,
        child_id=child.id,
        on_date=tashkent_today,
        attendance_status="present",
        comment=None,
        marked_by=admin_user.id,
    )
    await db.commit()

    response = await client.get("/attendance", headers=_admin_headers(admin_user))

    assert response.status_code == 200, response.text
    marked_dates = {row["date"] for row in response.json()}
    assert tashkent_today.isoformat() in marked_dates, (
        "bugungi belgi standart oynadan tushib qoldi — oyna server sanasi bo'yicha qurilgan"
    )


async def test_attendance_default_window_still_spans_a_month(client, db, admin_user, child, monkeypatch):
    """Oyna kengligi o'zgarmadi: 31 kun ichidagisi kiradi, undan eskisi yo'q."""
    tashkent_today = date(2026, 8, 17)
    monkeypatch.setattr("app.modules.attendance.router.today", lambda: tashkent_today)

    inside = tashkent_today - timedelta(days=30)
    outside = tashkent_today - timedelta(days=40)
    for on_date in (inside, outside):
        await upsert_attendance(
            db,
            child_id=child.id,
            on_date=on_date,
            attendance_status="present",
            comment=None,
            marked_by=admin_user.id,
        )
    await db.commit()

    response = await client.get("/attendance", headers=_admin_headers(admin_user))
    marked_dates = {row["date"] for row in response.json()}

    assert inside.isoformat() in marked_dates
    assert outside.isoformat() not in marked_dates


async def test_health_default_window_ends_on_the_tashkent_date(
    client, db, admin_user, child, monkeypatch
):
    tashkent_today = date(2026, 8, 17)
    monkeypatch.setattr("app.modules.health.router.today", lambda: tashkent_today)

    await upsert_health_check(
        db,
        child_id=child.id,
        on_date=tashkent_today,
        fields={"skin_status": "clean"},
        marked_by=admin_user.id,
    )
    await db.commit()

    response = await client.get("/health-checks", headers=_admin_headers(admin_user))

    assert response.status_code == 200, response.text
    checked_dates = {row["date"] for row in response.json()}
    assert tashkent_today.isoformat() in checked_dates, (
        "bugungi ko'rik standart oynadan tushib qoldi"
    )
