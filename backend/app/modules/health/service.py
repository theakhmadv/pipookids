import uuid
from datetime import date, datetime
from zoneinfo import ZoneInfo

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.roles import Role
from app.modules.children.repository import get_child
from app.modules.health.models import HealthCheck
from app.modules.health.repository import list_health_checks, upsert_health_check
from app.modules.health.schemas import HealthCheckBulkMarkRequest, HealthCheckMarkRequest

TASHKENT_TZ = ZoneInfo("Asia/Tashkent")


class HealthCheckError(Exception):
    pass


def _fields(payload: HealthCheckMarkRequest | HealthCheckBulkMarkRequest) -> dict:
    """So'rovda AYNAN kelgan ustunlarni ajratadi.

    `exclude_unset` shart: `skin_status=None` yuborilmagan degani, "teri holatini
    o'chir" degani emas. Ikkalasi bir xil ko'rilsa, haroratni belgilash ertalabki
    teri belgisini yo'q qilardi.
    """
    return payload.model_dump(
        include={"skin_status", "temperature_status", "comment"}, exclude_unset=True
    )


def _check_permission(
    *, marked_by_role: str, on_date: date, comment: str | None
) -> None:
    """Kim, qachon va qanday shart bilan belgilay oladi.

    Qoidalar davomatnikini takrorlaydi va sabab ham o'sha: hamshira kun davomida
    ro'yxatni to'ldiradi, ya'ni unga bugundan boshqa kun kerak emas; o'tgan kunni
    tuzatish esa admin ishi va u nima uchun tuzatganini yozib qoldirishi kerak.
    """
    if marked_by_role == Role.TENANT_ADMIN.value:
        if not (comment and comment.strip()):
            raise HealthCheckError("Admin ko'rik yozuvini o'zgartirishda izoh kiritishi shart")
        return

    if marked_by_role == Role.NURSE.value and on_date != datetime.now(TASHKENT_TZ).date():
        raise HealthCheckError("Faqat bugungi kun uchun ko'rik belgilashingiz mumkin")


async def mark(
    db: AsyncSession,
    *,
    tenant_id: uuid.UUID,
    marked_by: uuid.UUID,
    marked_by_role: str,
    payload: HealthCheckMarkRequest,
) -> HealthCheck:
    child = await get_child(db, tenant_id=tenant_id, child_id=payload.child_id)
    if child is None:
        raise HealthCheckError("Bola topilmadi")

    _check_permission(marked_by_role=marked_by_role, on_date=payload.date, comment=payload.comment)

    record = await upsert_health_check(
        db,
        child_id=payload.child_id,
        on_date=payload.date,
        fields=_fields(payload),
        marked_by=marked_by,
    )
    await db.commit()
    return record


async def mark_many(
    db: AsyncSession,
    *,
    tenant_id: uuid.UUID,
    marked_by: uuid.UUID,
    marked_by_role: str,
    payload: HealthCheckBulkMarkRequest,
) -> list[HealthCheck]:
    """Bir nechta bolani bir yo'la belgilaydi — qoidalar `mark` bilan bir xil.

    Hammasi yoki hech biri: bitta bola tekshiruvdan o'tmasa commit umuman
    bo'lmaydi. "Hammasi sog'lom" tugmasi ro'yxatning yarmini belgilab
    qo'yishi mumkin emas — hamshira qaysi yarmi ekanini bilmasdi.
    """
    _check_permission(marked_by_role=marked_by_role, on_date=payload.date, comment=payload.comment)

    fields = _fields(payload)
    records: list[HealthCheck] = []
    # `dict.fromkeys` takrorlangan id'larni tashlaydi va tartibni saqlaydi.
    for child_id in dict.fromkeys(payload.child_ids):
        child = await get_child(db, tenant_id=tenant_id, child_id=child_id)
        if child is None:
            raise HealthCheckError("Bola topilmadi")

        records.append(
            await upsert_health_check(
                db, child_id=child_id, on_date=payload.date, fields=fields, marked_by=marked_by
            )
        )

    await db.commit()
    return records


async def get_history(
    db: AsyncSession,
    *,
    tenant_id: uuid.UUID,
    child_id: uuid.UUID | None,
    date_from: date | None,
    date_to: date | None,
) -> list[HealthCheck]:
    return await list_health_checks(
        db,
        tenant_id=tenant_id,
        child_ids=[child_id] if child_id is not None else None,
        date_from=date_from,
        date_to=date_to,
    )
