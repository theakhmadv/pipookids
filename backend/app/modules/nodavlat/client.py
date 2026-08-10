"""nodavlat-bogcha.uz — davlat tizimidan kunlik davomatni o'qish.

Bog'cha davomatni ikki joyda yuritadi: bu yerda tarbiyachi qo'lda belgilaydi,
davlat tizimida esa mobil ilova FaceID bilan belgilaydi. Ikkalasi bir xil
bo'lishi kerak, lekin amalda farq qiladi — bola kelgan, ammo skanerdan
o'tmagan; yoki tarbiyachi belgilashni unutgan. Farqni topish uchun u yerdagi
davomat shu mijoz orqali olinadi.

Tizim bizniki emas va rasmiy hujjatlashtirilgan API'si yo'q — manzillar
saytning o'zi ishlatadigan ichki API'dan (Platon platformasi) olingan.
Shundan ikki qoida kelib chiqadi:

1. **Faqat o'qish.** Davlat tizimiga hech qachon hech narsa yozilmaydi. U
   yerdagi davomat — rasmiy yozuv, uni faqat FaceID belgilaydi.
2. **Sinsa, bizning ishimizni to'xtatmaydi.** Manzil yoki javob shakli
   ogohlantirishsiz o'zgarishi mumkin. Har qanday nosozlik `NodavlatError`
   ga o'raladi; chaqiruvchi uni qayd etadi va o'z davomatiga tegmaydi.
"""

import asyncio
import logging
import re
from dataclasses import dataclass
from datetime import date, datetime

import httpx

from app.core.config import settings
from app.core.redis import redis_client

logger = logging.getLogger("pipookids.nodavlat")

# Davlat tizimi bolani to'rt holatdan birida ko'rsatadi. Ular hisobotdagi
# ustunlarga to'g'ri keladi va bir-birini inkor etadi:
#
#   present   "бўлган"            — skanerdan o'tgan, qabul qilingan
#   review    "текширувда"        — o'tgan, lekin surati tekshirilmoqda
#   rejected  "қабул қилинмаган"  — surati rad etilgan
#   absent    "йўқ"               — umuman o'tmagan
PRESENT = "present"
REVIEW = "review"
REJECTED = "rejected"
ABSENT = "absent"

# Bolaning bog'chada bo'lganini bildiradigan holatlar.
#
# "Tekshiruvda" ham shu yerda: xodim FaceID ro'yxatini telefonda bittalab
# o'tkazadi, ya'ni bola binoda — davlat tizimi shunchaki suratni hali
# tasdiqlamagan. Uni "kelmagan" deb sanash har kuni soxta farq berardi.
#
# "Rad etilgan" esa bu yerda EMAS: davlat tizimi o'sha tashrifni hisobga
# olmaydi va rasmiy yozuvda bola kelmagan bo'lib qoladi. Solishtirishning
# maqsadi ham aynan shu — ularning yozuvi bilan bizniki qayerda ajralishini
# ko'rsatish.
IN_BUILDING = frozenset({PRESENT, REVIEW})

# Hisobotning o'zini aniqlaydigan qiymatlar. Ular bog'chaga emas, "nodavlat
# MTT davomati" hisobotiga tegishli va hamma bog'cha uchun bir xil, shuning
# uchun sozlamada emas, shu yerda turadi.
_TAB = "2"
_SECTOR_ID = "2"
_TYPE_ID = "2101"
_VISIT_TYPE = "0"
# Platon hisoboti bir necha darajali: 4 — bog'chaning guruhlari ro'yxati,
# 1 — bitta guruhning bolalari.
_GROUPS_LEVEL = "4"
_CHILDREN_LEVEL = "1"
# `period=1` — "бир кунда": davr emas, bitta kun, va o'sha kunni `edate`
# belgilaydi. `period=2` bo'lsa javob bdate..edate oralig'i bo'yicha
# yig'ilgan bo'lardi va kunlik solishtirishga yaramasdi.
_PERIOD_SINGLE_DAY = "1"

_TOKEN_REDIS_KEY = "nodavlat:token"
# Token qancha yashashini tizim aytmaydi. Qisqa muddat qo'yiladi va bu
# yetarli: muddatidan oldin eskirsa ham, 401 kelganda mijoz o'zi qaytadan
# kiradi (`_get`ga qarang). Ya'ni bu qiymat faqat ortiqcha `login`
# so'rovlarini kamaytiradi, to'g'riligini emas.
_TOKEN_TTL_SECONDS = 20 * 60

_TIME_RE = re.compile(r"\d{1,2}:\d{2}(:\d{2})?")

_TIMEOUT_SECONDS = 30

# Guruhlar bir vaqtda so'raladi, lekin cheklangan sonda.
#
# Ketma-ket yurish 5 guruhli bog'chada ham yarim daqiqadan oshib ketardi —
# login, guruhlar ro'yxati va har guruhga bittadan so'rov, hammasi navbat
# bilan. Cheklovsiz parallel esa boshqa chekkasi: 20 guruhli bog'cha begona
# serverga bir zumda 20 ta so'rov yuborardi.
_MAX_CONCURRENT_GROUP_REQUESTS = 4
# Bir kunlik davomatni olish — kechqurun ishlaydigan fon vazifasi, hech kim
# javobni kutib o'tirmaydi. Shuning uchun urinishlar orasida uzoqroq kutsa
# ham bo'ladi: bir martalik tarmoq uzilishi butun kunni yo'qotmasin.
_ATTEMPTS = 3
_RETRY_DELAY_SECONDS = 5


class NodavlatError(Exception):
    """Davlat tizimidan ma'lumot olib bo'lmadi."""


@dataclass(frozen=True)
class RemoteGroup:
    external_id: int
    name: str
    children_count: int


@dataclass(frozen=True)
class RemoteVisit:
    external_child_id: int
    external_group_id: int
    # Guruh nomi shu yerda saqlanadi, alohida jadvalda emas. Bolaning ismi
    # ham shunday turibdi va sabab bir xil: bu begona tizimning o'sha kungi
    # holati, keyin o'zgarishi mumkin va o'zgarishi ham kerak emas —
    # hisobot o'sha kunda nima bo'lganini ko'rsatishi kerak.
    external_group_name: str
    pinfl: str | None
    full_name: str
    status: str
    visit_time: str | None
    # FaceID surati shubhali deb belgilangan (`spoofing`) yoki butunlay rad
    # etilgan (`spoofed`). Ikkalasi ham davomatning ishonchliligi haqida
    # gapiradi: rad etilgan surat bilan kelgan bola tizimda ko'rinmasligi
    # mumkin, biz esa uni kelgan deb belgilagan bo'lamiz.
    spoofing: bool
    spoofed: bool
    # Bola bog'chadan chiqarilgan sana. Chiqarilgan bola ro'yxatda qolaveradi
    # va har kuni "kelmagan" bo'lib turadi — buni bilmasak, u har kuni soxta
    # farq bo'lib chiqardi.
    dismissed_at: date | None


def _base_url() -> str:
    return settings.nodavlat_api_url.rstrip("/")


def _as_int(value: object) -> int | None:
    if isinstance(value, bool):
        return int(value)
    if isinstance(value, int):
        return value
    if isinstance(value, str) and value.strip().lstrip("-").isdigit():
        return int(value.strip())
    return None


def _is_flag(value: object) -> bool:
    return _as_int(value) == 1


def _parse_visit_time(value: object) -> str | None:
    """`"07.08.2026<br>10:16:13"` dan faqat soatni ajratadi.

    Qiymat HTML bilan keladi — jadval uni to'g'ridan-to'g'ri katakka
    chiqaradi va sana bilan soat orasidagi qator uzilishi shu yerda qolgan.
    Sana bizga kerak emas: u so'ralgan kunning o'zi.

    Natija shakli tekshiriladi, chunki bu maydonga to'ldiruvchi belgilar ham
    tushadi — masalan `"--:--"`. Ular ham ikki nuqta bilan keladi va oddiy
    "ichida `:` bormi" tekshiruvidan o'tib, bazaga vaqt bo'lib yozilardi.
    """
    if not isinstance(value, str):
        return None
    parts = [part.strip() for part in value.replace("<br/>", "<br>").split("<br>")]
    for part in reversed(parts):
        if _TIME_RE.fullmatch(part):
            return part
    return None


def _parse_date(value: object) -> date | None:
    """`"07.08.2026 10:51:08"` yoki `"07.08.2026"` dan sanani oladi."""
    if not isinstance(value, str) or not value.strip():
        return None
    head = value.strip().split(" ")[0]
    try:
        return datetime.strptime(head, "%d.%m.%Y").date()
    except ValueError:
        logger.warning("Sanani o'qib bo'lmadi: %r", value)
        return None


def _parse_visit(row: dict, *, group: RemoteGroup) -> RemoteVisit | None:
    external_child_id = _as_int(row.get("id"))
    if external_child_id is None:
        logger.warning("Bola id'siz qator o'tkazib yuborildi: %r", row)
        return None

    pinfl = str(row.get("pinfl") or "").strip() or None

    # Tartib muhim: bayroqlar bir-birini inkor etadi, lekin `bf1` tasdiqlangan
    # holat va u boshqalaridan ustun. Hech biri qo'yilmagan bo'lsa — bola
    # umuman o'tmagan.
    if _is_flag(row.get("bf1")):
        status = PRESENT
    elif _is_flag(row.get("spoofing")):
        status = REVIEW
    elif _is_flag(row.get("spoofed")):
        status = REJECTED
    else:
        status = ABSENT

    return RemoteVisit(
        external_child_id=external_child_id,
        external_group_id=group.external_id,
        external_group_name=group.name,
        pinfl=pinfl,
        full_name=str(row.get("name") or "").strip(),
        status=status,
        visit_time=_parse_visit_time(row.get("visit_time")),
        spoofing=_is_flag(row.get("spoofing")),
        spoofed=_is_flag(row.get("spoofed")),
        dismissed_at=_parse_date(row.get("dismissed_at")),
    )


def _results(payload: object) -> list[dict]:
    """Javob tanasidan qatorlar ro'yxatini oladi.

    Kutilgan shakl — `{"data": {"total": N, "results": [...]}}`. Lekin bu
    hujjatlashtirilmagan API va boshqa jadvallar `{"data": [...]}` ham
    qaytarishi mumkin, shuning uchun ikkala shakl ham qabul qilinadi.
    """
    if not isinstance(payload, dict):
        raise NodavlatError(f"Javob kutilmagan shaklda: {type(payload).__name__}")

    data = payload.get("data")
    if isinstance(data, list):
        rows = data
    elif isinstance(data, dict):
        rows = data.get("results")
    else:
        raise NodavlatError("Javobda `data` maydoni yo'q")

    if not isinstance(rows, list):
        raise NodavlatError("Javobdagi `results` ro'yxat emas")

    return [row for row in rows if isinstance(row, dict)]


async def _login(client: httpx.AsyncClient) -> str:
    try:
        response = await client.post(
            f"{_base_url()}/auth/login",
            json={
                "username": settings.nodavlat_username,
                "password": settings.nodavlat_password,
            },
        )
    except httpx.HTTPError as exc:
        raise NodavlatError(f"Davlat tizimiga ulanib bo'lmadi: {exc}") from exc

    if response.status_code == 401:
        raise NodavlatError("Login yoki parol noto'g'ri (NODAVLAT_USERNAME / NODAVLAT_PASSWORD)")
    if not response.is_success:
        raise NodavlatError(f"Kirish rad etildi (status={response.status_code})")

    try:
        token = response.json().get("token")
    except ValueError as exc:
        raise NodavlatError("Kirish javobi JSON emas") from exc

    if not token:
        raise NodavlatError("Kirish javobida `token` yo'q")

    await redis_client.set(_TOKEN_REDIS_KEY, token, ex=_TOKEN_TTL_SECONDS)
    return str(token)


async def _token(client: httpx.AsyncClient) -> str:
    cached = await redis_client.get(_TOKEN_REDIS_KEY)
    if cached:
        return cached
    return await _login(client)


async def _get(client: httpx.AsyncClient, path: str, params: dict[str, str]) -> list[dict]:
    """Bitta jadvalni o'qiydi; token eskirgan bo'lsa qaytadan kiradi."""
    last_error: Exception = NodavlatError("So'rov umuman yuborilmadi")
    for attempt in range(1, _ATTEMPTS + 1):
        token = await _token(client)
        try:
            response = await client.get(
                f"{_base_url()}{path}",
                params=params,
                headers={"Authorization": f"Bearer {token}"},
            )
        except httpx.HTTPError as exc:
            last_error = NodavlatError(f"So'rov yuborilmadi: {exc}")
        else:
            if response.status_code == 401:
                # Token eskirgan. Uni o'chiramiz va keyingi urinish yangisini
                # oladi — shu sababli 401 ham qayta urinishga arziydi.
                await redis_client.delete(_TOKEN_REDIS_KEY)
                last_error = NodavlatError("Token qabul qilinmadi (401)")
            elif response.is_success:
                try:
                    return _results(response.json())
                except ValueError as exc:
                    raise NodavlatError("Javob JSON emas") from exc
            elif response.status_code < 500:
                # 4xx — so'rovning o'zida xato: manzil, parametr yoki
                # huquq. Qayta urinish buni tuzatmaydi.
                raise NodavlatError(
                    f"So'rov rad etildi (status={response.status_code}): {response.text[:200]}"
                )
            else:
                last_error = NodavlatError(f"Server xatosi (status={response.status_code})")

        if attempt < _ATTEMPTS:
            logger.warning("Nodavlat so'rovi %s/%s muvaffaqiyatsiz: %s", attempt, _ATTEMPTS, last_error)
            await asyncio.sleep(_RETRY_DELAY_SECONDS)

    raise last_error


def _common_params(on_date: date) -> dict[str, str]:
    # `bdate` oyning boshiga qo'yiladi — sayt aynan shunday yuboradi.
    # `period=1` da u ishlatilmaydi, lekin so'rovni saytnikidan farq
    # qildirmaslik xavfsizroq: bu API hujjatlashtirilmagan.
    params = {
        "_level": _CHILDREN_LEVEL,
        "tab": _TAB,
        "period": _PERIOD_SINGLE_DAY,
        "bdate": on_date.replace(day=1).isoformat(),
        "edate": on_date.isoformat(),
        "edate1": on_date.isoformat(),
        "month": str(on_date.month),
        "visitType": _VISIT_TYPE,
        "mtt": settings.nodavlat_mtt_id,
    }
    if settings.nodavlat_region_id:
        params["reg"] = settings.nodavlat_region_id
    if settings.nodavlat_district_id:
        params["dist"] = settings.nodavlat_district_id
    return params


async def fetch_groups(client: httpx.AsyncClient, on_date: date) -> list[RemoteGroup]:
    """Bog'chaning davlat tizimidagi guruhlari.

    Guruh raqamlari sozlamada saqlanmaydi — ular shu yerdan olinadi. Aks
    holda bog'chada yangi guruh ochilganda kimdir `.env` ni yangilashi
    kerak bo'lardi va yangi guruh jimgina solishtiruvdan tushib qolardi.
    """
    params = _common_params(on_date) | {"_level": _GROUPS_LEVEL}
    rows = await _get(client, "/web/v1/tables/childrens_report/data", params)

    groups = []
    for row in rows:
        external_id = _as_int(row.get("id"))
        if external_id is None:
            continue
        groups.append(
            RemoteGroup(
                external_id=external_id,
                name=str(row.get("name") or "").strip(),
                children_count=_as_int(row.get("cnt")) or 0,
            )
        )
    return groups


async def fetch_group_visits(
    client: httpx.AsyncClient, on_date: date, group: RemoteGroup
) -> list[RemoteVisit]:
    params = _common_params(on_date) | {
        "sector": _SECTOR_ID,
        "type": _TYPE_ID,
        "group": str(group.external_id),
    }
    rows = await _get(client, "/web/v1/tables/attendance/data", params)

    visits = []
    for row in rows:
        visit = _parse_visit(row, group=group)
        if visit is not None:
            visits.append(visit)
    return visits


async def fetch_day(on_date: date) -> list[RemoteVisit]:
    """Bir kunlik davomat — bog'chaning barcha guruhlari bo'yicha.

    Bitta HTTP sessiya butun yurish uchun ochiladi: har guruhga alohida
    ulanish qurish shuncha ortiqcha TLS qo'l berish degani.
    """
    if not settings.nodavlat_enabled:
        raise NodavlatError(
            "Davlat tizimi sozlanmagan — NODAVLAT_USERNAME, NODAVLAT_PASSWORD va "
            "NODAVLAT_MTT_ID ni backend/.env da to'ldiring"
        )

    async with httpx.AsyncClient(timeout=_TIMEOUT_SECONDS) as client:
        groups = await fetch_groups(client, on_date)
        if not groups:
            logger.warning("Davlat tizimida guruh topilmadi (mtt=%s)", settings.nodavlat_mtt_id)
            return []

        # Birinchi so'rov (guruhlar ro'yxati) tokenni olib bo'lgan va uni
        # Redis'ga qo'ygan, ya'ni quyidagilar parallel ketsa ham hammasi
        # bittagina login qiladi.
        semaphore = asyncio.Semaphore(_MAX_CONCURRENT_GROUP_REQUESTS)

        async def _one(group: RemoteGroup) -> list[RemoteVisit]:
            async with semaphore:
                return await fetch_group_visits(client, on_date, group)

        per_group = await asyncio.gather(*(_one(group) for group in groups))

    visits = [visit for group_visits in per_group for visit in group_visits]
    logger.info(
        "Davlat tizimidan %s ta yozuv olindi (%s, %s guruh)", len(visits), on_date, len(groups)
    )
    return visits
