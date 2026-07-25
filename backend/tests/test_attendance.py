from datetime import date, timedelta

import pytest

from app.modules.attendance.schemas import AttendanceMarkRequest
from app.modules.attendance.service import AttendanceError, mark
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
