import uuid
from datetime import date, timedelta

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.dates import today
from app.core.deps import get_current_claims, get_current_tenant_id, require_roles
from app.core.roles import Role
from app.modules.health.schemas import (
    HealthCheckBulkMarkRequest,
    HealthCheckClearRequest,
    HealthCheckMarkRequest,
    HealthCheckOut,
    PresentChildrenOut,
)
from app.modules.health.service import (
    HealthCheckError,
    clear,
    get_history_for_claims,
    list_present_children,
    mark,
    mark_many,
)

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
    #
    # Tashkent's date, not the server's — see the same window in the
    # attendance router.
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
    except HealthCheckError as exc:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=str(exc)) from exc


@router.get(
    "/present",
    summary="O'sha kuni kelgan bolalar",
    response_model=PresentChildrenOut,
    dependencies=[Depends(require_roles(Role.TENANT_ADMIN, Role.NURSE, Role.TEACHER))],
)
async def list_present_children_route(
    on_date: date = Query(alias="date"),
    tenant_id: str | None = Depends(get_current_tenant_id),
    db: AsyncSession = Depends(get_db),
) -> PresentChildrenOut:
    """Ko'rik ro'yxatini kelganlar bilan cheklash uchun.

    Ataylab `/attendance` da emas: u hamshiraga yopiq va shunday qolishi
    kerak — davomat uning ishi emas. Bu yerda esa faqat bola identifikatorlari
    qaytadi, davomatning o'zi emas.
    """
    return await list_present_children(db, tenant_id=_require_tenant(tenant_id), on_date=on_date)


@router.post(
    "/clear",
    summary="Kunlik ko'rik yozuvini bekor qilish",
    response_model=HealthCheckOut | None,
    dependencies=[Depends(require_roles(Role.TENANT_ADMIN, Role.NURSE))],
)
async def clear_health_check_route(
    payload: HealthCheckClearRequest,
    claims: dict = Depends(get_current_claims),
    db: AsyncSession = Depends(get_db),
) -> HealthCheckOut | None:
    """Adashib qo'yilgan teri yoki haroratni olib tashlaydi.

    `DELETE` emas, chunki qator o'chirilmaydi — faqat bo'shatiladi. Qoidalar
    belgilashnikiga teng: hamshira faqat bugungi kunni, admin istalgan kunni,
    lekin izoh bilan.
    """
    try:
        return await clear(
            db,
            tenant_id=_require_tenant(claims.get("tenant_id")),
            marked_by=uuid.UUID(claims["sub"]),
            marked_by_role=claims["role"],
            payload=payload,
        )
    except HealthCheckError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc
