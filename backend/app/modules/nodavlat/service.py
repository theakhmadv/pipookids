"""Davlat tizimidagi davomatni bizniki bilan solishtirish."""

import logging
import uuid
from dataclasses import asdict
from datetime import date

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.core.database import async_session_maker
from app.modules.attendance.repository import list_attendance
from app.modules.children.models import Child
from app.modules.children.repository import list_children
from app.modules.nodavlat import repository
from app.modules.nodavlat.client import ABSENT, PRESENT, NodavlatError, fetch_day
from app.modules.nodavlat.models import NodavlatVisit
from app.modules.nodavlat.schemas import AttendanceDiffOut, AttendanceDiffRow, SyncResultOut
from app.modules.tenants.repository import list_tenants

logger = logging.getLogger("pipookids.nodavlat")

# Bizda to'rt holat bor, davlat tizimida ikkitasi. Solishtirish uchun bizniki
# ikkitaga keltiriladi.
#
# "Kech qoldi" — kelgan: bola bog'chada, faqat kech. "Sababli" esa kelmagan:
# sabab bor, lekin bola yo'q. Skaner ham aynan shuni ko'radi — u sababni
# bilmaydi, faqat bola o'tdimi yoki yo'qmi.
_LOCAL_TO_REMOTE = {
    "present": PRESENT,
    "late": PRESENT,
    "absent": ABSENT,
    "excused": ABSENT,
}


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
    child: Child, local_status: str | None, visit: NodavlatVisit | None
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
            visit_time=visit.visit_time,
            dismissed_at=None,
        )

    if _LOCAL_TO_REMOTE.get(local_status) == visit.status:
        return None

    return AttendanceDiffRow(
        kind="status_mismatch",
        child_id=child.id,
        pinfl=child.pinfl,
        full_name=full_name,
        local_status=local_status,
        remote_status=visit.status,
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

        row = _compare_row(child, local_status_by_child.get(child.id), visit)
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
                visit_time=visit.visit_time,
                dismissed_at=visit.dismissed_at,
            )
        )

    return AttendanceDiffOut(
        date=on_date,
        compared=compared,
        matched=matched,
        rows=rows,
        synced_at=await repository.last_fetched_at(db, tenant_id=tenant_id, on_date=on_date),
    )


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
