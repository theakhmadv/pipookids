import uuid
from datetime import date, timedelta

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.dates import today
from app.core.deps import get_current_claims, get_current_tenant_id, require_roles
from app.core.roles import Role
from app.modules.attendance.schemas import (
    AttendanceBulkMarkRequest,
    AttendanceMarkRequest,
    AttendanceOut,
    AttendanceSummaryOut,
)
from app.modules.attendance.service import (
    AttendanceError,
    get_history_for_claims,
    get_summary,
    mark,
    mark_many,
)

router = APIRouter(prefix="/attendance", tags=["attendance"])


def _require_tenant(tenant_id: str | None) -> uuid.UUID:
    if tenant_id is None:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Tenant aniqlanmadi")
    return uuid.UUID(tenant_id)


@router.post(
    "",
    summary="Davomat belgilash",
    response_model=AttendanceOut,
    dependencies=[Depends(require_roles(Role.TENANT_ADMIN, Role.TEACHER))],
)
async def mark_attendance_route(
    payload: AttendanceMarkRequest,
    claims: dict = Depends(get_current_claims),
    db: AsyncSession = Depends(get_db),
) -> AttendanceOut:
    try:
        return await mark(
            db,
            tenant_id=_require_tenant(claims.get("tenant_id")),
            marked_by=uuid.UUID(claims["sub"]),
            marked_by_role=claims["role"],
            payload=payload,
        )
    except AttendanceError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc


@router.post(
    "/bulk",
    summary="Bir nechta bolaga davomat belgilash",
    response_model=list[AttendanceOut],
    dependencies=[Depends(require_roles(Role.TENANT_ADMIN, Role.TEACHER))],
)
async def mark_attendance_bulk_route(
    payload: AttendanceBulkMarkRequest,
    claims: dict = Depends(get_current_claims),
    db: AsyncSession = Depends(get_db),
) -> list[AttendanceOut]:
    try:
        return await mark_many(
            db,
            tenant_id=_require_tenant(claims.get("tenant_id")),
            marked_by=uuid.UUID(claims["sub"]),
            marked_by_role=claims["role"],
            payload=payload,
        )
    except AttendanceError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc


@router.get(
    "",
    summary="Davomat yozuvlari",
    response_model=list[AttendanceOut],
    dependencies=[Depends(require_roles(Role.TENANT_ADMIN, Role.TEACHER, Role.PARENT))],
)
async def list_attendance_route(
    child_id: uuid.UUID | None = None,
    date_from: date | None = None,
    date_to: date | None = None,
    claims: dict = Depends(get_current_claims),
    db: AsyncSession = Depends(get_db),
) -> list[AttendanceOut]:
    # Sana oralig'isiz so'rov butun tarixni qaytarardi — 150 bola uchun yiliga
    # ~37 000 qator. Ko'rsatilmagan bo'lsa, oxirgi bir oy bilan cheklaymiz.
    #
    # The window ends on the Tashkent date, not the server's. `date.today()`
    # used to stand here, and on a UTC server it reports yesterday until 05:00
    # local — so between midnight and five in the morning the marks made that
    # day fell outside the default window and the screen came up empty.
    if date_from is None and date_to is None:
        date_to = today()
        date_from = date_to - timedelta(days=31)

    try:
        return await get_history_for_claims(
            db,
            tenant_id=_require_tenant(claims.get("tenant_id")),
            role=claims["role"],
            user_id=uuid.UUID(claims["sub"]),
            child_id=child_id,
            date_from=date_from,
            date_to=date_to,
        )
    except AttendanceError as exc:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=str(exc)) from exc


@router.get(
    "/summary",
    summary="Kun bo'yicha davomat xulosasi",
    response_model=AttendanceSummaryOut,
    dependencies=[Depends(require_roles(Role.TENANT_ADMIN))],
)
async def summary_route(
    on_date: date,
    group_id: uuid.UUID | None = None,
    tenant_id: str | None = Depends(get_current_tenant_id),
    db: AsyncSession = Depends(get_db),
) -> AttendanceSummaryOut:
    return await get_summary(db, tenant_id=_require_tenant(tenant_id), on_date=on_date, group_id=group_id)
