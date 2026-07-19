import uuid

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.deps import get_current_tenant_id, require_roles
from app.core.roles import Role
from app.modules.reports.schemas import AttendanceReportOut, FinanceReportOut
from app.modules.reports.service import ReportError, get_attendance_report, get_finance_report

router = APIRouter(prefix="/reports", tags=["reports"])


def _require_tenant(tenant_id: str | None) -> uuid.UUID:
    if tenant_id is None:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Tenant aniqlanmadi")
    return uuid.UUID(tenant_id)


@router.get(
    "/finance",
    response_model=FinanceReportOut,
    dependencies=[Depends(require_roles(Role.TENANT_ADMIN))],
)
async def finance_report_route(
    period: str = Query(pattern=r"^\d{4}-\d{2}$"),
    group_id: uuid.UUID | None = Query(default=None),
    tenant_id: str | None = Depends(get_current_tenant_id),
    db: AsyncSession = Depends(get_db),
) -> FinanceReportOut:
    return await get_finance_report(db, tenant_id=_require_tenant(tenant_id), period=period, group_id=group_id)


@router.get(
    "/attendance",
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
