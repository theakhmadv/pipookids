import uuid
from datetime import date

from sqlalchemy import delete as sa_delete
from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.children.models import Child
from app.modules.health.models import HealthCheck


async def upsert_health_check(
    db: AsyncSession,
    *,
    child_id: uuid.UUID,
    on_date: date,
    fields: dict,
    marked_by: uuid.UUID,
) -> HealthCheck:
    """Yozuvni yaratadi yoki BERILGAN ustunlarni yangilaydi.

    `fields` da faqat so'rovda kelgan ustunlar bo'ladi. Bu muhim: hamshira
    haroratni belgilaganda ertalab qo'yilgan teri holati saqlanib qolishi kerak,
    aks holda ikkinchi bosish birinchisini o'chirib tashlardi.
    """
    stmt = (
        pg_insert(HealthCheck)
        .values(child_id=child_id, date=on_date, marked_by=marked_by, **fields)
        .on_conflict_do_update(
            constraint="uq_health_check_child_date",
            set_={**fields, "marked_by": marked_by},
        )
        .returning(HealthCheck)
    )
    result = await db.execute(stmt, execution_options={"populate_existing": True})
    await db.flush()
    return result.scalar_one()


async def list_health_checks(
    db: AsyncSession,
    *,
    tenant_id: uuid.UUID,
    child_ids: list[uuid.UUID] | None = None,
    date_from: date | None = None,
    date_to: date | None = None,
) -> list[HealthCheck]:
    query = select(HealthCheck).join(Child, Child.id == HealthCheck.child_id).where(Child.tenant_id == tenant_id)
    if child_ids is not None:
        query = query.where(HealthCheck.child_id.in_(child_ids))
    if date_from is not None:
        query = query.where(HealthCheck.date >= date_from)
    if date_to is not None:
        query = query.where(HealthCheck.date <= date_to)
    result = await db.execute(query.order_by(HealthCheck.date.desc()))
    return list(result.scalars().all())


async def delete_health_checks_for_child(db: AsyncSession, *, child_id: uuid.UUID) -> None:
    await db.execute(sa_delete(HealthCheck).where(HealthCheck.child_id == child_id))
