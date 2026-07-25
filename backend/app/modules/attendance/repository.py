import uuid
from datetime import date

from sqlalchemy import delete as sa_delete
from sqlalchemy import func, select
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.attendance.models import Attendance
from app.modules.children.models import Child


async def get_by_child_and_date(
    db: AsyncSession, *, child_id: uuid.UUID, on_date: date
) -> Attendance | None:
    result = await db.execute(
        select(Attendance).where(Attendance.child_id == child_id, Attendance.date == on_date)
    )
    return result.scalar_one_or_none()


async def upsert_attendance(
    db: AsyncSession,
    *,
    child_id: uuid.UUID,
    on_date: date,
    attendance_status: str,
    comment: str | None,
    marked_by: uuid.UUID,
) -> Attendance:
    stmt = (
        pg_insert(Attendance)
        .values(
            child_id=child_id,
            date=on_date,
            status=attendance_status,
            comment=comment,
            marked_by=marked_by,
        )
        .on_conflict_do_update(
            constraint="uq_attendance_child_date",
            set_={"status": attendance_status, "comment": comment, "marked_by": marked_by},
        )
        .returning(Attendance)
    )
    result = await db.execute(stmt, execution_options={"populate_existing": True})
    await db.flush()
    return result.scalar_one()


async def list_attendance(
    db: AsyncSession,
    *,
    tenant_id: uuid.UUID,
    child_ids: list[uuid.UUID] | None = None,
    date_from: date | None = None,
    date_to: date | None = None,
) -> list[Attendance]:
    query = select(Attendance).join(Child, Child.id == Attendance.child_id).where(Child.tenant_id == tenant_id)
    if child_ids is not None:
        query = query.where(Attendance.child_id.in_(child_ids))
    if date_from is not None:
        query = query.where(Attendance.date >= date_from)
    if date_to is not None:
        query = query.where(Attendance.date <= date_to)
    result = await db.execute(query.order_by(Attendance.date.desc()))
    return list(result.scalars().all())


async def summary_for_date(
    db: AsyncSession, *, tenant_id: uuid.UUID, on_date: date, group_id: uuid.UUID | None
) -> list[tuple[str, int]]:
    query = (
        select(Attendance.status, func.count(Attendance.id))
        .join(Child, Child.id == Attendance.child_id)
        .where(Child.tenant_id == tenant_id, Attendance.date == on_date)
    )
    if group_id is not None:
        query = query.where(Child.group_id == group_id)
    query = query.group_by(Attendance.status)
    result = await db.execute(query)
    return list(result.all())


async def delete_attendance_for_child(db: AsyncSession, *, child_id: uuid.UUID) -> None:
    await db.execute(sa_delete(Attendance).where(Attendance.child_id == child_id))
