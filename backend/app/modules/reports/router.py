import uuid
from datetime import date

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.deps import get_current_tenant_id, require_roles
from app.core.roles import Role
from app.modules.reports.schemas import AttendanceReportOut, TodaySummaryOut
from app.modules.reports.service import ReportError, get_attendance_report, get_period_summary
from app.modules.tenants.schemas import PlatformSummaryOut
from app.modules.tenants.service import get_platform_summary

router = APIRouter(prefix="/reports", tags=["reports"])


def _require_tenant(tenant_id: str | None) -> uuid.UUID:
    if tenant_id is None:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Tenant aniqlanmadi")
    return uuid.UUID(tenant_id)


@router.get(
    "/attendance",
    summary="Davomat hisoboti",
    response_model=AttendanceReportOut,
    dependencies=[Depends(require_roles(Role.TENANT_ADMIN))],
)
async def attendance_report_route(
    period: str = Query(pattern=r"^\d{4}-\d{2}$"),
    group_id: uuid.UUID | None = Query(default=None),
    tenant_id: str | None = Depends(get_current_tenant_id),
    db: AsyncSession = Depends(get_db),
) -> AttendanceReportOut:
    try:
        return await get_attendance_report(
            db, tenant_id=_require_tenant(tenant_id), period=period, group_id=group_id
        )
    except ReportError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc


@router.get(
    "/summary",
    summary="Davr bo'yicha xulosa",
    response_model=TodaySummaryOut,
    dependencies=[Depends(require_roles(Role.TENANT_ADMIN))],
)
async def period_summary_route(
    period: str = Query(default="day", pattern="^(day|week|month|year)$"),
    # Davr ichidagi istalgan kun — undan oraliqning chegaralari hisoblanadi.
    # Ko'rsatilmasa bugungi kun olinadi.
    on_date: date | None = Query(default=None),
    tenant_id: str | None = Depends(get_current_tenant_id),
    db: AsyncSession = Depends(get_db),
) -> TodaySummaryOut:
    try:
        return await get_period_summary(
            db, tenant_id=_require_tenant(tenant_id), period=period, anchor=on_date
        )
    except ReportError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc


@router.get(
    "/today",
    summary="Bugungi ko'rsatkichlar",
    response_model=TodaySummaryOut,
    dependencies=[Depends(require_roles(Role.TENANT_ADMIN))],
)
async def today_summary_route(
    tenant_id: str | None = Depends(get_current_tenant_id),
    db: AsyncSession = Depends(get_db),
) -> TodaySummaryOut:
    """Eski nom — /summary?period=day bilan bir xil. Deploy paytida ochiq turgan
    sahifa xato bermasligi uchun saqlanadi."""
    return await get_period_summary(db, tenant_id=_require_tenant(tenant_id), period="day")


@router.get(
    "/platform",
    summary="Platforma bo'yicha xulosa",
    response_model=PlatformSummaryOut,
    dependencies=[Depends(require_roles(Role.SUPER_ADMIN))],
)
async def platform_summary_route(db: AsyncSession = Depends(get_db)) -> PlatformSummaryOut:
    return await get_platform_summary(db)
