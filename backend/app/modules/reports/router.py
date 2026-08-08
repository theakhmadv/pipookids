import uuid
from datetime import date

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.deps import get_current_claims, get_current_tenant_id, require_roles
from app.core.roles import Role
from app.modules.children.repository import get_group_for_teacher
from app.modules.reports.schemas import AttendanceReportOut, HealthSummaryOut, TodaySummaryOut
from app.modules.reports.service import (
    ReportError,
    get_attendance_report,
    get_health_summary,
    get_period_summary,
)
from app.modules.tenants.schemas import PlatformSummaryOut
from app.modules.tenants.service import get_platform_summary

router = APIRouter(prefix="/reports", tags=["reports"])


def _require_tenant(tenant_id: str | None) -> uuid.UUID:
    if tenant_id is None:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Tenant aniqlanmadi")
    return uuid.UUID(tenant_id)


# Tarbiyachining hisoboti o'z guruhi bilan chegaralanadi. Guruh biriktirilmagan
# bo'lsa `NO_GROUP` qaytadi — bu `None` (cheklovsiz) dan farq qilishi SHART,
# aks holda guruhsiz tarbiyachi butun bog'chaning ko'rsatkichlarini ko'rardi.
NO_GROUP = uuid.UUID("00000000-0000-0000-0000-000000000000")


async def _group_filter_for(db: AsyncSession, claims: dict, tenant_id: uuid.UUID) -> uuid.UUID | None:
    if claims["role"] != Role.TEACHER.value:
        return None
    group = await get_group_for_teacher(db, tenant_id=tenant_id, teacher_id=uuid.UUID(claims["sub"]))
    return group.id if group is not None else NO_GROUP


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
    # Tarbiyachi ham ko'radi, lekin faqat o'z guruhini — cheklov servisda,
    # chunki u ma'lumot darajasida va rolga qarab bo'lmaydi.
    dependencies=[Depends(require_roles(Role.TENANT_ADMIN, Role.TEACHER))],
)
async def period_summary_route(
    period: str = Query(default="day", pattern="^(day|week|month|year)$"),
    # Davr ichidagi istalgan kun — undan oraliqning chegaralari hisoblanadi.
    # Ko'rsatilmasa bugungi kun olinadi.
    on_date: date | None = Query(default=None),
    claims: dict = Depends(get_current_claims),
    db: AsyncSession = Depends(get_db),
) -> TodaySummaryOut:
    tenant_id = _require_tenant(claims.get("tenant_id"))
    try:
        return await get_period_summary(
            db,
            tenant_id=tenant_id,
            period=period,
            anchor=on_date,
            group_id=await _group_filter_for(db, claims, tenant_id),
        )
    except ReportError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc


@router.get(
    "/health-summary",
    summary="Ertalabki ko'rik bo'yicha xulosa",
    response_model=HealthSummaryOut,
    dependencies=[Depends(require_roles(Role.TENANT_ADMIN, Role.NURSE, Role.TEACHER))],
)
async def health_summary_route(
    period: str = Query(default="day", pattern="^(day|week|month|year)$"),
    on_date: date | None = Query(default=None),
    claims: dict = Depends(get_current_claims),
    db: AsyncSession = Depends(get_db),
) -> HealthSummaryOut:
    tenant_id = _require_tenant(claims.get("tenant_id"))
    try:
        return await get_health_summary(
            db,
            tenant_id=tenant_id,
            period=period,
            anchor=on_date,
            group_id=await _group_filter_for(db, claims, tenant_id),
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
