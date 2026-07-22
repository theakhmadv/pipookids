import uuid
from datetime import date

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.attendance.models import Attendance
from app.modules.children.models import Child, Group


async def attendance_breakdown_by_group(
    db: AsyncSession,
    *,
    tenant_id: uuid.UUID,
    date_from: date,
    date_to: date,
    group_id: uuid.UUID | None = None,
) -> list[tuple[uuid.UUID | None, str | None, str, int]]:
    query = (
        select(Group.id, Group.name, Attendance.status, func.count(Attendance.id))
        .select_from(Attendance)
        .join(Child, Child.id == Attendance.child_id)
        .outerjoin(Group, Group.id == Child.group_id)
        .where(Child.tenant_id == tenant_id, Attendance.date >= date_from, Attendance.date <= date_to)
    )
    if group_id is not None:
        query = query.where(Child.group_id == group_id)
    query = query.group_by(Group.id, Group.name, Attendance.status)
    result = await db.execute(query)
    return list(result.all())
