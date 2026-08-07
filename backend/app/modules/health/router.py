import uuid
from datetime import date, timedelta

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.deps import get_current_claims, require_roles
from app.core.roles import Role
from app.modules.health.schemas import (
    HealthCheckBulkMarkRequest,
    HealthCheckMarkRequest,
    HealthCheckOut,
)
from app.modules.health.service import HealthCheckError, get_history_for_claims, mark, mark_many

# `/health` band — u monitoring uchun ishlatiladigan ochiq endpoint.
router = APIRouter(prefix="/health-checks", tags=["health"])


def _require_tenant(tenant_id: str | None) -> uuid.UUID:
    if tenant_id is None:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Tenant aniqlanmadi")
    return uuid.UUID(tenant_id)


@router.post(
    "",
    summary="Ertalabki ko'rikni belgilash",
    response_model=HealthCheckOut,
    dependencies=[Depends(require_roles(Role.TENANT_ADMIN, Role.NURSE))],
)
async def mark_health_check_route(
    payload: HealthCheckMarkRequest,
    claims: dict = Depends(get_current_claims),
    db: AsyncSession = Depends(get_db),
) -> HealthCheckOut:
    try:
        return await mark(
            db,
            tenant_id=_require_tenant(claims.get("tenant_id")),
            marked_by=uuid.UUID(claims["sub"]),
            marked_by_role=claims["role"],
            payload=payload,
        )
    except HealthCheckError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc


@router.post(
    "/bulk",
    summary="Bir nechta bolaga ko'rik belgilash",
    response_model=list[HealthCheckOut],
    dependencies=[Depends(require_roles(Role.TENANT_ADMIN, Role.NURSE))],
)
async def mark_health_check_bulk_route(
    payload: HealthCheckBulkMarkRequest,
    claims: dict = Depends(get_current_claims),
    db: AsyncSession = Depends(get_db),
) -> list[HealthCheckOut]:
    try:
        return await mark_many(
            db,
            tenant_id=_require_tenant(claims.get("tenant_id")),
            marked_by=uuid.UUID(claims["sub"]),
            marked_by_role=claims["role"],
            payload=payload,
        )
    except HealthCheckError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc


@router.get(
    "",
    summary="Ko'rik yozuvlari",
    response_model=list[HealthCheckOut],
    # Tarbiyachi ham o'qiy oladi, lekin faqat o'z guruhini — cheklov
    # servisda, chunki u ma'lumot darajasida va rolga qarab bo'lmaydi.
    dependencies=[Depends(require_roles(Role.TENANT_ADMIN, Role.NURSE, Role.TEACHER))],
)
async def list_health_checks_route(
    child_id: uuid.UUID | None = None,
    date_from: date | None = None,
    date_to: date | None = None,
    claims: dict = Depends(get_current_claims),
    db: AsyncSession = Depends(get_db),
) -> list[HealthCheckOut]:
    # Sana oralig'isiz so'rov butun tarixni qaytarardi — 150 bola uchun yiliga
    # ~37 000 qator. Ko'rsatilmagan bo'lsa, oxirgi bir oy bilan cheklaymiz
    # (davomat ro'yxatidagi kabi).
    if date_from is None and date_to is None:
        date_to = date.today()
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
    except HealthCheckError as exc:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=str(exc)) from exc
