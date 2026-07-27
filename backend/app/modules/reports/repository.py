import uuid
from datetime import date
from decimal import Decimal

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.attendance.models import Attendance
from app.modules.children.models import Child, Group
from app.modules.invoices.models import Invoice, Payment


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


async def attendance_present_by_group(
    db: AsyncSession,
    *,
    tenant_id: uuid.UUID,
    date_from: date,
    date_to: date,
    present_statuses: set[str],
) -> list[tuple[uuid.UUID | None, str | None, int]]:
    """Oraliqdagi "kelgan" belgilari soni. Bir kunlik hisobotda bu o'sha kuni
    kelgan bolalar soniga teng; uzunroq davrda esa kelgan-kunlar yig'indisi."""
    query = (
        select(Group.id, Group.name, func.count(Attendance.id))
        .select_from(Attendance)
        .join(Child, Child.id == Attendance.child_id)
        .outerjoin(Group, Group.id == Child.group_id)
        .where(
            Child.tenant_id == tenant_id,
            Attendance.date >= date_from,
            Attendance.date <= date_to,
            Attendance.status.in_(present_statuses),
        )
        .group_by(Group.id, Group.name)
    )
    result = await db.execute(query)
    return list(result.all())


async def payments_by_group(
    db: AsyncSession, *, tenant_id: uuid.UUID, ms_from: int, ms_to: int
) -> list[tuple[uuid.UUID | None, str | None, Decimal | None, int]]:
    query = (
        # Payment.amount — aynan shu to'lovda tushgan pul. Ilgari bu yerda
        # Invoice.amount qo'shilardi: bo'lib to'langanda dashboard haqiqatda
        # tushgan puldan ko'p ko'rsatardi (500 ming to'lansa ham 1 mln deb).
        select(Group.id, Group.name, func.sum(Payment.amount), func.count(Payment.id))
        .select_from(Payment)
        .join(Invoice, Invoice.id == Payment.invoice_id)
        .join(Child, Child.id == Invoice.child_id)
        .outerjoin(Group, Group.id == Child.group_id)
        .where(
            Invoice.tenant_id == tenant_id,
            Payment.status == "paid",
            Payment.perform_time_ms >= ms_from,
            Payment.perform_time_ms < ms_to,
        )
        .group_by(Group.id, Group.name)
    )
    result = await db.execute(query)
    return list(result.all())
