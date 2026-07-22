import uuid
from calendar import monthrange
from datetime import date
from decimal import Decimal

from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.reports.repository import attendance_breakdown_by_group, finance_breakdown_by_status
from app.modules.reports.schemas import (
    AttendanceGroupBreakdown,
    AttendanceReportOut,
    FinanceReportOut,
    FinanceStatusBreakdown,
)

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


async def get_finance_report(
    db: AsyncSession, *, tenant_id: uuid.UUID, period: str, group_id: uuid.UUID | None = None
) -> FinanceReportOut:
    rows = await finance_breakdown_by_status(db, tenant_id=tenant_id, period=period, group_id=group_id)
    breakdown = [
        FinanceStatusBreakdown(status=status, count=count, total_amount=Decimal(total))
        for status, count, total in rows
    ]
    by_status = {b.status: b.total_amount for b in breakdown}
    total_paid = by_status.get("paid", Decimal(0))
    total_pending = by_status.get("pending", Decimal(0))
    total_pending_confirmation = by_status.get("pending_confirmation", Decimal(0))
    total_cancelled = by_status.get("cancelled", Decimal(0))

    return FinanceReportOut(
        period=period,
        breakdown=breakdown,
        total_invoiced=total_paid + total_pending + total_pending_confirmation + total_cancelled,
        total_paid=total_paid,
        total_pending=total_pending,
        total_pending_confirmation=total_pending_confirmation,
        total_cancelled=total_cancelled,
    )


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
