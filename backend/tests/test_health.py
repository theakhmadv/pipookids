from datetime import timedelta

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
            child_id=child.id, date=TODAY, skin_status="clean", temperature_status="normal"
        ),
    )
    assert record.skin_status == "clean"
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
        payload=HealthCheckMarkRequest(child_id=child.id, date=TODAY, temperature_status="high"),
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
            temperature_status="high",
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
            child_ids=[child.id, second.id], date=TODAY, skin_status="clean", temperature_status="normal"
        ),
    )

    assert len(records) == 2
    assert {r.temperature_status for r in records} == {"normal"}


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
