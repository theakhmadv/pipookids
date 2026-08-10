from datetime import timedelta
from decimal import Decimal

import pytest
from pydantic import ValidationError

from app.modules.health.schemas import HealthCheckBulkMarkRequest, HealthCheckMarkRequest
from app.modules.health.service import (
    HealthCheckError,
    get_history_for_claims,
    mark,
    mark_many,
)
from tests.conftest import TODAY, make_user


async def test_nurse_can_mark_today(db, tenant, child, nurse_user):
    record = await mark(
        db,
        tenant_id=tenant.id,
        marked_by=nurse_user.id,
        marked_by_role="nurse",
        payload=HealthCheckMarkRequest(
            child_id=child.id, date=TODAY, skin_status="clean", temperature=Decimal("36.6")
        ),
    )
    assert record.skin_status == "clean"
    assert record.temperature == Decimal("36.6")
    # Holat mijozdan kelmadi — u shu raqamdan hisoblandi.
    assert record.temperature_status == "normal"


async def test_nurse_cannot_mark_past_date(db, tenant, child, nurse_user):
    with pytest.raises(HealthCheckError):
        await mark(
            db,
            tenant_id=tenant.id,
            marked_by=nurse_user.id,
            marked_by_role="nurse",
            payload=HealthCheckMarkRequest(
                child_id=child.id, date=TODAY - timedelta(days=1), skin_status="clean"
            ),
        )


async def test_nurse_can_mark_a_child_from_any_group(db, tenant, nurse_user):
    """Hamshira guruhga biriktirilmagan — bog'chadagi har bir bola unga tegishli.

    Tarbiyachida bu boshqacha: u faqat o'z guruhini belgilaydi. Shu farq
    saqlanmasa, hamshira ertalabki ko'rikni umuman o'tkaza olmasdi.
    """
    from app.modules.children.repository import create_child

    outsider = await create_child(
        db,
        tenant_id=tenant.id,
        first_name="Guruhsiz",
        last_name="Bola",
        middle_name=None,
        birth_date=None,
        birth_certificate_number=None,
        pinfl=None,
        group_id=None,
    )
    await db.commit()

    record = await mark(
        db,
        tenant_id=tenant.id,
        marked_by=nurse_user.id,
        marked_by_role="nurse",
        payload=HealthCheckMarkRequest(child_id=outsider.id, date=TODAY, skin_status="issue"),
    )
    assert record.skin_status == "issue"


async def test_marking_temperature_keeps_the_skin_status(db, tenant, child, nurse_user):
    """Ikkinchi bosish birinchisini o'chirmaydi.

    Hamshira ro'yxatni ustunma-ustun to'ldiradi: avval terisi, keyin harorati.
    So'rovda yuborilmagan ustun "bo'shatilsin" deb o'qilsa, ertalabki teri
    belgisi harorat belgilanishi bilan yo'qolib ketardi.
    """
    await mark(
        db,
        tenant_id=tenant.id,
        marked_by=nurse_user.id,
        marked_by_role="nurse",
        payload=HealthCheckMarkRequest(child_id=child.id, date=TODAY, skin_status="clean"),
    )
    record = await mark(
        db,
        tenant_id=tenant.id,
        marked_by=nurse_user.id,
        marked_by_role="nurse",
        payload=HealthCheckMarkRequest(child_id=child.id, date=TODAY, temperature=Decimal("38.2")),
    )

    assert record.skin_status == "clean"
    assert record.temperature_status == "high"


async def test_marking_same_child_and_date_twice_updates_in_place(db, tenant, child, nurse_user):
    first = await mark(
        db,
        tenant_id=tenant.id,
        marked_by=nurse_user.id,
        marked_by_role="nurse",
        payload=HealthCheckMarkRequest(child_id=child.id, date=TODAY, skin_status="clean"),
    )
    second = await mark(
        db,
        tenant_id=tenant.id,
        marked_by=nurse_user.id,
        marked_by_role="nurse",
        payload=HealthCheckMarkRequest(child_id=child.id, date=TODAY, skin_status="issue"),
    )
    assert first.id == second.id
    assert second.skin_status == "issue"


async def test_a_request_without_any_status_is_rejected(child):
    with pytest.raises(ValidationError):
        HealthCheckMarkRequest(child_id=child.id, date=TODAY)


async def test_admin_must_provide_comment(db, tenant, child, admin_user):
    with pytest.raises(HealthCheckError, match="izoh"):
        await mark(
            db,
            tenant_id=tenant.id,
            marked_by=admin_user.id,
            marked_by_role="tenant_admin",
            payload=HealthCheckMarkRequest(child_id=child.id, date=TODAY, skin_status="clean"),
        )


async def test_admin_can_correct_a_past_day_with_a_comment(db, tenant, child, admin_user):
    record = await mark(
        db,
        tenant_id=tenant.id,
        marked_by=admin_user.id,
        marked_by_role="tenant_admin",
        payload=HealthCheckMarkRequest(
            child_id=child.id,
            date=TODAY - timedelta(days=1),
            temperature=Decimal("38.2"),
            comment="hamshira xato belgilagan",
        ),
    )
    assert record.temperature_status == "high"


async def test_unknown_child_is_rejected(db, tenant, nurse_user):
    import uuid

    with pytest.raises(HealthCheckError, match="topilmadi"):
        await mark(
            db,
            tenant_id=tenant.id,
            marked_by=nurse_user.id,
            marked_by_role="nurse",
            payload=HealthCheckMarkRequest(child_id=uuid.uuid4(), date=TODAY, skin_status="clean"),
        )


# --- Harorat: son va undan hisoblanadigan holat --------------------------


@pytest.mark.parametrize(
    ("value", "expected"),
    [
        ("36.6", "normal"),
        ("36.9", "normal"),
        # Chegaraning o'zi ham "yuqori" — 37.0 dan BOSHLAB.
        ("37.0", "high"),
        ("39.4", "high"),
    ],
)
async def test_status_is_derived_from_the_number(db, tenant, child, nurse_user, value, expected):
    record = await mark(
        db,
        tenant_id=tenant.id,
        marked_by=nurse_user.id,
        marked_by_role="nurse",
        payload=HealthCheckMarkRequest(child_id=child.id, date=TODAY, temperature=Decimal(value)),
    )
    assert record.temperature_status == expected


@pytest.mark.parametrize("value", ["366", "33.9", "42.1", "0"])
async def test_an_impossible_reading_is_rejected(child, value):
    """`36.6` o'rniga `366` terish telefonda juda oson.

    Chegarasiz bunday qiymat jimgina "yuqori harorat" bo'lib o'tib ketardi va
    yozuvda hech qachon o'lchanmagan son qolardi.
    """
    with pytest.raises(ValidationError):
        HealthCheckMarkRequest(child_id=child.id, date=TODAY, temperature=Decimal(value))


async def test_the_client_cannot_set_the_status_itself(db, tenant, child, nurse_user):
    """Holat faqat sondan hisoblanadi.

    Ikkalasi ham qabul qilinsa, ular vaqt o'tib bir-biriga zid bo'lib qolardi:
    `38.2` yozuvi "normal" deb belgilangan holda saqlanishi mumkin edi.
    """
    payload = HealthCheckMarkRequest(
        child_id=child.id, date=TODAY, temperature=Decimal("38.2"), temperature_status="normal"
    )
    # Pydantic notanish maydonni tashlab yuboradi — u sxemada umuman yo'q.
    assert not hasattr(payload, "temperature_status")

    record = await mark(
        db, tenant_id=tenant.id, marked_by=nurse_user.id, marked_by_role="nurse", payload=payload
    )
    assert record.temperature_status == "high"


async def test_correcting_the_number_moves_the_status_with_it(db, tenant, child, nurse_user, admin_user):
    await mark(
        db,
        tenant_id=tenant.id,
        marked_by=nurse_user.id,
        marked_by_role="nurse",
        payload=HealthCheckMarkRequest(child_id=child.id, date=TODAY, temperature=Decimal("38.2")),
    )
    record = await mark(
        db,
        tenant_id=tenant.id,
        marked_by=admin_user.id,
        marked_by_role="tenant_admin",
        payload=HealthCheckMarkRequest(
            child_id=child.id, date=TODAY, temperature=Decimal("36.6"), comment="termometr xato ko'rsatgan"
        ),
    )
    assert record.temperature == Decimal("36.6")
    assert record.temperature_status == "normal"


# --- Ommaviy belgilash ---------------------------------------------------


async def test_nurse_can_mark_everyone_at_once(db, tenant, group, child, nurse_user):
    from app.modules.children.repository import create_child

    second = await create_child(
        db,
        tenant_id=tenant.id,
        first_name="Ikkinchi",
        last_name="Bola",
        middle_name=None,
        birth_date=None,
        birth_certificate_number=None,
        pinfl=None,
        group_id=group.id,
    )
    await db.commit()

    records = await mark_many(
        db,
        tenant_id=tenant.id,
        marked_by=nurse_user.id,
        marked_by_role="nurse",
        payload=HealthCheckBulkMarkRequest(
            child_ids=[child.id, second.id], date=TODAY, skin_status="clean"
        ),
    )

    assert len(records) == 2
    assert {r.skin_status for r in records} == {"clean"}
    # Ommaviy tugma haroratga TEGMAYDI: uni butun ro'yxatga bir xil qilib
    # qo'yish o'lchanmagan qiymatni yozib qo'yish bo'lardi.
    assert {r.temperature for r in records} == {None}


async def test_bulk_marking_is_all_or_nothing(db, tenant, child, nurse_user, monkeypatch):
    """Bitta bola o'tmasa hech biri yozilmaydi.

    Tekshiruv `commit` chaqirilmaganiga qaraydi: birinchi bola allaqachon
    `flush` qilingan bo'ladi va o'sha seansdan so'ralsa ko'rinadi.
    """
    import uuid

    committed = False
    original_commit = db.commit

    async def spy_commit():
        nonlocal committed
        committed = True
        await original_commit()

    monkeypatch.setattr(db, "commit", spy_commit)

    with pytest.raises(HealthCheckError):
        await mark_many(
            db,
            tenant_id=tenant.id,
            marked_by=nurse_user.id,
            marked_by_role="nurse",
            payload=HealthCheckBulkMarkRequest(
                child_ids=[child.id, uuid.uuid4()], date=TODAY, skin_status="clean"
            ),
        )

    assert committed is False


async def test_nurse_cannot_bulk_mark_a_past_day(db, tenant, child, nurse_user):
    with pytest.raises(HealthCheckError):
        await mark_many(
            db,
            tenant_id=tenant.id,
            marked_by=nurse_user.id,
            marked_by_role="nurse",
            payload=HealthCheckBulkMarkRequest(
                child_ids=[child.id], date=TODAY - timedelta(days=1), skin_status="clean"
            ),
        )


async def test_admin_bulk_marking_still_needs_a_comment(db, tenant, child, admin_user):
    with pytest.raises(HealthCheckError, match="izoh"):
        await mark_many(
            db,
            tenant_id=tenant.id,
            marked_by=admin_user.id,
            marked_by_role="tenant_admin",
            payload=HealthCheckBulkMarkRequest(child_ids=[child.id], date=TODAY, skin_status="clean"),
        )


async def test_bulk_marking_ignores_repeated_children(db, tenant, child, nurse_user):
    records = await mark_many(
        db,
        tenant_id=tenant.id,
        marked_by=nurse_user.id,
        marked_by_role="nurse",
        payload=HealthCheckBulkMarkRequest(child_ids=[child.id, child.id], date=TODAY, skin_status="clean"),
    )
    assert len(records) == 1


# --- Kim nimani o'qiy oladi ----------------------------------------------


async def _mark_today(db, tenant, nurse, child, **statuses):
    return await mark(
        db,
        tenant_id=tenant.id,
        marked_by=nurse.id,
        marked_by_role="nurse",
        payload=HealthCheckMarkRequest(child_id=child.id, date=TODAY, **statuses),
    )


async def test_teacher_sees_only_their_own_group(db, tenant, group, child, nurse_user, teacher_user):
    """Tarbiyachiga o'z guruhi kerak — bolaning ertalab kasal ekani kun davomida
    unga ta'sir qiladi. Boshqa guruhning bolasi esa unga tegishli emas."""
    from app.modules.children.repository import create_child

    other = await create_child(
        db,
        tenant_id=tenant.id,
        first_name="Begona",
        last_name="Bola",
        middle_name=None,
        birth_date=None,
        birth_certificate_number=None,
        pinfl=None,
        group_id=None,
    )
    await db.commit()

    await _mark_today(db, tenant, nurse_user, child, skin_status="clean")
    await _mark_today(db, tenant, nurse_user, other, skin_status="issue")

    records = await get_history_for_claims(
        db,
        tenant_id=tenant.id,
        role="teacher",
        user_id=teacher_user.id,
        child_id=None,
        date_from=TODAY,
        date_to=TODAY,
    )

    assert [r.child_id for r in records] == [child.id]


async def test_teacher_cannot_ask_for_a_child_outside_their_group(db, tenant, nurse_user, teacher_user):
    from app.modules.children.repository import create_child

    other = await create_child(
        db,
        tenant_id=tenant.id,
        first_name="Begona",
        last_name="Bola",
        middle_name=None,
        birth_date=None,
        birth_certificate_number=None,
        pinfl=None,
        group_id=None,
    )
    await db.commit()
    await _mark_today(db, tenant, nurse_user, other, skin_status="issue")

    with pytest.raises(HealthCheckError, match="tegishli emas"):
        await get_history_for_claims(
            db,
            tenant_id=tenant.id,
            role="teacher",
            user_id=teacher_user.id,
            child_id=other.id,
            date_from=TODAY,
            date_to=TODAY,
        )


async def test_a_teacher_without_a_group_sees_nothing(db, tenant, child, nurse_user):
    """Guruhsiz tarbiyachi — bo'sh ro'yxat, xato emas. Yangi qo'shilgan xodim
    guruh biriktirilgunicha aynan shu holatda turadi."""
    await _mark_today(db, tenant, nurse_user, child, skin_status="clean")

    stray = await make_user(db, tenant_id=tenant.id, role="teacher", phone="998901000009")

    records = await get_history_for_claims(
        db,
        tenant_id=tenant.id,
        role="teacher",
        user_id=stray.id,
        child_id=None,
        date_from=TODAY,
        date_to=TODAY,
    )

    assert records == []


async def test_nurse_sees_every_group(db, tenant, group, child, nurse_user):
    from app.modules.children.repository import create_child

    other = await create_child(
        db,
        tenant_id=tenant.id,
        first_name="Begona",
        last_name="Bola",
        middle_name=None,
        birth_date=None,
        birth_certificate_number=None,
        pinfl=None,
        group_id=None,
    )
    await db.commit()

    await _mark_today(db, tenant, nurse_user, child, skin_status="clean")
    await _mark_today(db, tenant, nurse_user, other, skin_status="issue")

    records = await get_history_for_claims(
        db,
        tenant_id=tenant.id,
        role="nurse",
        user_id=nurse_user.id,
        child_id=None,
        date_from=TODAY,
        date_to=TODAY,
    )

    assert {r.child_id for r in records} == {child.id, other.id}


# --- Bolani o'chirish ----------------------------------------------------


async def test_deleting_a_child_removes_its_health_checks(db, tenant, child, nurse_user, admin_user):
    """Ko'rik yozuvi `children.id` ga tashqi kalit bilan bog'langan — u
    tozalanmasa bolani o'chirish butunlay imkonsiz bo'lardi."""
    from app.modules.children.service import remove_child
    from app.modules.health.repository import list_health_checks

    await mark(
        db,
        tenant_id=tenant.id,
        marked_by=nurse_user.id,
        marked_by_role="nurse",
        payload=HealthCheckMarkRequest(child_id=child.id, date=TODAY, skin_status="clean"),
    )

    await remove_child(db, tenant_id=tenant.id, child_id=child.id, actor_user_id=admin_user.id)

    assert await list_health_checks(db, tenant_id=tenant.id) == []


# --- Xodim yaratish ------------------------------------------------------


async def test_nurse_is_created_without_a_group(db, tenant, admin_user):
    from app.modules.users.schemas import NurseCreateRequest
    from app.modules.users.service import create_nurse

    nurse = await create_nurse(
        db,
        tenant_id=tenant.id,
        payload=NurseCreateRequest(first_name="Dilnoza", last_name="Karimova", phone="+998901234567"),
        actor_user_id=admin_user.id,
    )

    assert nurse.role == "nurse"
    # Telefon normallashtirilib saqlanadi — kirish OTP'si aynan shu ko'rinishni izlaydi.
    assert nurse.phone == "998901234567"


async def test_a_taken_phone_is_rejected(db, tenant, admin_user, nurse_user):
    from app.modules.users.schemas import NurseCreateRequest
    from app.modules.users.service import UserCreateError, create_nurse

    with pytest.raises(UserCreateError):
        await create_nurse(
            db,
            tenant_id=tenant.id,
            payload=NurseCreateRequest(first_name="Ikkinchi", last_name="Hamshira", phone=nurse_user.phone),
            actor_user_id=admin_user.id,
        )


# --- Ko'rik ro'yxatini kelganlar bilan cheklash ------------------------------


async def test_present_list_includes_late_but_not_absent(db, tenant, group, admin_user):
    from app.modules.attendance.repository import upsert_attendance
    from app.modules.children.models import Child
    from app.modules.health.service import list_present_children

    came = Child(tenant_id=tenant.id, group_id=group.id, first_name="Keldi", last_name="Bola")
    late = Child(tenant_id=tenant.id, group_id=group.id, first_name="Kech", last_name="Bola")
    away = Child(tenant_id=tenant.id, group_id=group.id, first_name="Yo'q", last_name="Bola")
    excused = Child(tenant_id=tenant.id, group_id=group.id, first_name="Sababli", last_name="Bola")
    db.add_all([came, late, away, excused])
    await db.commit()

    for child, status in ((came, "present"), (late, "late"), (away, "absent"), (excused, "excused")):
        await upsert_attendance(
            db,
            child_id=child.id,
            on_date=TODAY,
            attendance_status=status,
            comment=None,
            marked_by=admin_user.id,
        )
    await db.commit()

    result = await list_present_children(db, tenant_id=tenant.id, on_date=TODAY)

    # "Kech qoldi" — bola binoda, ko'rikdan o'tishi kerak. "Sababli" esa yo'q.
    assert set(result.child_ids) == {came.id, late.id}
    assert result.marked_total == 4


async def test_unmarked_day_is_told_apart_from_nobody_came(db, tenant, group, admin_user):
    # Bu ikkisi bir xil ko'rinsa, tarbiyachi davomatni qo'yishga ulgurmagan
    # ertalab hamshira bo'sh ro'yxat oldida qolardi.
    from app.modules.attendance.repository import upsert_attendance
    from app.modules.children.models import Child
    from app.modules.health.service import list_present_children

    child = Child(tenant_id=tenant.id, group_id=group.id, first_name="Test", last_name="Bola")
    db.add(child)
    await db.commit()

    unmarked = await list_present_children(db, tenant_id=tenant.id, on_date=TODAY)
    assert unmarked.child_ids == []
    assert unmarked.marked_total == 0

    await upsert_attendance(
        db,
        child_id=child.id,
        on_date=TODAY,
        attendance_status="absent",
        comment=None,
        marked_by=admin_user.id,
    )
    await db.commit()

    nobody_came = await list_present_children(db, tenant_id=tenant.id, on_date=TODAY)
    assert nobody_came.child_ids == []
    assert nobody_came.marked_total == 1


# --- Adashib qo'yilgan yozuvni bekor qilish ---------------------------------


async def test_nurse_can_clear_todays_check(db, tenant, child, nurse_user):
    from app.modules.health.schemas import HealthCheckClearRequest
    from app.modules.health.service import clear

    await mark(
        db,
        tenant_id=tenant.id,
        marked_by=nurse_user.id,
        marked_by_role="nurse",
        payload=HealthCheckMarkRequest(
            child_id=child.id, date=TODAY, skin_status="clean", temperature=Decimal("36.6")
        ),
    )

    record = await clear(
        db,
        tenant_id=tenant.id,
        marked_by=nurse_user.id,
        marked_by_role="nurse",
        payload=HealthCheckClearRequest(child_id=child.id, date=TODAY),
    )

    # Bo'shatilgan yozuv "tekshirilmagan" bilan bir xil ko'rinadi.
    assert record.skin_status is None
    assert record.temperature is None
    assert record.temperature_status is None


async def test_clearing_keeps_the_row_so_the_trace_survives(db, tenant, child, nurse_user):
    from app.modules.health.repository import list_health_checks
    from app.modules.health.schemas import HealthCheckClearRequest
    from app.modules.health.service import clear

    await mark(
        db,
        tenant_id=tenant.id,
        marked_by=nurse_user.id,
        marked_by_role="nurse",
        payload=HealthCheckMarkRequest(child_id=child.id, date=TODAY, skin_status="issue"),
    )
    await clear(
        db,
        tenant_id=tenant.id,
        marked_by=nurse_user.id,
        marked_by_role="nurse",
        payload=HealthCheckClearRequest(child_id=child.id, date=TODAY),
    )

    rows = await list_health_checks(db, tenant_id=tenant.id, child_ids=[child.id])
    assert len(rows) == 1


async def test_nurse_cannot_clear_a_past_day(db, tenant, child, nurse_user):
    from app.modules.health.schemas import HealthCheckClearRequest
    from app.modules.health.service import clear

    # Bekor qilish ham belgilash bilan bir xil qoidada: o'tgan kun admin ishi.
    with pytest.raises(HealthCheckError):
        await clear(
            db,
            tenant_id=tenant.id,
            marked_by=nurse_user.id,
            marked_by_role="nurse",
            payload=HealthCheckClearRequest(child_id=child.id, date=TODAY - timedelta(days=1)),
        )


async def test_admin_must_explain_a_clear(db, tenant, child, admin_user):
    from app.modules.health.schemas import HealthCheckClearRequest
    from app.modules.health.service import clear

    with pytest.raises(HealthCheckError):
        await clear(
            db,
            tenant_id=tenant.id,
            marked_by=admin_user.id,
            marked_by_role="tenant_admin",
            payload=HealthCheckClearRequest(child_id=child.id, date=TODAY),
        )


async def test_clearing_nothing_is_not_an_error(db, tenant, child, nurse_user):
    from app.modules.health.schemas import HealthCheckClearRequest
    from app.modules.health.service import clear

    # Yozuv yo'q bo'lsa bo'sh qator yaratilmaydi.
    result = await clear(
        db,
        tenant_id=tenant.id,
        marked_by=nurse_user.id,
        marked_by_role="nurse",
        payload=HealthCheckClearRequest(child_id=child.id, date=TODAY),
    )
    assert result is None
