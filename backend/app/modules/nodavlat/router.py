import uuid
from datetime import date

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Query, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.core.database import get_db
from app.core.deps import get_current_tenant_id, require_roles
from app.core.roles import Role
from app.modules.nodavlat.schemas import AttendanceDiffOut, SyncStartedOut
from app.modules.nodavlat.service import compare_day, run_sync_job, start_sync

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
    summary="Davlat tizimidan davomatni yangilashni boshlash",
    response_model=SyncStartedOut,
    status_code=status.HTTP_202_ACCEPTED,
    dependencies=[Depends(require_roles(Role.TENANT_ADMIN))],
)
async def sync_route(
    background_tasks: BackgroundTasks,
    on_date: date = Query(alias="date"),
    tenant_id: str | None = Depends(get_current_tenant_id),
) -> SyncStartedOut:
    """Ishni boshlaydi va darhol qaytadi — natijani kutmaydi.

    Bir kunni olish uchun davlat tizimiga bir nechta so'rov ketadi va qancha
    davom etishi bizga bog'liq emas. Brauzer 30 soniyada, nginx 60 da
    ulanishni uzadi: javobni kutadigan so'rov "vaqt tugadi" bilan qulardi,
    ish esa orqada muvaffaqiyatli tugagan bo'lardi.

    Natija `GET /nodavlat/attendance-diff` dagi `sync_state` orqali bilinadi.
    """
    _require_enabled()
    tenant = _require_tenant(tenant_id)

    started = await start_sync(tenant_id=tenant, on_date=on_date)
    if started:
        background_tasks.add_task(run_sync_job, tenant, on_date)

    return SyncStartedOut(date=on_date, started=started)
