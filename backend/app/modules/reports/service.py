import uuid
from calendar import monthrange
from datetime import date, datetime, time, timedelta
from decimal import Decimal
from zoneinfo import ZoneInfo

from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.reports.repository import (
    attendance_breakdown_by_group,
    attendance_present_today_by_group,
    payments_today_by_group,
)
from app.modules.reports.schemas import (
    AttendanceGroupBreakdown,
    AttendanceReportOut,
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
    date_from, date_to = _period_to_range(period)
    rows = await attendance_breakdown_by_group(
        db, tenant_id=tenant_id, date_from=date_from, date_to=date_to, group_id=group_id
    )

    groups: dict[uuid.UUID | None, dict] = {}
    for group_id, group_name, status, count in rows:
        bucket = groups.setdefault(
            group_id, {"group_name": group_name or "Guruhsiz", "present_count": 0, "absent_count": 0}
        )
        if status in PRESENT_STATUSES:
            bucket["present_count"] += count
        elif status == "absent":
            bucket["absent_count"] += count

    breakdowns = []
    for group_id, data in groups.items():
        total_marks = data["present_count"] + data["absent_count"]
        present_rate = (data["present_count"] / total_marks * 100) if total_marks > 0 else 0.0
        breakdowns.append(
            AttendanceGroupBreakdown(
                group_id=group_id,
                group_name=data["group_name"],
                present_count=data["present_count"],
                absent_count=data["absent_count"],
                total_marks=total_marks,
                present_rate=round(present_rate, 1),
            )
        )
    breakdowns.sort(key=lambda b: b.group_name)

    return AttendanceReportOut(period=period, groups=breakdowns)


def _day_to_ms_range(day: date) -> tuple[int, int]:
    """Kunning boshlanish/tugash chegarasini Toshkent vaqtida hisoblab, epoch
    millisekundga o'tkazadi.

    Ilgari chegara UTC bo'yicha olinardi — O'zbekiston UTC+5 bo'lgani uchun bu
    "bugungi tushum" ni mahalliy vaqt bilan soat 05:00 da kesar, ertalab 00:00–05:00
    oralig'ida esa dashboard kechagi sanani ko'rsatardi.
    """
    start = datetime.combine(day, time.min, tzinfo=TASHKENT_TZ)
    end = start + timedelta(days=1)
    return int(start.timestamp() * 1000), int(end.timestamp() * 1000)


async def get_today_summary(db: AsyncSession, *, tenant_id: uuid.UUID) -> TodaySummaryOut:
    today = datetime.now(TASHKENT_TZ).date()
    ms_from, ms_to = _day_to_ms_range(today)

    attendance_rows = await attendance_present_today_by_group(
        db, tenant_id=tenant_id, day=today, present_statuses=PRESENT_STATUSES
    )
    payment_rows = await payments_today_by_group(db, tenant_id=tenant_id, ms_from=ms_from, ms_to=ms_to)

    groups: dict[uuid.UUID | None, dict] = {}

    def _bucket(group_id: uuid.UUID | None, group_name: str | None) -> dict:
        return groups.setdefault(
            group_id,
            {"group_name": group_name or "Guruhsiz", "present_count": 0, "payment_total": Decimal("0"), "payment_count": 0},
        )

    for group_id, group_name, count in attendance_rows:
        _bucket(group_id, group_name)["present_count"] += count

    for group_id, group_name, total, count in payment_rows:
        bucket = _bucket(group_id, group_name)
        bucket["payment_total"] += total or Decimal("0")
        bucket["payment_count"] += count

    items = [
        TodayGroupSummary(
            group_id=group_id,
            group_name=data["group_name"],
            present_count=data["present_count"],
            payment_total=data["payment_total"],
            payment_count=data["payment_count"],
        )
        for group_id, data in groups.items()
    ]
    items.sort(key=lambda g: g.group_name)

    return TodaySummaryOut(
        date=today,
        groups=items,
        total_present=sum(g.present_count for g in items),
        total_payment=sum((g.payment_total for g in items), Decimal("0")),
    )
