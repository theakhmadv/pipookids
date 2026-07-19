import uuid
from datetime import date

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.attendance.models import Attendance
from app.modules.children.models import Child, Group
from app.modules.invoices.models import Invoice


async def finance_breakdown_by_status(
    db: AsyncSession, *, tenant_id: uuid.UUID, period: str
) -> list[tuple[str, int, float]]:
    result = await db.execute(
        select(Invoice.status, func.count(Invoice.id), func.coalesce(func.sum(Invoice.amount), 0))
        .where(Invoice.tenant_id == tenant_id, Invoice.period == period)
        .group_by(Invoice.status)
    )
    return list(result.all())


async def attendance_breakdown_by_group(
    db: AsyncSession, *, tenant_id: uuid.UUID, date_from: date, date_to: date
) -> list[tuple[uuid.UUID | None, str | None, str, int]]:
    result = await db.execute(
        select(Group.id, Group.name, Attendance.status, func.count(Attendance.id))
        .select_from(Attendance)
        .join(Child, Child.id == Attendance.child_id)
        .outerjoin(Group, Group.id == Child.group_id)
        .where(Child.tenant_id == tenant_id, Attendance.date >= date_from, Attendance.date <= date_to)
        .group_by(Group.id, Group.name, Attendance.status)
    )
    return list(result.all())
