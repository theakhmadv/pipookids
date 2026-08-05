from datetime import date, timedelta

import pytest

from app.modules.attendance.schemas import AttendanceBulkMarkRequest, AttendanceMarkRequest
from app.modules.attendance.service import AttendanceError, mark, mark_many
from tests.conftest import TODAY


async def test_teacher_can_mark_today(db, tenant, child, teacher_user):
    record = await mark(
        db,
        tenant_id=tenant.id,
        marked_by=teacher_user.id,
        marked_by_role="teacher",
        payload=AttendanceMarkRequest(child_id=child.id, date=TODAY, status="present"),
    )
    assert record.status == "present"


async def test_teacher_cannot_mark_past_date(db, tenant, child, teacher_user):
    yesterday = TODAY - timedelta(days=1)
    with pytest.raises(AttendanceError):
        await mark(
            db,
            tenant_id=tenant.id,
            marked_by=teacher_user.id,
            marked_by_role="teacher",
            payload=AttendanceMarkRequest(child_id=child.id, date=yesterday, status="present"),
        )


async def test_teacher_cannot_mark_child_outside_own_group(db, tenant, child):
    from tests.conftest import make_user

    other_teacher = await make_user(db, tenant_id=tenant.id, role="teacher", phone="998901000002")
    with pytest.raises(AttendanceError):
        await mark(
            db,
            tenant_id=tenant.id,
            marked_by=other_teacher.id,
            marked_by_role="teacher",
            payload=AttendanceMarkRequest(child_id=child.id, date=TODAY, status="present"),
        )


async def test_admin_can_mark_past_date_with_comment(db, tenant, child, admin_user):
    yesterday = TODAY - timedelta(days=1)
    record = await mark(
        db,
        tenant_id=tenant.id,
        marked_by=admin_user.id,
        marked_by_role="tenant_admin",
        payload=AttendanceMarkRequest(child_id=child.id, date=yesterday, status="absent", comment="tuzatish"),
    )
    assert record.status == "absent"


async def test_marking_same_child_and_date_twice_updates_in_place(db, tenant, child, admin_user):
    first = await mark(
        db,
        tenant_id=tenant.id,
        marked_by=admin_user.id,
        marked_by_role="tenant_admin",
        payload=AttendanceMarkRequest(child_id=child.id, date=TODAY, status="present", comment="birinchi"),
    )
    second = await mark(
        db,
        tenant_id=tenant.id,
        marked_by=admin_user.id,
        marked_by_role="tenant_admin",
        payload=AttendanceMarkRequest(child_id=child.id, date=TODAY, status="absent", comment="ikkinchi"),
    )
    assert first.id == second.id
    assert second.status == "absent"
    assert second.comment == "ikkinchi"


async def test_admin_must_provide_comment(db, tenant, child, admin_user):
    with pytest.raises(AttendanceError):
        await mark(
            db,
            tenant_id=tenant.id,
            marked_by=admin_user.id,
            marked_by_role="tenant_admin",
            payload=AttendanceMarkRequest(child_id=child.id, date=TODAY, status="present"),
        )


# --- Ommaviy belgilash ---------------------------------------------------


async def test_teacher_can_mark_whole_group_at_once(db, tenant, group, child, teacher_user):
    """"Hammasi keldi" — bitta so'rov bilan butun guruh.

    Ilgari tarbiyachi 23 ta bolani bittalab bosardi va har bosish alohida
    so'rov edi.
    """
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
        marked_by=teacher_user.id,
        marked_by_role="teacher",
        payload=AttendanceBulkMarkRequest(child_ids=[child.id, second.id], date=TODAY, status="present"),
    )

    assert len(records) == 2
    assert {r.status for r in records} == {"present"}


async def test_bulk_marking_is_all_or_nothing(db, tenant, group, child, teacher_user, monkeypatch):
    """Bitta bola o'tmasa hech biri yozilmaydi.

    Yarmi belgilanib qolsa tarbiyachi qaysi yarmi ekanini bilmasdi va ro'yxatni
    qaytadan ko'zdan kechirishga majbur bo'lardi.

    Tekshiruv aynan `commit` chaqirilmaganiga qaraydi: birinchi bola allaqachon
    `flush` qilingan bo'ladi va o'sha seansdan so'ralsa ko'rinadi — ya'ni
    jadvalni so'rash "yozildimi" degan savolga javob bermaydi.
    """
    from app.modules.children.repository import create_child

    committed = False
    original_commit = db.commit

    async def spy_commit():
        nonlocal committed
        committed = True
        await original_commit()

    monkeypatch.setattr(db, "commit", spy_commit)

    other_group_child = await create_child(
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
    await db.flush()

    with pytest.raises(AttendanceError):
        await mark_many(
            db,
            tenant_id=tenant.id,
            marked_by=teacher_user.id,
            marked_by_role="teacher",
            payload=AttendanceBulkMarkRequest(
                child_ids=[child.id, other_group_child.id], date=TODAY, status="present"
            ),
        )

    assert committed is False


async def test_teacher_cannot_bulk_mark_a_past_day(db, tenant, child, teacher_user):
    with pytest.raises(AttendanceError):
        await mark_many(
            db,
            tenant_id=tenant.id,
            marked_by=teacher_user.id,
            marked_by_role="teacher",
            payload=AttendanceBulkMarkRequest(
                child_ids=[child.id], date=TODAY - timedelta(days=1), status="present"
            ),
        )


async def test_admin_bulk_marking_still_needs_a_comment(db, tenant, child, admin_user):
    with pytest.raises(AttendanceError, match="izoh"):
        await mark_many(
            db,
            tenant_id=tenant.id,
            marked_by=admin_user.id,
            marked_by_role="tenant_admin",
            payload=AttendanceBulkMarkRequest(child_ids=[child.id], date=TODAY, status="present"),
        )


async def test_bulk_marking_ignores_repeated_children(db, tenant, child, teacher_user):
    records = await mark_many(
        db,
        tenant_id=tenant.id,
        marked_by=teacher_user.id,
        marked_by_role="teacher",
        payload=AttendanceBulkMarkRequest(child_ids=[child.id, child.id], date=TODAY, status="present"),
    )
    assert len(records) == 1
