"""Davlat tizimidagi davomatni bizniki bilan solishtirish."""

import logging
import uuid
from collections import Counter
from dataclasses import asdict
from datetime import date

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.core.database import async_session_maker
from app.core.redis import redis_client
from app.modules.attendance.repository import list_attendance
from app.modules.children.models import Child
from app.modules.children.repository import list_children, list_groups
from app.modules.nodavlat import repository
from app.modules.nodavlat.client import (
    ABSENT,
    IN_BUILDING,
    PRESENT,
    REJECTED,
    REVIEW,
    NodavlatError,
    fetch_day,
)
from app.modules.nodavlat.models import NodavlatVisit
from app.modules.nodavlat.schemas import AttendanceDiffOut, AttendanceDiffRow, SyncResultOut
from app.modules.tenants.repository import list_tenants

logger = logging.getLogger("pipookids.nodavlat")

# Ikki tomonning holatlari boshqa-boshqa, lekin savol bitta: bola o'sha kuni
# bog'chada bo'ldimi.
#
# Bizda "kech qoldi" — bo'lgan: bola binoda, faqat kech kirdi. "Sababli" esa
# bo'lmagan: sabab bor, lekin bola yo'q. Skaner ham aynan shuni ko'radi — u
# sababni bilmaydi.
_LOCAL_IN_BUILDING = frozenset({"present", "late"})


def _local_came(status: str | None) -> bool:
    return status in _LOCAL_IN_BUILDING


def _remote_came(status: str) -> bool:
    return status in IN_BUILDING


async def sync_day(db: AsyncSession, *, tenant_id: uuid.UUID, on_date: date) -> SyncResultOut:
    """Bir kunlik davomatni davlat tizimidan olib, nusxasini saqlaydi."""
    visits = await fetch_day(on_date)
    rows = [asdict(visit) for visit in visits]
    fetched = await repository.upsert_visits(db, tenant_id=tenant_id, on_date=on_date, rows=rows)
    await db.commit()
    return SyncResultOut(date=on_date, fetched=fetched)


def _local_status_map(records) -> dict[uuid.UUID, str]:
    return {record.child_id: record.status for record in records}


def _compare_row(
    child: Child,
    local_status: str | None,
    visit: NodavlatVisit | None,
    local_group: str | None,
) -> AttendanceDiffRow | None:
    """Bitta bolaning ikki tizimdagi holatini solishtiradi.

    Mos kelsa `None` qaytaradi — hisobotga faqat farqlar tushadi. 200 bolali
    bog'chada kuniga 200 qator chiqarish hisobotni o'qib bo'lmas qilardi; ish
    esa aynan mos kelmaganlarni ko'rib chiqish.
    """
    full_name = f"{child.last_name} {child.first_name}".strip()

    if child.pinfl is None:
        return AttendanceDiffRow(
            kind="no_pinfl",
            child_id=child.id,
            pinfl=None,
            full_name=full_name,
            local_status=local_status,
            remote_status=None,
            local_group=local_group,
            remote_group=None,
            visit_time=None,
            dismissed_at=None,
        )

    if visit is None:
        return AttendanceDiffRow(
            kind="missing_remote",
            child_id=child.id,
            pinfl=child.pinfl,
            full_name=full_name,
            local_status=local_status,
            remote_status=None,
            local_group=local_group,
            remote_group=None,
            visit_time=None,
            dismissed_at=None,
        )

    # Chiqarilgan bola u yerda har doim "kelmagan" bo'lib turadi. Buni holat
    # farqi deb ko'rsatish noto'g'ri bo'lardi — sabab davomatda emas, bola
    # ro'yxatdan chiqarilganida.
    if visit.dismissed_at is not None:
        return AttendanceDiffRow(
            kind="dismissed",
            child_id=child.id,
            pinfl=child.pinfl,
            full_name=full_name,
            local_status=local_status,
            remote_status=visit.status,
            local_group=local_group,
            remote_group=visit.external_group_name,
            visit_time=visit.visit_time,
            dismissed_at=visit.dismissed_at,
        )

    if local_status is None:
        return AttendanceDiffRow(
            kind="not_marked",
            child_id=child.id,
            pinfl=child.pinfl,
            full_name=full_name,
            local_status=None,
            remote_status=visit.status,
            local_group=local_group,
            remote_group=visit.external_group_name,
            visit_time=visit.visit_time,
            dismissed_at=None,
        )

    if _local_came(local_status) == _remote_came(visit.status):
        return None

    return AttendanceDiffRow(
        kind="status_mismatch",
        child_id=child.id,
        pinfl=child.pinfl,
        full_name=full_name,
        local_status=local_status,
        remote_status=visit.status,
        local_group=local_group,
        remote_group=visit.external_group_name,
        visit_time=visit.visit_time,
        dismissed_at=None,
    )


async def compare_day(db: AsyncSession, *, tenant_id: uuid.UUID, on_date: date) -> AttendanceDiffOut:
    """Bir kunlik davomatni solishtiradi va faqat farqlarni qaytaradi.

    Solishtirish PINFL bo'yicha boradi, ism bo'yicha emas. Ism ikki tizimda
    turlicha yozilgan bo'ladi ("O`G`LI", "OGLI", qisqartma) va unga tayanish
    ertami-kech noto'g'ri juftlik berardi. PINFL esa bitta.
    """
    children = await list_children(db, tenant_id=tenant_id, is_active=True)
    group_names = {group.id: group.name for group in await list_groups(db, tenant_id=tenant_id)}
    records = await list_attendance(
        db, tenant_id=tenant_id, date_from=on_date, date_to=on_date
    )
    visits = await repository.list_visits(db, tenant_id=tenant_id, on_date=on_date)

    local_status_by_child = _local_status_map(records)
    visit_by_pinfl = {visit.pinfl: visit for visit in visits if visit.pinfl}

    rows: list[AttendanceDiffRow] = []
    compared = 0
    matched = 0
    seen_pinfls: set[str] = set()

    for child in children:
        visit = visit_by_pinfl.get(child.pinfl) if child.pinfl else None
        if visit is not None:
            seen_pinfls.add(child.pinfl)
            compared += 1

        row = _compare_row(
            child,
            local_status_by_child.get(child.id),
            visit,
            group_names.get(child.group_id) if child.group_id else None,
        )
        if row is None:
            matched += 1
        else:
            rows.append(row)

    # Davlat tizimida bor, bizda esa yo'q bolalar. Bu odatda ro'yxat
    # yangilanmaganini bildiradi: bola bog'chaga qabul qilingan, lekin bu
    # yerga kiritilmagan — va u to'lov hisobiga ham tushmayapti.
    for visit in visits:
        if visit.pinfl is None or visit.pinfl in seen_pinfls:
            continue
        rows.append(
            AttendanceDiffRow(
                kind="unknown_child",
                child_id=None,
                pinfl=visit.pinfl,
                full_name=visit.full_name,
                local_status=None,
                remote_status=visit.status,
                local_group=None,
                remote_group=visit.external_group_name,
                visit_time=visit.visit_time,
                dismissed_at=visit.dismissed_at,
            )
        )

    # Kunlik yakun farqlar ro'yxatidan alohida sanaladi — u "kim mos
    # kelmadi" degan savolga emas, "bugun nechta bola keldi" degan savolga
    # javob beradi va ro'yxat bo'sh bo'lganda ham ko'rinib turishi kerak.
    remote_counts = Counter(visit.status for visit in visits)
    local_present = sum(
        1 for child in children if _local_came(local_status_by_child.get(child.id))
    )

    state, error = await get_sync_state(tenant_id=tenant_id, on_date=on_date)
    return AttendanceDiffOut(
        date=on_date,
        remote_present=remote_counts[PRESENT],
        remote_review=remote_counts[REVIEW],
        remote_rejected=remote_counts[REJECTED],
        remote_absent=remote_counts[ABSENT],
        remote_came=remote_counts[PRESENT] + remote_counts[REVIEW],
        remote_total=len(visits),
        local_present=local_present,
        local_total=len(children),
        compared=compared,
        matched=matched,
        rows=rows,
        synced_at=await repository.last_fetched_at(db, tenant_id=tenant_id, on_date=on_date),
        sync_state=state,
        sync_error=error,
    )


# Sinxronlash fonda ketadi va uning holati Redis'da turadi.
#
# Sabab — vaqt. Bir kunni olish uchun davlat tizimiga login, guruhlar ro'yxati
# va har guruhga bittadan so'rov ketadi; qancha davom etishi bizga bog'liq
# emas. Brauzer 30 soniyada, nginx esa 60 da ulanishni uzadi — ya'ni javobni
# kutib turadigan so'rov ertami-kech "vaqt tugadi" bilan qulaydi, ish esa
# orqada muvaffaqiyatli tugagan bo'ladi. Foydalanuvchi xato ko'radi, aslida
# hammasi joyida — eng chalkash holat.
#
# Shuning uchun so'rov ishni BOSHLAYDI va darhol qaytadi, sahifa esa holatni
# kuzatib turadi.
SYNC_IDLE = "idle"
SYNC_RUNNING = "running"
SYNC_ERROR = "error"

# Ishlayapti belgisi ayni paytda qulf ham: tugma ikki marta bosilsa, ikkinchi
# bosish yangi yurish boshlamaydi. Muddati ataylab uzun — jarayon qulab
# tushsa, belgi o'zi so'nishi kerak, aks holda qulf abadiy qolib ketardi.
_RUNNING_TTL_SECONDS = 15 * 60
# Xato keyingi urinishgacha turadi — admin sahifani yopib ochsa ham sababni
# ko'rsin.
_ERROR_TTL_SECONDS = 24 * 60 * 60


def _running_key(tenant_id: uuid.UUID, on_date: date) -> str:
    return f"nodavlat:sync:running:{tenant_id}:{on_date.isoformat()}"


def _error_key(tenant_id: uuid.UUID, on_date: date) -> str:
    return f"nodavlat:sync:error:{tenant_id}:{on_date.isoformat()}"


async def start_sync(*, tenant_id: uuid.UUID, on_date: date) -> bool:
    """Yurishni band qiladi. `False` — allaqachon ketyapti, ikkinchisi kerak emas."""
    acquired = await redis_client.set(
        _running_key(tenant_id, on_date), "1", ex=_RUNNING_TTL_SECONDS, nx=True
    )
    return bool(acquired)


async def run_sync_job(tenant_id: uuid.UUID, on_date: date) -> None:
    """Fon vazifasi: o'z sessiyasini ochadi va natijani Redis'ga qoldiradi.

    Hech qachon xato ko'tarmaydi — uni tutib oladigan hech kim yo'q, so'rov
    allaqachon javob berib bo'lgan. Xato sababi Redis'ga yoziladi va hisobot
    sahifasida ko'rinadi.
    """
    try:
        async with async_session_maker() as db:
            result = await sync_day(db, tenant_id=tenant_id, on_date=on_date)
        await redis_client.delete(_error_key(tenant_id, on_date))
        logger.info("Sinxronlash tugadi (%s): %s ta yozuv", on_date, result.fetched)
    except Exception as exc:
        logger.exception("Sinxronlash muvaffaqiyatsiz (%s)", on_date)
        await redis_client.set(_error_key(tenant_id, on_date), str(exc), ex=_ERROR_TTL_SECONDS)
    finally:
        await redis_client.delete(_running_key(tenant_id, on_date))


async def get_sync_state(*, tenant_id: uuid.UUID, on_date: date) -> tuple[str, str | None]:
    if await redis_client.get(_running_key(tenant_id, on_date)):
        return SYNC_RUNNING, None
    error = await redis_client.get(_error_key(tenant_id, on_date))
    if error:
        return SYNC_ERROR, error
    return SYNC_IDLE, None


async def sync_scheduled(on_date: date) -> None:
    """Kunlik fon vazifasi uchun kirish nuqtasi — o'z sessiyasini ochadi.

    Hisob `.env` da, ya'ni BITTA bog'chaga tegishli. Shuning uchun serverda
    bir nechta bog'cha bo'lsa, sinxronlash umuman qilinmaydi: qaysi biriga
    yozishni tanlash — bir bog'chaning davomatini boshqasining ustiga yozish
    xavfi, va bu sinxronlamaslikdan ancha yomon. Amalda har bog'cha o'z
    serverida turadi, ya'ni bu holat sozlash xatosini bildiradi.
    """
    if not settings.nodavlat_enabled:
        return

    async with async_session_maker() as db:
        tenants = await list_tenants(db)
        if len(tenants) != 1:
            logger.error(
                "Davlat tizimi sinxronlanmadi: serverda %s ta bog'cha bor, hisob esa bitta. "
                "NODAVLAT_* sozlamalari qaysi bog'chaga tegishli ekani noaniq.",
                len(tenants),
            )
            return

        result = await sync_day(db, tenant_id=tenants[0].id, on_date=on_date)
        logger.info("Davlat tizimi sinxronlandi (%s): %s ta yozuv", on_date, result.fetched)


async def sync_and_compare(
    db: AsyncSession, *, tenant_id: uuid.UUID, on_date: date
) -> AttendanceDiffOut:
    """Avval yangilaydi, keyin solishtiradi.

    Yangilash sinsa ham solishtirish qaytadi — oxirgi saqlangan nusxa ustida.
    Tashqi tizim ishlamayotgani bizning hisobotimizni ochilmas qilib
    qo'ymasligi kerak; `synced_at` esa ma'lumot qanchalik eskiligini aytadi.
    """
    try:
        await sync_day(db, tenant_id=tenant_id, on_date=on_date)
    except NodavlatError:
        logger.exception("Davlat tizimidan davomatni olishda xatolik (%s)", on_date)

    return await compare_day(db, tenant_id=tenant_id, on_date=on_date)
