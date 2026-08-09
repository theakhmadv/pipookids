import uuid
from datetime import date

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.core.database import get_db
from app.core.deps import get_current_tenant_id, require_roles
from app.core.roles import Role
from app.modules.nodavlat.client import NodavlatError
from app.modules.nodavlat.schemas import AttendanceDiffOut, SyncResultOut
from app.modules.nodavlat.service import compare_day, sync_day

router = APIRouter(prefix="/nodavlat", tags=["nodavlat"])


def _require_tenant(tenant_id: str | None) -> uuid.UUID:
    if tenant_id is None:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Tenant aniqlanmadi")
    return uuid.UUID(tenant_id)


def _require_enabled() -> None:
    if not settings.nodavlat_enabled:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Davlat tizimi bilan bog'lanish sozlanmagan",
        )


@router.get(
    "/attendance-diff",
    summary="Davomatni davlat tizimi bilan solishtirish",
    response_model=AttendanceDiffOut,
    dependencies=[Depends(require_roles(Role.TENANT_ADMIN))],
)
async def attendance_diff_route(
    on_date: date = Query(alias="date"),
    tenant_id: str | None = Depends(get_current_tenant_id),
    db: AsyncSession = Depends(get_db),
) -> AttendanceDiffOut:
    """Saqlangan nusxa ustida ishlaydi — tashqi tizimga bormaydi.

    Yangilash alohida (`POST /nodavlat/sync`): hisobotni ochish har safar
    begona serverni kutish degani bo'lmasligi kerak, va o'tgan kunlarni
    ko'rish uchun u yerga borishning hojati ham yo'q.
    """
    return await compare_day(db, tenant_id=_require_tenant(tenant_id), on_date=on_date)


@router.post(
    "/sync",
    summary="Davlat tizimidan davomatni yangilash",
    response_model=SyncResultOut,
    dependencies=[Depends(require_roles(Role.TENANT_ADMIN))],
)
async def sync_route(
    on_date: date = Query(alias="date"),
    tenant_id: str | None = Depends(get_current_tenant_id),
    db: AsyncSession = Depends(get_db),
) -> SyncResultOut:
    _require_enabled()
    try:
        return await sync_day(db, tenant_id=_require_tenant(tenant_id), on_date=on_date)
    except NodavlatError as exc:
        # 502 — xato bizda emas, tashqi tizimda. Adminga buni aynan shunday
        # aytish kerak: aks holda u o'z sozlamasini qidirib vaqt yo'qotadi.
        raise HTTPException(status_code=status.HTTP_502_BAD_GATEWAY, detail=str(exc)) from exc
