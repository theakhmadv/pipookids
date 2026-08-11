import uuid
from datetime import date
from decimal import Decimal

from sqlalchemy import Date, and_, cast, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.attendance.models import Attendance
from app.modules.children.models import Child, Group
from app.modules.health.models import HealthCheck
from app.modules.invoices.models import Invoice, Payment

# Bog'chalar O'zbekistonda — kun chegarasi ham shu yerda hisoblanadi.
TASHKENT = "Asia/Tashkent"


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


async def attendance_absent_days_by_group(
    db: AsyncSession,
    *,
    tenant_id: uuid.UUID,
    date_from: date,
    date_to: date,
    present_statuses: set[str],
    group_id: uuid.UUID | None = None,
) -> list[tuple[uuid.UUID | None, int]]:
    """Absent child-days over a period: a child on the roster with no "came" mark
    on a day the group recorded attendance.

    Counting the rows that say "absent" does not work. The attendance screen
    opens with the whole group reading "Kelmadi" and a tap moves one child over
    to "Keldi", so a child nobody touched leaves no row behind — those rows only
    appear when somebody switches a child back, and a month of them counted
    nearly nothing.

    Which days count is the whole difficulty. The calendar cannot answer it:
    weekends differ between kindergartens, holidays move, and a period that runs
    past today has days that have not happened. What the data does say is that
    somebody marked attendance that day, so those are the days the group is
    measured on, per group — a group whose teacher marked on five days is not
    judged against another's six.

    A child only counts from the day they were enrolled. Otherwise a child added
    today would arrive carrying absences for every day of the month before them,
    and the group's rate would drop for taking a new child in."""
    marked_days = (
        select(Child.group_id.label("group_id"), Attendance.date.label("date"))
        .select_from(Attendance)
        .join(Child, Child.id == Attendance.child_id)
        .where(Child.tenant_id == tenant_id, Attendance.date >= date_from, Attendance.date <= date_to)
    )
    if group_id is not None:
        marked_days = marked_days.where(Child.group_id == group_id)
    marked_days = marked_days.group_by(Child.group_id, Attendance.date).subquery()

    roster = (
        select(Child.id.label("child_id"), marked_days.c.group_id, marked_days.c.date)
        .select_from(marked_days)
        .join(
            Child,
            and_(
                Child.tenant_id == tenant_id,
                # Guruhsiz bolalar ham sanaladi, shuning uchun `IS NOT DISTINCT
                # FROM`: oddiy `=` NULL bilan solishtirganda hech qachon rost
                # bo'lmaydi va ular jimgina tushib qolardi.
                Child.group_id.is_not_distinct_from(marked_days.c.group_id),
                Child.is_active.is_(True),
                cast(func.timezone(TASHKENT, Child.created_at), Date) <= marked_days.c.date,
            ),
        )
        .subquery()
    )

    came = (
        select(Attendance.id)
        .where(
            Attendance.child_id == roster.c.child_id,
            Attendance.date == roster.c.date,
            Attendance.status.in_(present_statuses),
        )
        .exists()
    )

    query = (
        select(Group.id, func.count())
        .select_from(roster)
        .outerjoin(Group, Group.id == roster.c.group_id)
        .where(~came)
        .group_by(Group.id)
    )
    result = await db.execute(query)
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
    db: AsyncSession,
    *,
    tenant_id: uuid.UUID,
    group_id: uuid.UUID | None = None,
    enrolled_by: date | None = None,
) -> list[tuple[uuid.UUID | None, str | None, int]]:
    """Guruhdagi faol bolalar soni — "nechtasi qoldi" ni hisoblash uchun maxraj.

    Guruhsiz bolalar ham kiradi (`outerjoin`), aks holda ular ko'rikdan
    o'tkazilishi kerak bo'lgan ro'yxatdan jimgina tushib qolardi.

    `enrolled_by` — the roster as it stood on that day, for a report about a day
    that has passed. Without it a child enrolled this morning would be counted
    as missing from last Tuesday."""
    query = (
        select(Group.id, Group.name, func.count(Child.id))
        .select_from(Child)
        .outerjoin(Group, Group.id == Child.group_id)
        .where(Child.tenant_id == tenant_id, Child.is_active.is_(True))
    )
    if group_id is not None:
        query = query.where(Child.group_id == group_id)
    if enrolled_by is not None:
        query = query.where(cast(func.timezone(TASHKENT, Child.created_at), Date) <= enrolled_by)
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
