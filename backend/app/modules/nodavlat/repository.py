import uuid
from datetime import date

from sqlalchemy import func, select
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.nodavlat.models import NodavlatVisit


async def upsert_visits(db: AsyncSession, *, tenant_id: uuid.UUID, on_date: date, rows: list[dict]) -> int:
    """Bir kunlik nusxani yozadi.

    Ustiga yozish (upsert) ataylab: kun davomida bir necha marta sinxronlash
    mumkin bo'lishi kerak. Ertalab hech kim skanerdan o'tmagan bo'ladi,
    kechqurun esa ro'yxat to'la — ikkinchi yurish birinchisining ustiga
    tushadi va takror qator qoldirmaydi.
    """
    if not rows:
        return 0

    stmt = pg_insert(NodavlatVisit).values(
        [{"id": uuid.uuid4(), "tenant_id": tenant_id, "date": on_date, **row} for row in rows]
    )
    await db.execute(
        stmt.on_conflict_do_update(
            constraint="uq_nodavlat_visit_child_date",
            set_={
                "external_group_id": stmt.excluded.external_group_id,
                "external_group_name": stmt.excluded.external_group_name,
                "pinfl": stmt.excluded.pinfl,
                "full_name": stmt.excluded.full_name,
                "status": stmt.excluded.status,
                "visit_time": stmt.excluded.visit_time,
                "spoofing": stmt.excluded.spoofing,
                "spoofed": stmt.excluded.spoofed,
                "dismissed_at": stmt.excluded.dismissed_at,
                "fetched_at": func.now(),
            },
        )
    )
    await db.flush()
    return len(rows)


async def list_visits(db: AsyncSession, *, tenant_id: uuid.UUID, on_date: date) -> list[NodavlatVisit]:
    result = await db.execute(
        select(NodavlatVisit)
        .where(NodavlatVisit.tenant_id == tenant_id, NodavlatVisit.date == on_date)
        .order_by(NodavlatVisit.full_name)
    )
    return list(result.scalars().all())


async def last_fetched_at(db: AsyncSession, *, tenant_id: uuid.UUID, on_date: date):
    result = await db.execute(
        select(func.max(NodavlatVisit.fetched_at)).where(
            NodavlatVisit.tenant_id == tenant_id, NodavlatVisit.date == on_date
        )
    )
    return result.scalar_one_or_none()
