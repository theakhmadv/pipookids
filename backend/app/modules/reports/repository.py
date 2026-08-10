import uuid
from datetime import date
from decimal import Decimal

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.attendance.models import Attendance
from app.modules.children.models import Child, Group
from app.modules.health.models import HealthCheck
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
    group_id: uuid.UUID | None = None,
) -> list[tuple[uuid.UUID | None, str | None, int]]:
    """Oraliqdagi "kelgan" belgilari soni. Bir kunlik hisobotda bu o'sha kuni
    kelgan bolalar soniga teng; uzunroq davrda esa kelgan-kunlar yig'indisi.

    `group_id` — tarbiyachi uchun: u faqat o'z guruhini ko'radi."""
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
    )
    if group_id is not None:
        query = query.where(Child.group_id == group_id)
    result = await db.execute(query.group_by(Group.id, Group.name))
    return list(result.all())


async def attendance_absent_by_group(
    db: AsyncSession,
    *,
    tenant_id: uuid.UUID,
    date_from: date,
    date_to: date,
    absent_statuses: frozenset[str] | set[str],
    group_id: uuid.UUID | None = None,
) -> list[tuple[uuid.UUID | None, int]]:
    """"Kelmadi" belgilari soni — "sababli" ham shu yerda.

    Kelganlar bilan birga u davomat foizini beradi. Foizni faqat kelganlardan
    hisoblab bo'lmaydi: maxrajda nechta belgi qo'yilgani turishi kerak, aks
    holda belgilanmagan kunlar ko'rsatkichni jimgina pastga tortardi.

    Holatlar ro'yxati tashqaridan beriladi — u "kelgan" ro'yxati bilan bitta
    joyda, birga aniqlangan (`attendance.statuses`), va ikkisi ajralib
    qolsa foizning maxraji buzilardi."""
    query = (
        select(Group.id, func.count(Attendance.id))
        .select_from(Attendance)
        .join(Child, Child.id == Attendance.child_id)
        .outerjoin(Group, Group.id == Child.group_id)
        .where(
            Child.tenant_id == tenant_id,
            Attendance.date >= date_from,
            Attendance.date <= date_to,
            Attendance.status.in_(absent_statuses),
        )
    )
    if group_id is not None:
        query = query.where(Child.group_id == group_id)
    result = await db.execute(query.group_by(Group.id))
    return list(result.all())


async def health_stats_by_group(
    db: AsyncSession,
    *,
    tenant_id: uuid.UUID,
    date_from: date,
    date_to: date,
    group_id: uuid.UUID | None = None,
) -> list[tuple[uuid.UUID | None, str | None, int, int, int, int]]:
    """Ertalabki ko'rik ko'rsatkichlari: (guruh, nomi, to'liq, teri, isitma, kunlar).

    "To'liq" — ikkala ustun ham to'ldirilgan yozuv. Yarim to'ldirilgani
    sanalmaydi: bola kelgan, terisi ko'rilgan, harorati esa o'lchanmagan —
    bu tugallanmagan ish va uni bajarilgan deb ko'rsatish ko'rsatkichni
    yolg'on qilardi.

    `count(distinct date)` — oraliqda necha kun ko'rik o'tkazilgani. Uzun
    davrda "150 ta ko'rik" o'zi hech narsa aytmaydi: bu bir kunda ham,
    bir oyda ham bo'lishi mumkin."""
    query = (
        select(
            Group.id,
            Group.name,
            func.count(HealthCheck.id).filter(
                HealthCheck.skin_status.is_not(None), HealthCheck.temperature.is_not(None)
            ),
            func.count(HealthCheck.id).filter(HealthCheck.skin_status == "issue"),
            func.count(HealthCheck.id).filter(HealthCheck.temperature_status == "high"),
            func.count(func.distinct(HealthCheck.date)),
        )
        .select_from(HealthCheck)
        .join(Child, Child.id == HealthCheck.child_id)
        .outerjoin(Group, Group.id == Child.group_id)
        .where(Child.tenant_id == tenant_id, HealthCheck.date >= date_from, HealthCheck.date <= date_to)
    )
    if group_id is not None:
        query = query.where(Child.group_id == group_id)
    result = await db.execute(query.group_by(Group.id, Group.name))
    return list(result.all())


async def active_children_by_group(
    db: AsyncSession, *, tenant_id: uuid.UUID, group_id: uuid.UUID | None = None
) -> list[tuple[uuid.UUID | None, str | None, int]]:
    """Guruhdagi faol bolalar soni — "nechtasi qoldi" ni hisoblash uchun maxraj.

    Guruhsiz bolalar ham kiradi (`outerjoin`), aks holda ular ko'rikdan
    o'tkazilishi kerak bo'lgan ro'yxatdan jimgina tushib qolardi."""
    query = (
        select(Group.id, Group.name, func.count(Child.id))
        .select_from(Child)
        .outerjoin(Group, Group.id == Child.group_id)
        .where(Child.tenant_id == tenant_id, Child.is_active.is_(True))
    )
    if group_id is not None:
        query = query.where(Child.group_id == group_id)
    result = await db.execute(query.group_by(Group.id, Group.name))
    return list(result.all())


async def payments_by_group(
    db: AsyncSession, *, tenant_id: uuid.UUID, ms_from: int, ms_to: int, group_id: uuid.UUID | None = None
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
    )
    if group_id is not None:
        query = query.where(Child.group_id == group_id)
    result = await db.execute(query.group_by(Group.id, Group.name))
    return list(result.all())
