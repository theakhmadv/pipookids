"""Har bir yo'lga qaysi rol kira oladi — HTTP darajasida.

Qolgan testlar servislarni to'g'ridan-to'g'ri chaqiradi, ya'ni `require_roles`
umuman ishtirok etmaydi. Lekin rol chegarasi aynan o'sha yerda, router
dekoratorida turadi: dekoratordan bitta rol tushib qolsa yoki yangi endpoint
uni umuman olmasa, hech bir mavjud test buni sezmasdi.

Bu yerda har bir juftlik ("yo'l", "rol") uchun bitta savol beriladi: **403
qaytadimi yoki yo'qmi**. Javobning o'zi (200, 400, 404, 422) ahamiyatsiz —
tekshirilayotgani qo'riqchi, ishlovchi emas. Shu sababli so'rovlar bo'sh tana
bilan yuboriladi va mavjud bo'lmagan id'lar ishlatiladi.

Yangi endpoint qo'shilganda pastdagi jadvalga ham qator qo'shiladi; aks holda
oxiridagi test "jadvalda yo'q" deb ogohlantiradi.
"""

import pathlib
import re
import uuid

import httpx
import pytest

from app.core.database import get_db
from app.core.roles import Role
from app.core.security import create_access_token
from app.main import app
from tests.conftest import make_user

ROLES = [r.value for r in Role]

# Yo'l -> unga kirishi mumkin bo'lgan rollar.
#
# `None` — rol tekshiruvi yo'q (kirish talab qilinadi, lekin roldan qat'i
# nazar o'tadi). Bunday yo'llarda cheklov ma'lumot darajasida bo'ladi va u
# o'z testlarida sinaladi.
ADMIN = {Role.TENANT_ADMIN.value}
SUPER = {Role.SUPER_ADMIN.value}
TEACHER = Role.TEACHER.value
NURSE = Role.NURSE.value
PARENT = Role.PARENT.value

MATRIX: list[tuple[str, str, set[str] | None]] = [
    # --- Bolalar va guruhlar ---
    ("POST", "/groups", ADMIN),
    ("GET", "/groups", ADMIN | {TEACHER, NURSE, PARENT}),
    ("PATCH", "/groups/{uuid}", ADMIN),
    ("DELETE", "/groups/{uuid}", ADMIN),
    ("POST", "/children", ADMIN),
    ("GET", "/children", None),
    ("PATCH", "/children/{uuid}", ADMIN),
    ("DELETE", "/children/{uuid}", ADMIN),
    ("POST", "/children/{uuid}/parents", ADMIN),
    ("PATCH", "/children/{uuid}/parents/{uuid}", ADMIN),
    # --- Xodimlar va ota-onalar ---
    ("POST", "/users/teachers", ADMIN),
    ("POST", "/users/nurses", ADMIN),
    ("POST", "/users/parents", ADMIN),
    ("GET", "/users", ADMIN),
    ("GET", "/users/{uuid}", ADMIN),
    ("PATCH", "/users/{uuid}", ADMIN),
    ("DELETE", "/users/{uuid}", ADMIN),
    # --- Davomat ---
    ("POST", "/attendance", ADMIN | {TEACHER}),
    ("POST", "/attendance/bulk", ADMIN | {TEACHER}),
    ("GET", "/attendance", ADMIN | {TEACHER, PARENT}),
    ("GET", "/attendance/summary", ADMIN),
    # --- Ertalabki ko'rik ---
    ("POST", "/health-checks", ADMIN | {NURSE}),
    ("POST", "/health-checks/bulk", ADMIN | {NURSE}),
    ("GET", "/health-checks", ADMIN | {NURSE, TEACHER}),
    # Hamshiraga davomat bo'limi ochiq emas va shunday qolishi kerak — bu
    # yerda faqat "bugun kim keldi" ro'yxati, ko'rikni qisqartirish uchun.
    ("GET", "/health-checks/present?date=2026-08-07", ADMIN | {NURSE, TEACHER}),
    ("POST", "/health-checks/clear", ADMIN | {NURSE}),
    # --- To'lovlar ---
    ("POST", "/invoices", ADMIN),
    ("POST", "/invoices/generate", ADMIN),
    ("GET", "/invoices", ADMIN | {TEACHER, PARENT}),
    ("GET", "/invoices/{uuid}", ADMIN | {TEACHER, PARENT}),
    ("POST", "/invoices/{uuid}/cancel", ADMIN),
    ("PATCH", "/invoices/{uuid}/amount", ADMIN),
    ("POST", "/invoices/{uuid}/record-payment", ADMIN | {TEACHER}),
    ("POST", "/invoices/{uuid}/confirm-payment", ADMIN),
    ("POST", "/invoices/{uuid}/reject-payment", ADMIN),
    ("GET", "/invoices/{uuid}/checkout", ADMIN | {PARENT}),
    # --- Xabarlar ---
    ("POST", "/messages", ADMIN | {TEACHER}),
    ("GET", "/messages", ADMIN | {TEACHER, PARENT}),
    # --- Hisobotlar ---
    ("GET", "/reports/attendance?period=2026-08", ADMIN),
    ("GET", "/reports/summary", ADMIN | {TEACHER}),
    ("GET", "/reports/health-summary", ADMIN | {NURSE, TEACHER}),
    ("GET", "/reports/platform", SUPER),
    # --- Tarix ---
    ("GET", "/audit-logs", ADMIN),
    # --- Davlat tizimi bilan solishtirish ---
    #
    # Faqat admin. Tarbiyachi o'z guruhining davomatini belgilaydi, lekin
    # uning davlat tizimidagi yozuv bilan farqi — bog'chaning rasmiy
    # hisobotiga tegishli masala va uni admin ko'radi.
    ("GET", "/nodavlat/attendance-diff?date=2026-08-07", ADMIN),
    ("POST", "/nodavlat/sync?date=2026-08-07", ADMIN),
    # --- Bog'chalar (faqat super-admin) ---
    ("POST", "/tenants", SUPER),
    ("GET", "/tenants", SUPER),
    ("GET", "/tenants/{uuid}", None),
    ("PATCH", "/tenants/{uuid}", SUPER),
    ("PATCH", "/tenants/{uuid}/status", SUPER),
    ("DELETE", "/tenants/{uuid}", SUPER),
    ("POST", "/tenants/{uuid}/admins", SUPER),
    ("PATCH", "/tenants/{uuid}/admins/{uuid}", SUPER),
    ("DELETE", "/tenants/{uuid}/admins/{uuid}", SUPER),
]


@pytest.fixture
async def client(db):
    """So'rovlar test sessiyasidan foydalanadi — aks holda ular alohida
    ulanishda ketib, testda yaratilgan ma'lumotni ko'rmasdi."""

    async def _get_db():
        yield db

    app.dependency_overrides[get_db] = _get_db
    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as c:
        yield c
    app.dependency_overrides.clear()


@pytest.fixture
async def tokens(db, tenant):
    """Har bir rol uchun HAQIQIY foydalanuvchi va uning tokeni.

    Token ichidagi `sub` bazada mavjud bo'lishi kerak: ruxsati bor rol
    ishlovchigacha yetib boradi, ishlovchi esa audit yozuvini o'sha id bilan
    qo'yadi. O'ylab topilgan id bo'lsa, so'rov tashqi kalitda qulab, test
    qo'riqchini emas, o'zining sozlanishini tekshirgan bo'lardi.
    """
    made = {}
    for role in ROLES:
        is_super = role == Role.SUPER_ADMIN.value
        user = await make_user(db, tenant_id=None if is_super else tenant.id, role=role)
        made[role] = create_access_token(
            user_id=str(user.id),
            tenant_id=None if is_super else str(tenant.id),
            role=role,
        )
    await db.commit()
    return made


def resolve(path: str) -> str:
    """Jadvaldagi `{uuid}` o'rniga mavjud bo'lmagan id qo'yiladi.

    Yozuv topilmasligi muhim emas: rol tekshiruvi ishlovchidan OLDIN
    bajariladi, ya'ni ruxsati yo'q rol 404 ga ham yetib bormaydi."""
    return path.replace("{uuid}", str(uuid.uuid4()))


@pytest.mark.parametrize(("method", "path", "allowed"), MATRIX, ids=lambda v: v if isinstance(v, str) else "")
@pytest.mark.parametrize("role", ROLES)
async def test_role_access(client, tokens, method, path, allowed, role):
    response = await client.request(
        method,
        resolve(path),
        headers={"Authorization": f"Bearer {tokens[role]}"},
        json={} if method in {"POST", "PATCH"} else None,
    )

    if allowed is None or role in allowed:
        assert response.status_code != 403, f"{role} uchun {method} {path} yopiq qolibdi"
    else:
        assert response.status_code == 403, (
            f"{role} uchun {method} {path} OCHIQ — kutilgani 403, keldi {response.status_code}"
        )


async def test_tokenless_requests_are_refused(client):
    """Tokensiz so'rov ichkariga umuman kirmasligi kerak.

    Kod 401 (token yo'q) yoki 403 (roli yaramaydi) bo'lishi mumkin — ikkalasi
    ham rad javobi. Muhimi: 2xx yo'q."""
    for method, path, _ in MATRIX:
        response = await client.request(method, resolve(path), json={} if method in {"POST", "PATCH"} else None)
        assert response.status_code in {401, 403}, (
            f"{method} {path} tokensiz o'tdi ({response.status_code})"
        )


def guarded_routes() -> set[tuple[str, str]]:
    """Manba kodidan `require_roles` bilan himoyalangan yo'llarni yig'adi.

    Ataylab FastAPI ichki tuzilishiga emas, kodning o'ziga qaraydi:
    `route.dependencies` orqali tekshirish jimgina bo'sh natija berardi va
    test hech nimani sinamay "o'tib" turaverardi — bunday testdan foyda emas,
    zarar bor, chunki u qamrov bor degan taassurot qoldiradi.
    """
    routers = pathlib.Path(__file__).resolve().parents[1] / "app" / "modules"
    found: set[tuple[str, str]] = set()

    for f in routers.rglob("router.py"):
        src = f.read_text()
        prefixes = dict(re.findall(r'(\w+)\s*=\s*APIRouter\(prefix="([^"]*)"', src))
        prefixes.setdefault("router", "")

        for m in re.finditer(
            r'@(\w+)\.(get|post|patch|delete)\(\s*"([^"]*)"(.*?)(?:\nasync def |\ndef )', src, re.S
        ):
            var, method, path, body = m.group(1), m.group(2).upper(), m.group(3), m.group(4)
            if "require_roles" not in body:
                continue
            full = re.sub(r"\{[a-z_]+\}", "{uuid}", prefixes.get(var, "") + path) or "/"
            found.add((method, full))

    return found


def test_the_guard_scanner_finds_something():
    """Skaner ishlayotganini tasdiqlaydi.

    Bunisiz keyingi test bo'sh to'plam ustida ishlab, har doim yashil
    bo'lardi — aynan shu holat bir marta yuz bergan."""
    routes = guarded_routes()

    assert len(routes) > 30, f"skaner atigi {len(routes)} ta yo'l topdi — qoida buzilgan ko'rinadi"
    assert ("GET", "/audit-logs") in routes


def test_matrix_covers_every_guarded_route():
    """Jadval barcha himoyalangan yo'llarni qamrab olishi kerak.

    Yangi endpoint qo'shilib, jadvalga qo'shilmasa — uning rol chegarasi
    hech qayerda tekshirilmay qolardi va bu jimgina bo'lardi."""
    documented = {(m, p.split("?")[0]) for m, p, _ in MATRIX}
    missing = sorted(f"{m} {p}" for m, p in guarded_routes() - documented)

    assert not missing, "Jadvalga qo'shilmagan himoyalangan yo'llar: " + ", ".join(missing)


def test_the_legacy_today_report_is_gone():
    """`/reports/today` — `/reports/summary?period=day` ning eski nomi edi.

    U deploy paytida ochiq turgan sahifa xato bermasin deb qoldirilgandi va
    o'shandan beri hech kim chaqirmaydi: frontendda bitta ham havola yo'q,
    faqat shu fayldagi jadvalda turardi.
    """
    paths = set(app.openapi()["paths"])

    assert "/reports/today" not in paths
    assert "/reports/summary" in paths, "o'rniga qoladigan yo'l yo'qolib qolmasin"
