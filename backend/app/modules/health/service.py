import uuid
from datetime import date, datetime
from zoneinfo import ZoneInfo

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.roles import Role
from app.modules.attendance.repository import list_attendance
from app.modules.children.repository import get_child, get_group_for_teacher, list_children
from app.modules.health.models import HealthCheck
from app.modules.health.repository import list_health_checks, upsert_health_check
from app.modules.health.schemas import (
    HealthCheckBulkMarkRequest,
    HealthCheckClearRequest,
    HealthCheckMarkRequest,
    PresentChildrenOut,
    temperature_status_for,
)

TASHKENT_TZ = ZoneInfo("Asia/Tashkent")


class HealthCheckError(Exception):
    pass


def _fields(payload: HealthCheckMarkRequest | HealthCheckBulkMarkRequest) -> dict:
    """So'rovda AYNAN kelgan ustunlarni ajratadi.

    `exclude_unset` shart: `skin_status=None` yuborilmagan degani, "teri holatini
    o'chir" degani emas. Ikkalasi bir xil ko'rilsa, haroratni belgilash ertalabki
    teri belgisini yo'q qilardi.

    Harorat kelgan bo'lsa, uning holati SHU YERDA hisoblanadi — mijoz uni
    yubormaydi, ya'ni son bilan holat bir-biriga zid bo'lib qololmaydi.
    """
    fields = payload.model_dump(include={"skin_status", "temperature", "comment"}, exclude_unset=True)
    if fields.get("temperature") is not None:
        fields["temperature_status"] = temperature_status_for(fields["temperature"])
    return fields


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


async def clear(
    db: AsyncSession,
    *,
    tenant_id: uuid.UUID,
    marked_by: uuid.UUID,
    marked_by_role: str,
    payload: HealthCheckClearRequest,
) -> HealthCheck | None:
    """Kunlik ko'rik yozuvini bo'shatadi — qator o'chirilmaydi.

    Teri va harorat `NULL` ga qaytadi, ya'ni ekranda "tekshirilmagan" bo'lib
    ko'rinadi va statistikada "o'tdi" deb sanalmaydi — natija o'chirish bilan
    bir xil.

    Qator esa qoladi, chunki unda kim va qachon tekshirgani hamda adminning
    izohi turadi. Yozuvni butunlay o'chirish bu izni ham o'chirardi: tibbiy
    yozuvda "kimdir nimadir qo'ygan, keyin kimdir olib tashlagan" degan
    savol javobsiz qolmasligi kerak.

    Yozuv umuman bo'lmasa hech narsa qilinmaydi — bo'sh yozuv yaratishning
    ma'nosi yo'q.
    """
    child = await get_child(db, tenant_id=tenant_id, child_id=payload.child_id)
    if child is None:
        raise HealthCheckError("Bola topilmadi")

    _check_permission(marked_by_role=marked_by_role, on_date=payload.date, comment=payload.comment)

    existing = await list_health_checks(
        db,
        tenant_id=tenant_id,
        child_ids=[payload.child_id],
        date_from=payload.date,
        date_to=payload.date,
    )
    if not existing:
        return None

    record = await upsert_health_check(
        db,
        child_id=payload.child_id,
        on_date=payload.date,
        fields={
            "skin_status": None,
            "temperature": None,
            "temperature_status": None,
            "comment": payload.comment,
        },
        marked_by=marked_by,
    )
    await db.commit()
    return record


async def get_history_for_claims(
    db: AsyncSession,
    *,
    tenant_id: uuid.UUID,
    role: str,
    user_id: uuid.UUID,
    child_id: uuid.UUID | None,
    date_from: date | None,
    date_to: date | None,
) -> list[HealthCheck]:
    """Ko'rik yozuvlari — so'ragan odam ko'rishga haqli bo'lganlari.

    Tarbiyachi o'z guruhi bilan cheklanadi: bolaning ertalab kasal ekani unga
    kun davomida kerak bo'ladi (kim bilan ehtiyot bo'lish, kimni ota-onasiga
    aytish), lekin bu boshqa guruhning bolasiga tegishli emas.

    Admin va hamshira butun bog'chani ko'radi — cheklov `child_ids=None`.
    """
    child_ids: list[uuid.UUID] | None
    if role == Role.TEACHER.value:
        teacher_group = await get_group_for_teacher(db, tenant_id=tenant_id, teacher_id=user_id)
        if teacher_group is None:
            # Guruhsiz tarbiyachi — ko'rsatadigan narsa yo'q. Bu xato emas:
            # yangi qo'shilgan xodim guruh biriktirilgunicha shu holatda turadi.
            child_ids = []
        else:
            own_children = await list_children(db, tenant_id=tenant_id, group_id=teacher_group.id)
            own_child_ids = {child.id for child in own_children}
            if child_id is not None:
                if child_id not in own_child_ids:
                    raise HealthCheckError("Bu bola sizga tegishli emas")
                child_ids = [child_id]
            else:
                child_ids = list(own_child_ids)
    else:
        child_ids = [child_id] if child_id is not None else None

    return await list_health_checks(
        db, tenant_id=tenant_id, child_ids=child_ids, date_from=date_from, date_to=date_to
    )


# Ertalabki ko'rik bog'chaga KELGAN bolaga o'tkaziladi. "Kech qoldi" ham
# kelgan: bola binoda, faqat kech kirdi. "Sababli" esa kelmagan — sabab bor,
# lekin ko'rikdan o'tkazadigan bola yo'q.
_PRESENT_STATUSES = frozenset({"present", "late"})


async def list_present_children(
    db: AsyncSession, *, tenant_id: uuid.UUID, on_date: date
) -> PresentChildrenOut:
    """O'sha kuni kelgan bolalar — ertalabki ko'rik ro'yxatini qisqartirish uchun.

    Bu hamshiraga davomat bo'limini ochmaydi: u faqat "bugun kim binoda"
    degan javobni oladi, holatlarni ham, kimning belgilaganini ham ko'rmaydi.
    Uning ishi uchun shuncha yetarli, ortiqchasi esa keraksiz.
    """
    records = await list_attendance(db, tenant_id=tenant_id, date_from=on_date, date_to=on_date)
    return PresentChildrenOut(
        date=on_date,
        child_ids=[r.child_id for r in records if r.status in _PRESENT_STATUSES],
        marked_total=len(records),
    )
