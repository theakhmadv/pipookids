import uuid
from datetime import date

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.roles import Role
from app.modules.attendance.models import Attendance
from app.modules.attendance.repository import list_attendance, summary_for_date, upsert_attendance
from app.modules.attendance.schemas import AttendanceMarkRequest, AttendanceSummaryItem, AttendanceSummaryOut
from app.modules.children.repository import get_child, is_parent_of_child, list_children_for_parent


class AttendanceError(Exception):
    pass


async def mark(
    db: AsyncSession,
    *,
    tenant_id: uuid.UUID,
    marked_by: uuid.UUID,
    marked_by_role: str,
    payload: AttendanceMarkRequest,
) -> Attendance:
    child = await get_child(db, tenant_id=tenant_id, child_id=payload.child_id)
    if child is None:
        raise AttendanceError("Bola topilmadi")

    if marked_by_role == Role.TENANT_ADMIN.value and not (payload.comment and payload.comment.strip()):
        raise AttendanceError("Admin davomatni o'zgartirishda izoh kiritishi shart")

    record = await upsert_attendance(
        db,
        child_id=payload.child_id,
        on_date=payload.date,
        attendance_status=payload.status,
        comment=payload.comment,
        marked_by=marked_by,
    )
    await db.commit()
    return record


async def get_history_for_claims(
    db: AsyncSession,
    *,
    tenant_id: uuid.UUID,
    role: str,
    user_id: uuid.UUID,
    child_id: uuid.UUID | None,
    date_from: date | None,
    date_to: date | None,
) -> list[Attendance]:
    if role == Role.PARENT.value:
        if child_id is not None:
            if not await is_parent_of_child(db, parent_id=user_id, child_id=child_id):
                raise AttendanceError("Bu bola sizga tegishli emas")
            child_ids = [child_id]
        else:
            own_children = await list_children_for_parent(db, tenant_id=tenant_id, parent_id=user_id)
            child_ids = [child.id for child in own_children]
    else:
        child_ids = [child_id] if child_id is not None else None

    return await list_attendance(
        db, tenant_id=tenant_id, child_ids=child_ids, date_from=date_from, date_to=date_to
    )


async def get_summary(
    db: AsyncSession, *, tenant_id: uuid.UUID, on_date: date, group_id: uuid.UUID | None
) -> AttendanceSummaryOut:
    rows = await summary_for_date(db, tenant_id=tenant_id, on_date=on_date, group_id=group_id)
    return AttendanceSummaryOut(
        date=on_date, items=[AttendanceSummaryItem(status=status, count=count) for status, count in rows]
    )
