import pytest

from app.modules.invoices.schemas import InvoiceBulkGenerateRequest, InvoiceCreate
from app.modules.invoices.service import (
    InvoiceError,
    add_invoice,
    cancel_invoice_by_id,
    confirm_manual_payment,
    generate_monthly_invoices,
    record_manual_payment,
    reject_manual_payment,
    update_invoice_amount_by_id,
)
from app.modules.invoices.repository import list_payments_for_invoice
from tests.conftest import TODAY, amount


async def _create_invoice(db, *, tenant, child, period="2026-01", value="100000"):
    return await add_invoice(
        db,
        tenant_id=tenant.id,
        payload=InvoiceCreate(child_id=child.id, period=period, amount=amount(value)),
    )


async def test_new_invoice_is_pending(db, tenant, child):
    invoice = await _create_invoice(db, tenant=tenant, child=child)
    assert invoice.status == "pending"
    assert invoice.amount == amount("100000")


async def test_generate_monthly_invoices_creates_one_per_child_in_group(db, tenant, group, child):
    created = await generate_monthly_invoices(
        db,
        tenant_id=tenant.id,
        payload=InvoiceBulkGenerateRequest(period="2026-02", amount=amount("50000"), group_id=group.id),
    )
    assert len(created) == 1
    assert created[0].child_id == child.id
    assert created[0].status == "pending"


async def test_cancel_pending_invoice_succeeds(db, tenant, child):
    invoice = await _create_invoice(db, tenant=tenant, child=child)
    cancelled = await cancel_invoice_by_id(db, tenant_id=tenant.id, invoice_id=invoice.id, comment="sabab")
    assert cancelled.status == "cancelled"
    assert cancelled.cancel_comment == "sabab"


async def test_cancel_already_cancelled_invoice_fails(db, tenant, child):
    invoice = await _create_invoice(db, tenant=tenant, child=child)
    await cancel_invoice_by_id(db, tenant_id=tenant.id, invoice_id=invoice.id, comment="birinchi")
    with pytest.raises(InvoiceError):
        await cancel_invoice_by_id(db, tenant_id=tenant.id, invoice_id=invoice.id, comment="ikkinchi")


async def test_cancel_paid_invoice_fails(db, tenant, child, admin_user):
    invoice = await _create_invoice(db, tenant=tenant, child=child)
    await record_manual_payment(
        db,
        tenant_id=tenant.id,
        invoice_id=invoice.id,
        role="tenant_admin",
        user_id=admin_user.id,
        method="cash",
        note=None,
        paid_date=None,
    )
    with pytest.raises(InvoiceError):
        await cancel_invoice_by_id(db, tenant_id=tenant.id, invoice_id=invoice.id, comment="kech")


async def test_update_amount_only_allowed_while_pending(db, tenant, child, admin_user):
    invoice = await _create_invoice(db, tenant=tenant, child=child)
    updated = await update_invoice_amount_by_id(db, tenant_id=tenant.id, invoice_id=invoice.id, amount=amount("150000"))
    assert updated.amount == amount("150000")

    await record_manual_payment(
        db,
        tenant_id=tenant.id,
        invoice_id=invoice.id,
        role="tenant_admin",
        user_id=admin_user.id,
        method="cash",
        note=None,
        paid_date=None,
    )
    with pytest.raises(InvoiceError):
        await update_invoice_amount_by_id(db, tenant_id=tenant.id, invoice_id=invoice.id, amount=amount("999"))


async def test_admin_manual_payment_is_paid_immediately(db, tenant, child, admin_user):
    invoice = await _create_invoice(db, tenant=tenant, child=child)
    result = await record_manual_payment(
        db,
        tenant_id=tenant.id,
        invoice_id=invoice.id,
        role="tenant_admin",
        user_id=admin_user.id,
        method="cash",
        note="qo'lda",
        paid_date=None,
    )
    assert result.status == "paid"

    payments = await list_payments_for_invoice(db, invoice_id=invoice.id)
    assert len(payments) == 1
    assert payments[0].status == "paid"
    assert payments[0].perform_time_ms is not None


async def test_teacher_manual_payment_awaits_confirmation(db, tenant, child, teacher_user):
    invoice = await _create_invoice(db, tenant=tenant, child=child)
    result = await record_manual_payment(
        db,
        tenant_id=tenant.id,
        invoice_id=invoice.id,
        role="teacher",
        user_id=teacher_user.id,
        method="cash",
        note=None,
        paid_date=None,
    )
    assert result.status == "pending_confirmation"

    payments = await list_payments_for_invoice(db, invoice_id=invoice.id)
    assert payments[0].status == "pending_review"


async def test_teacher_cannot_record_payment_for_child_outside_their_group(db, tenant, child):
    from tests.conftest import make_user

    other_teacher = await make_user(db, tenant_id=tenant.id, role="teacher", phone="998901000001")
    invoice = await _create_invoice(db, tenant=tenant, child=child)

    with pytest.raises(InvoiceError):
        await record_manual_payment(
            db,
            tenant_id=tenant.id,
            invoice_id=invoice.id,
            role="teacher",
            user_id=other_teacher.id,
            method="cash",
            note=None,
            paid_date=None,
        )


async def test_confirm_manual_payment_transitions_to_paid(db, tenant, child, teacher_user):
    invoice = await _create_invoice(db, tenant=tenant, child=child)
    await record_manual_payment(
        db,
        tenant_id=tenant.id,
        invoice_id=invoice.id,
        role="teacher",
        user_id=teacher_user.id,
        method="cash",
        note=None,
        paid_date=None,
    )

    confirmed = await confirm_manual_payment(db, tenant_id=tenant.id, invoice_id=invoice.id)
    assert confirmed.status == "paid"

    payments = await list_payments_for_invoice(db, invoice_id=invoice.id)
    assert payments[0].status == "paid"


async def test_confirm_manual_payment_fails_when_not_pending_confirmation(db, tenant, child):
    invoice = await _create_invoice(db, tenant=tenant, child=child)
    with pytest.raises(InvoiceError):
        await confirm_manual_payment(db, tenant_id=tenant.id, invoice_id=invoice.id)


async def test_reject_manual_payment_returns_invoice_to_pending(db, tenant, child, teacher_user):
    invoice = await _create_invoice(db, tenant=tenant, child=child)
    await record_manual_payment(
        db,
        tenant_id=tenant.id,
        invoice_id=invoice.id,
        role="teacher",
        user_id=teacher_user.id,
        method="cash",
        note=None,
        paid_date=None,
    )

    rejected = await reject_manual_payment(
        db, tenant_id=tenant.id, invoice_id=invoice.id, comment="notogri"
    )
    assert rejected.status == "pending"

    payments = await list_payments_for_invoice(db, invoice_id=invoice.id)
    assert payments[0].status == "rejected"
    assert payments[0].review_comment == "notogri"


async def test_record_manual_payment_fails_when_invoice_not_pending(db, tenant, child, admin_user):
    invoice = await _create_invoice(db, tenant=tenant, child=child)
    await cancel_invoice_by_id(db, tenant_id=tenant.id, invoice_id=invoice.id, comment="bekor")

    with pytest.raises(InvoiceError):
        await record_manual_payment(
            db,
            tenant_id=tenant.id,
            invoice_id=invoice.id,
            role="tenant_admin",
            user_id=admin_user.id,
            method="cash",
            note=None,
            paid_date=None,
        )
