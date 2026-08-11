import uuid
from calendar import monthrange
from datetime import date, datetime, time, timedelta
from decimal import Decimal
from zoneinfo import ZoneInfo

from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.reports.repository import (
    active_children_by_group,
    attendance_absent_days_by_group,
    attendance_present_by_group,
    health_stats_by_group,
    payments_by_group,
)
from app.modules.reports.schemas import (
    AttendanceGroupBreakdown,
    AttendanceReportOut,
    HealthGroupSummary,
    HealthSummaryOut,
    TodayGroupSummary,
    TodaySummaryOut,
)

TASHKENT_TZ = ZoneInfo("Asia/Tashkent")

PRESENT_STATUSES = {"present", "late", "excused"}


class ReportError(Exception):
    pass


def _period_to_range(period: str) -> tuple[date, date]:
    try:
        year, month = (int(part) for part in period.split("-"))
        start = date(year, month, 1)
        end = date(year, month, monthrange(year, month)[1])
    except (ValueError, IndexError) as exc:
        raise ReportError("Davr formati noto'g'ri (YYYY-MM kutilmoqda)") from exc
    return start, end


async def get_attendance_report(
    db: AsyncSession, *, tenant_id: uuid.UUID, period: str, group_id: uuid.UUID | None = None
) -> AttendanceReportOut:
    """Oylik davomat — guruhlarga bo'lib, kelgan va kelmagan kunlar bilan.

    Kelmaganlar `attendance_absent_days_by_group` bilan sanaladi: "kelmadi"
    belgilarini sanash oyning kattagina qismini ko'zdan qochirardi, chunki
    belgilanmagan bola bazada iz qoldirmaydi.
    """
    date_from, date_to = _period_to_range(period)
    present_rows = await attendance_present_by_group(
        db,
        tenant_id=tenant_id,
        date_from=date_from,
        date_to=date_to,
        present_statuses=PRESENT_STATUSES,
        group_id=group_id,
    )
    absent_rows = await attendance_absent_days_by_group(
        db,
        tenant_id=tenant_id,
        date_from=date_from,
        date_to=date_to,
        present_statuses=PRESENT_STATUSES,
        group_id=group_id,
    )

    groups: dict[uuid.UUID | None, dict] = {}

    def _bucket(row_group_id: uuid.UUID | None, group_name: str | None) -> dict:
        bucket = groups.setdefault(
            row_group_id, {"group_name": group_name or "Guruhsiz", "present_count": 0, "absent_count": 0}
        )
        if group_name:
            bucket["group_name"] = group_name
        return bucket

    for row_group_id, group_name, count in present_rows:
        _bucket(row_group_id, group_name)["present_count"] += count

    for row_group_id, count in absent_rows:
        # Nomi yo'q: "kelmagan kunlar" so'rovi faqat sanaydi.
        _bucket(row_group_id, None)["absent_count"] += count

    breakdowns = []
    for row_group_id, data in groups.items():
        total_days = data["present_count"] + data["absent_count"]
        present_rate = (data["present_count"] / total_days * 100) if total_days > 0 else 0.0
        breakdowns.append(
            AttendanceGroupBreakdown(
                group_id=row_group_id,
                group_name=data["group_name"],
                present_count=data["present_count"],
                absent_count=data["absent_count"],
                total_days=total_days,
                present_rate=round(present_rate, 1),
            )
        )
    breakdowns.sort(key=lambda b: b.group_name)

    return AttendanceReportOut(period=period, groups=breakdowns)


def _range_to_ms(date_from: date, date_to: date) -> tuple[int, int]:
    """Kun chegaralarini Toshkent vaqtida hisoblab, epoch millisekundga o'tkazadi.

    Ilgari chegara UTC bo'yicha olinardi — O'zbekiston UTC+5 bo'lgani uchun bu
    "bugungi tushum" ni mahalliy vaqt bilan soat 05:00 da kesar, ertalab 00:00–05:00
    oralig'ida esa dashboard kechagi sanani ko'rsatardi.
    """
    start = datetime.combine(date_from, time.min, tzinfo=TASHKENT_TZ)
    end = datetime.combine(date_to, time.min, tzinfo=TASHKENT_TZ) + timedelta(days=1)
    return int(start.timestamp() * 1000), int(end.timestamp() * 1000)


PERIODS = ("day", "week", "month", "year")


def resolve_period(period: str, anchor: date) -> tuple[date, date]:
    """Tanlangan davr va undagi biror sana bo'yicha oraliqning chegaralarini beradi.

    Hafta dushanbadan yakshanbagacha — O'zbekistonda ish haftasi shunday hisoblanadi.
    """
    if period == "day":
        return anchor, anchor
    if period == "week":
        start = anchor - timedelta(days=anchor.weekday())
        return start, start + timedelta(days=6)
    if period == "month":
        start = anchor.replace(day=1)
        return start, anchor.replace(day=monthrange(anchor.year, anchor.month)[1])
    if period == "year":
        return date(anchor.year, 1, 1), date(anchor.year, 12, 31)
    raise ReportError("Davr noto'g'ri (day, week, month yoki year kutilmoqda)")


def _apply_single_day_absent(groups: dict[uuid.UUID | None, dict]) -> None:
    """For one day, "absent" means every child on the roster who was not marked present.

    The attendance screen already works this way: it opens with the whole group
    reading "Kelmadi" and a tap moves one child over to "Keldi". A child nobody
    touched has no row in the table at all, so counting the rows that say
    "absent" answered a different question — how many times somebody switched a
    child back — and left the dashboard sitting at zero absentees next to
    fifteen arrivals. The roster minus the arrivals is the number the screen
    shows, and the two now agree.

    A day is counted whether or not anybody marked anything: it is the day in
    front of you, and a morning where nothing has been marked yet is a morning
    where nobody has arrived — which is what the attendance screen says too. A
    longer period cannot assume that (see `attendance_absent_days_by_group`):
    there it would turn every weekend and holiday into a day of absences.
    """
    for data in groups.values():
        data["absent_count"] = max(data["active_children"] - data["present_count"], 0)


async def get_period_summary(
    db: AsyncSession,
    *,
    tenant_id: uuid.UUID,
    period: str = "day",
    anchor: date | None = None,
    group_id: uuid.UUID | None = None,
) -> TodaySummaryOut:
    """Davomat va tushum — davr bo'yicha, guruhlarga bo'lib.

    `group_id` berilsa faqat o'sha guruh qoladi: tarbiyachi shu yo'l bilan
    o'z guruhining ko'rsatkichlarini ko'radi va boshqasi unga ko'rinmaydi.
    """
    today = datetime.now(TASHKENT_TZ).date()
    date_from, date_to = resolve_period(period, anchor or today)
    ms_from, ms_to = _range_to_ms(date_from, date_to)

    # A single day is counted against the roster, always. A longer period is
    # counted against the days somebody actually recorded attendance on — the
    # calendar cannot tell which days the kindergarten worked.
    is_single_day = date_from == date_to

    attendance_rows = await attendance_present_by_group(
        db,
        tenant_id=tenant_id,
        date_from=date_from,
        date_to=date_to,
        present_statuses=PRESENT_STATUSES,
        group_id=group_id,
    )
    payment_rows = await payments_by_group(
        db, tenant_id=tenant_id, ms_from=ms_from, ms_to=ms_to, group_id=group_id
    )
    children_rows = (
        await active_children_by_group(
            db, tenant_id=tenant_id, group_id=group_id, enrolled_by=date_from
        )
        if is_single_day
        else []
    )
    absent_rows = (
        []
        if is_single_day
        else await attendance_absent_days_by_group(
            db,
            tenant_id=tenant_id,
            date_from=date_from,
            date_to=date_to,
            present_statuses=PRESENT_STATUSES,
            group_id=group_id,
        )
    )

    groups: dict[uuid.UUID | None, dict] = {}

    def _bucket(group_id: uuid.UUID | None, group_name: str | None) -> dict:
        bucket = groups.setdefault(
            group_id,
            {
                "group_name": group_name or "Guruhsiz",
                "present_count": 0,
                "absent_count": 0,
                "active_children": 0,
                "payment_total": Decimal("0"),
                "payment_count": 0,
            },
        )
        # Whichever query gets here first may not know the name — the "absent"
        # one never does. A group named by a later query keeps that name
        # instead of staying "Guruhsiz".
        if group_name:
            bucket["group_name"] = group_name
        return bucket

    for row_group_id, group_name, count in attendance_rows:
        _bucket(row_group_id, group_name)["present_count"] += count

    for row_group_id, count in absent_rows:
        # Nomi yo'q: "kelmagan kunlar" so'rovi faqat sanaydi. Guruh boshqa
        # so'rovlardan allaqachon tanilgan bo'lsa nomi o'sha yerdan qoladi.
        _bucket(row_group_id, None)["absent_count"] += count

    for row_group_id, group_name, count in children_rows:
        _bucket(row_group_id, group_name)["active_children"] += count

    for row_group_id, group_name, total, count in payment_rows:
        bucket = _bucket(row_group_id, group_name)
        bucket["payment_total"] += total or Decimal("0")
        bucket["payment_count"] += count

    if is_single_day:
        _apply_single_day_absent(groups)

    items = [
        TodayGroupSummary(
            group_id=row_group_id,
            group_name=data["group_name"],
            present_count=data["present_count"],
            absent_count=data["absent_count"],
            payment_total=data["payment_total"],
            payment_count=data["payment_count"],
        )
        for row_group_id, data in groups.items()
    ]
    items.sort(key=lambda g: g.group_name)

    return TodaySummaryOut(
        date=date_from,
        period=period,
        date_from=date_from,
        date_to=date_to,
        groups=items,
        total_present=sum(g.present_count for g in items),
        total_absent=sum(g.absent_count for g in items),
        total_payment=sum((g.payment_total for g in items), Decimal("0")),
    )


async def get_health_summary(
    db: AsyncSession,
    *,
    tenant_id: uuid.UUID,
    period: str = "day",
    anchor: date | None = None,
    group_id: uuid.UUID | None = None,
) -> HealthSummaryOut:
    """Ertalabki ko'rik ko'rsatkichlari — hamshira va tarbiyachi dashboardi uchun.

    Faol bolalar soni alohida so'raladi va yozuvlar bilan qo'shiladi: ko'rikdan
    o'tmagan guruh yozuvlar jadvalida umuman ko'rinmaydi, lekin dashboardda
    aynan o'sha guruh ko'rinishi kerak — "0/23" degan qator "qator yo'q" dan
    ancha ko'proq narsa aytadi.
    """
    today = datetime.now(TASHKENT_TZ).date()
    date_from, date_to = resolve_period(period, anchor or today)

    stat_rows = await health_stats_by_group(
        db, tenant_id=tenant_id, date_from=date_from, date_to=date_to, group_id=group_id
    )
    children_rows = await active_children_by_group(db, tenant_id=tenant_id, group_id=group_id)

    groups: dict[uuid.UUID | None, dict] = {}

    def _bucket(row_group_id: uuid.UUID | None, group_name: str | None) -> dict:
        bucket = groups.setdefault(
            row_group_id,
            {
                "group_name": group_name or "Guruhsiz",
                "checked": 0,
                "skin_issues": 0,
                "fever": 0,
                "active_children": 0,
            },
        )
        if group_name:
            bucket["group_name"] = group_name
        return bucket

    days_with_checks = 0
    for row_group_id, group_name, checked, skin_issues, fever, days in stat_rows:
        bucket = _bucket(row_group_id, group_name)
        bucket["checked"] += checked
        bucket["skin_issues"] += skin_issues
        bucket["fever"] += fever
        # Guruhlar bo'yicha kunlar bir-birini takrorlaydi, shuning uchun eng
        # kattasi olinadi — yig'indi bir kunni bir necha marta sanardi.
        days_with_checks = max(days_with_checks, days)

    for row_group_id, group_name, count in children_rows:
        _bucket(row_group_id, group_name)["active_children"] += count

    items = [
        HealthGroupSummary(
            group_id=row_group_id,
            group_name=data["group_name"],
            checked=data["checked"],
            skin_issues=data["skin_issues"],
            fever=data["fever"],
            active_children=data["active_children"],
        )
        for row_group_id, data in groups.items()
    ]
    items.sort(key=lambda g: g.group_name)

    return HealthSummaryOut(
        period=period,
        date_from=date_from,
        date_to=date_to,
        groups=items,
        total_checked=sum(g.checked for g in items),
        total_skin_issues=sum(g.skin_issues for g in items),
        total_fever=sum(g.fever for g in items),
        total_active_children=sum(g.active_children for g in items),
        days_with_checks=days_with_checks,
    )
