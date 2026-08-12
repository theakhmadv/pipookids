"""Invoys detali endpoint'i uchun testlar.

Bu yo'l ilgari umuman test qilinmagan edi va shu sababli InvoiceOut'ga yangi
maydon qo'shilganda (source) endpoint ValidationError bilan qulab tushdi —
InvoiceDetailOut qo'lda maydonma-maydon yig'ilardi va yangi maydon esdan chiqdi.
"""

from decimal import Decimal

import pytest

from app.modules.invoices.schemas import InvoiceDetailOut, InvoiceOut
from app.modules.invoices.repository import create_invoice
from app.modules.invoices.service import InvoiceError, get_invoice_detail

AMOUNT = Decimal("500000")


async def _make_invoice(db, tenant, child, *, source: str = "manual"):
    invoice = await create_invoice(
        db,
        tenant_id=tenant.id,
        child_id=child.id,
        period="2026-08",
        amount=AMOUNT,
        comment="Test",
        source=source,
    )
    await db.commit()
    return invoice


async def test_detail_returns_every_invoice_field(db, tenant, child, admin_user):
    """InvoiceOut'dagi har bir maydon detalda ham qaytishi kerak.

    Bu tekshiruv maydon nomlarini qo'lda sanamaydi — sxemadan o'qiydi, shuning
    uchun kelajakda qo'shiladigan yangi maydonlar ham avtomatik qamrab olinadi.
    """
    invoice = await _make_invoice(db, tenant, child)

    detail = await get_invoice_detail(
        db, tenant_id=tenant.id, invoice_id=invoice.id, role="tenant_admin", user_id=admin_user.id
    )

    for field in InvoiceOut.model_fields:
        assert hasattr(detail, field), f"InvoiceDetailOut'da '{field}' maydoni yo'q"
        if not hasattr(invoice, field):
            # Hisoblanadigan maydon — jadval ustuni emas (masalan
            # `pending_amount` to'lovlardan yig'iladi). Uni qatordan nusxa
            # olib solishtirib bo'lmaydi; o'z testi bor.
            continue
        assert getattr(detail, field) == getattr(invoice, field), f"'{field}' qiymati mos kelmadi"


async def test_detail_is_serialisable(db, tenant, child, admin_user):
    """FastAPI javobni serializatsiya qilganda xato bermasligi kerak."""
    invoice = await _make_invoice(db, tenant, child, source="bulk")

    detail = await get_invoice_detail(
        db, tenant_id=tenant.id, invoice_id=invoice.id, role="tenant_admin", user_id=admin_user.id
    )

    payload = InvoiceDetailOut.model_validate(detail).model_dump(mode="json")
    assert payload["source"] == "bulk"
    assert payload["child_first_name"] == child.first_name
    assert payload["payments"] == []


async def test_parent_cannot_open_another_childs_invoice(db, tenant, child, admin_user):
    invoice = await _make_invoice(db, tenant, child)

    with pytest.raises(InvoiceError):
        await get_invoice_detail(
            db, tenant_id=tenant.id, invoice_id=invoice.id, role="parent", user_id=admin_user.id
        )


async def test_parent_can_open_own_childs_invoice(db, tenant, child, parent_user):
    invoice = await _make_invoice(db, tenant, child)

    detail = await get_invoice_detail(
        db, tenant_id=tenant.id, invoice_id=invoice.id, role="parent", user_id=parent_user.id
    )

    assert detail.id == invoice.id
