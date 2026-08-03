"""Yangi bog'cha o'rnatilganda yaratiladigan hisob uchun testlar.

Bu — mijoz ko'radigan birinchi narsa. Ilgari o'rnatish skripti `super_admin`
yaratardi va u kundalik ishning hech biriga kira olmasdi (guruh, bola, invoys —
hammasi 403), ya'ni topshirishdan keyin ishlaydigan hisob qolmasdi. Shuning
uchun bu yerda faqat "yozuv yaratildimi" emas, hisobning **kerakli rol va
bog'chaga** ulangani tekshiriladi.
"""

from app.core.roles import Role
from app.core.security import verify_password
from app.create_tenant_admin import bootstrap_tenant_admin
from app.modules.tenants.repository import list_tenants


async def _bootstrap(db, **overrides):
    defaults = dict(
        tenant_name="Quyoshcha",
        email="admin@quyoshcha.uz",
        password="Parol12345",
        first_name="Admin",
        last_name="Quyoshcha",
    )
    defaults.update(overrides)
    return await bootstrap_tenant_admin(db, **defaults)


async def test_creates_tenant_and_its_admin(db):
    result = await _bootstrap(db)

    assert result.tenant_created is True
    assert result.admin_created is True
    assert result.tenant.name == "Quyoshcha"
    assert result.admin.email == "admin@quyoshcha.uz"


async def test_admin_is_tenant_admin_bound_to_the_tenant(db):
    """Aynan shu ikkitasi buzilgan edi: rol `super_admin` bo'lib, `tenant_id`
    bo'sh qolardi — natijada hisob bog'chaning hech nimasini ko'ra olmasdi."""
    result = await _bootstrap(db)

    assert result.admin.role == Role.TENANT_ADMIN.value
    assert result.admin.tenant_id == result.tenant.id


async def test_password_is_hashed_and_usable(db):
    result = await _bootstrap(db, password="Boshqa-Parol-9")

    assert result.admin.password_hash != "Boshqa-Parol-9"
    assert verify_password("Boshqa-Parol-9", result.admin.password_hash)


async def test_optional_org_fields_are_stored(db):
    result = await _bootstrap(
        db, inn="123456789", license_number="LIC-77", address="Toshkent", phone="+998901112233"
    )

    assert result.tenant.inn == "123456789"
    assert result.tenant.license_number == "LIC-77"
    assert result.tenant.address == "Toshkent"


async def test_blank_org_fields_become_null(db):
    """Skript bu maydonlarni ixtiyoriy so'raydi — bo'sh qoldirilsa bazada
    bo'sh satr emas, NULL turishi kerak (UI ularni "—" deb ko'rsatadi)."""
    result = await _bootstrap(db, inn="", license_number="", address="")

    assert result.tenant.inn is None
    assert result.tenant.license_number is None
    assert result.tenant.address is None


async def test_rerun_does_not_duplicate(db):
    """O'rnatish skripti SSL yoki tarmoq xatosidan keyin qayta ishga
    tushirilishi mumkin."""
    first = await _bootstrap(db)
    second = await _bootstrap(db)

    assert second.tenant_created is False
    assert second.admin_created is False
    assert second.tenant.id == first.tenant.id
    assert second.admin.id == first.admin.id
    assert len(await list_tenants(db)) == 1


async def test_rerun_keeps_the_existing_password(db):
    """Admin parolini o'zgartirgan bo'lsa, qayta o'rnatish uni orqaga
    qaytarib yubormasligi kerak."""
    await _bootstrap(db, password="Birinchi-Parol")
    result = await _bootstrap(db, password="Ikkinchi-Parol")

    assert verify_password("Birinchi-Parol", result.admin.password_hash)
