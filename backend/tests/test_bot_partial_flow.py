"""Telegram botdagi "Bo'lib to'lash" oqimi uchun testlar.

Ota-ona summani chatning o'zida yozadi, shuning uchun uch narsa muhim:
matnni to'g'ri tushunish, invoysga faqat o'z egasi kira olishi va summa
qabul qilingach botning kutishni to'xtatishi.
"""

from decimal import Decimal

import pytest

from app.core.redis import redis_client
from app.modules.invoices.repository import create_invoice
from app.telegram_bot import (
    PARTIAL_WAIT_KEY_PREFIX,
    _clear_partial_wait,
    load_parent_invoice,
    parse_amount,
)
from tests.conftest import make_user


# --- Summani matndan o'qish -------------------------------------------------


@pytest.mark.parametrize(
    "text,expected",
    [
        ("500000", Decimal("500000")),
        # Odamlar summani bo'shliq yoki vergul bilan ajratib yozadi
        ("1 000 000", Decimal("1000000")),
        ("1,000,000", Decimal("1000000")),
        ("1.000.000", Decimal("1000000")),
        ("500000 so'm", Decimal("500000")),
        ("to'layman 250000", Decimal("250000")),
        ("0", Decimal("0")),
    ],
)
def test_parse_amount_reads_common_formats(text, expected):
    assert parse_amount(text) == expected


@pytest.mark.parametrize("text", ["", None, "salom", "yo'q", "???"])
def test_parse_amount_returns_none_without_digits(text):
    assert parse_amount(text) is None


# --- Invoysga kirish huquqi -------------------------------------------------


async def test_parent_can_load_own_childs_invoice(db, tenant, child, parent_user):
    invoice = await create_invoice(
        db, tenant_id=tenant.id, child_id=child.id, period="2026-08", amount=Decimal("500000")
    )
    await db.commit()

    loaded, loaded_child = await load_parent_invoice(db, parent_user, invoice.id)

    assert loaded is not None
    assert loaded.id == invoice.id
    assert loaded_child.id == child.id


async def test_other_parent_cannot_load_invoice(db, tenant, child, parent_user):
    """Callback ma'lumotini o'zgartirib, begona oilaning invoysini ochib
    bo'lmasligi kerak."""
    invoice = await create_invoice(
        db, tenant_id=tenant.id, child_id=child.id, period="2026-08", amount=Decimal("500000")
    )
    stranger = await make_user(
        db, tenant_id=tenant.id, role="parent", phone="998901000777", pinfl="3" * 14
    )
    await db.commit()

    loaded, loaded_child = await load_parent_invoice(db, stranger, invoice.id)

    assert loaded is None
    assert loaded_child is None


async def test_parent_from_another_tenant_cannot_load_invoice(db, tenant, child, parent_user):
    """Boshqa bog'chadagi ota-ona ham kira olmasligi kerak."""
    from app.modules.tenants.schemas import TenantCreateRequest
    from app.modules.tenants.service import create_tenant_org

    invoice = await create_invoice(
        db, tenant_id=tenant.id, child_id=child.id, period="2026-08", amount=Decimal("500000")
    )
    other_tenant = await create_tenant_org(
        db,
        TenantCreateRequest(
            name="Boshqa bog'cha", inn="111222333", license_number="LIC-Y", address="Manzil"
        ),
    )
    outsider = await make_user(
        db, tenant_id=other_tenant.id, role="parent", phone="998901000888", pinfl="2" * 14
    )
    await db.commit()

    loaded, _ = await load_parent_invoice(db, outsider, invoice.id)

    assert loaded is None


async def test_missing_invoice_returns_none(db, tenant, parent_user):
    import uuid

    loaded, _ = await load_parent_invoice(db, parent_user, uuid.uuid4())

    assert loaded is None


# --- Kutish holatini tozalash -----------------------------------------------


async def test_clear_partial_wait_removes_the_key():
    """Summa qabul qilingach bot kutishni to'xtatishi kerak.

    Bu funksiya bir vaqtlar `redis_client.delete` o'rniga o'zini chaqirardi.
    `RecursionError` o'zining `except` ida yutilar, ya'ni xato ko'rinmasdi —
    lekin kalit joyida qolardi va ota-onaning keyingi har bir xabari 15 daqiqa
    davomida to'lov summasi deb o'qilardi. Shuning uchun tekshiriladigan narsa
    "xato bermadi" emas, aynan kalitning yo'qolgani.
    """
    key = f"{PARTIAL_WAIT_KEY_PREFIX}test-chat"
    await redis_client.set(key, "some-invoice-id", ex=60)

    await _clear_partial_wait(key)

    assert await redis_client.get(key) is None
