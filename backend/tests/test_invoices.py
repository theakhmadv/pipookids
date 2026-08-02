import pytest

from app.modules.invoices.schemas import InvoiceBulkGenerateRequest, InvoiceCreate
from app.modules.invoices.service import (
    InvoiceError,
    add_invoice,
    cancel_invoice_by_id,
    confirm_manual_payment,
    generate_monthly_invoices,
    get_invoices_for_claims,
    record_manual_payment,
    reject_manual_payment,
    update_invoice_amount_by_id,
)
from app.modules.audit.repository import list_audit_logs
from app.modules.children.repository import create_group
from app.modules.invoices.repository import create_payment, list_payments_for_invoice
from tests.conftest import TODAY, amount


async def _create_invoice(db, *, tenant, child, admin_user, background_tasks, period="2026-01", value="100000"):
    return await add_invoice(
        db,
        tenant_id=tenant.id,
        payload=InvoiceCreate(child_id=child.id, period=period, amount=amount(value)),
        actor_user_id=admin_user.id,
        background_tasks=background_tasks,
    )


async def test_new_invoice_is_pending(db, tenant, child, admin_user, background_tasks):
    invoice = await _create_invoice(db, tenant=tenant, child=child, admin_user=admin_user, background_tasks=background_tasks)
    assert invoice.status == "pending"
    assert invoice.amount == amount("100000")


async def test_generate_monthly_invoices_creates_one_per_child_in_group(
    db, tenant, group, child, admin_user, background_tasks
):
    result = await generate_monthly_invoices(
        db,
        tenant_id=tenant.id,
        payload=InvoiceBulkGenerateRequest(period="2026-02", amount=amount("50000"), group_id=group.id),
        actor_user_id=admin_user.id,
        background_tasks=background_tasks,
    )
    assert len(result.created) == 1
    assert result.skipped == 0
    assert result.created[0].child_id == child.id
    assert result.created[0].status == "pending"


async def test_add_invoice_creates_audit_log(db, tenant, child, admin_user, background_tasks):
    invoice = await _create_invoice(db, tenant=tenant, child=child, admin_user=admin_user, background_tasks=background_tasks)

    logs = await list_audit_logs(db, tenant_id=tenant.id)
    assert any(log.action == "invoice.create" and log.entity_id == invoice.id for log in logs)


async def test_generate_monthly_invoices_creates_single_bulk_audit_log(
    db, tenant, group, child, admin_user, background_tasks
):
    await generate_monthly_invoices(
        db,
        tenant_id=tenant.id,
        payload=InvoiceBulkGenerateRequest(period="2026-03", amount=amount("50000"), group_id=group.id),
        actor_user_id=admin_user.id,
        background_tasks=background_tasks,
    )

    logs = await list_audit_logs(db, tenant_id=tenant.id)
    bulk_logs = [log for log in logs if log.action == "invoice.generate_bulk"]
    assert len(bulk_logs) == 1
    assert bulk_logs[0].details["count"] == 1


async def test_cancel_pending_invoice_succeeds(db, tenant, child, admin_user, background_tasks):
    invoice = await _create_invoice(db, tenant=tenant, child=child, admin_user=admin_user, background_tasks=background_tasks)
    cancelled = await cancel_invoice_by_id(
        db, tenant_id=tenant.id, invoice_id=invoice.id, comment="sabab", actor_user_id=admin_user.id
    )
    assert cancelled.status == "cancelled"
    assert cancelled.cancel_comment == "sabab"


async def test_cancel_already_cancelled_invoice_fails(db, tenant, child, admin_user, background_tasks):
    invoice = await _create_invoice(db, tenant=tenant, child=child, admin_user=admin_user, background_tasks=background_tasks)
    await cancel_invoice_by_id(
        db, tenant_id=tenant.id, invoice_id=invoice.id, comment="birinchi", actor_user_id=admin_user.id
    )
    with pytest.raises(InvoiceError):
        await cancel_invoice_by_id(
            db, tenant_id=tenant.id, invoice_id=invoice.id, comment="ikkinchi", actor_user_id=admin_user.id
        )


async def test_cancel_paid_invoice_fails(db, tenant, child, admin_user, background_tasks):
    invoice = await _create_invoice(db, tenant=tenant, child=child, admin_user=admin_user, background_tasks=background_tasks)
    await record_manual_payment(
        db,
        tenant_id=tenant.id,
        invoice_id=invoice.id,
        role="tenant_admin",
        user_id=admin_user.id,
        method="cash",
        note=None,
        paid_date=None,
        background_tasks=background_tasks,
    )
    with pytest.raises(InvoiceError):
        await cancel_invoice_by_id(
            db, tenant_id=tenant.id, invoice_id=invoice.id, comment="kech", actor_user_id=admin_user.id
        )


async def test_cancel_pending_confirmation_invoice_fails(
    db, tenant, child, teacher_user, admin_user, background_tasks
):
    invoice = await _create_invoice(db, tenant=tenant, child=child, admin_user=admin_user, background_tasks=background_tasks)
    await record_manual_payment(
        db,
        tenant_id=tenant.id,
        invoice_id=invoice.id,
        role="teacher",
        user_id=teacher_user.id,
        method="cash",
        note=None,
        paid_date=None,
        background_tasks=background_tasks,
    )
    with pytest.raises(InvoiceError):
        await cancel_invoice_by_id(
            db, tenant_id=tenant.id, invoice_id=invoice.id, comment="kech", actor_user_id=admin_user.id
        )


async def test_cancel_invoice_with_pending_payme_transaction_fails(
    db, tenant, child, admin_user, background_tasks
):
    invoice = await _create_invoice(db, tenant=tenant, child=child, admin_user=admin_user, background_tasks=background_tasks)
    await create_payment(
        db,
        invoice_id=invoice.id,
        amount=invoice.amount,
        gateway="payme",
        external_id="test-payme-txn",
        status="pending",
        idempotency_key="test-payme-txn",
    )
    payment = (await list_payments_for_invoice(db, invoice_id=invoice.id))[0]
    payment.payme_state = 1
    await db.commit()

    with pytest.raises(InvoiceError):
        await cancel_invoice_by_id(
            db, tenant_id=tenant.id, invoice_id=invoice.id, comment="kech", actor_user_id=admin_user.id
        )


async def test_update_amount_only_allowed_while_pending(db, tenant, child, admin_user, background_tasks):
    invoice = await _create_invoice(db, tenant=tenant, child=child, admin_user=admin_user, background_tasks=background_tasks)
    updated = await update_invoice_amount_by_id(
        db, tenant_id=tenant.id, invoice_id=invoice.id, amount=amount("150000"), actor_user_id=admin_user.id
    )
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
        background_tasks=background_tasks,
    )
    with pytest.raises(InvoiceError):
        await update_invoice_amount_by_id(
            db, tenant_id=tenant.id, invoice_id=invoice.id, amount=amount("999"), actor_user_id=admin_user.id
        )


async def test_admin_manual_payment_is_paid_immediately(db, tenant, child, admin_user, background_tasks):
    invoice = await _create_invoice(db, tenant=tenant, child=child, admin_user=admin_user, background_tasks=background_tasks)
    result = await record_manual_payment(
        db,
        tenant_id=tenant.id,
        invoice_id=invoice.id,
        role="tenant_admin",
        user_id=admin_user.id,
        method="cash",
        note="qo'lda",
        paid_date=None,
        background_tasks=background_tasks,
    )
    assert result.status == "paid"

    payments = await list_payments_for_invoice(db, invoice_id=invoice.id)
    assert len(payments) == 1
    assert payments[0].status == "paid"
    assert payments[0].perform_time_ms is not None


async def test_teacher_manual_payment_awaits_confirmation(db, tenant, child, teacher_user, admin_user, background_tasks):
    invoice = await _create_invoice(db, tenant=tenant, child=child, admin_user=admin_user, background_tasks=background_tasks)
    result = await record_manual_payment(
        db,
        tenant_id=tenant.id,
        invoice_id=invoice.id,
        role="teacher",
        user_id=teacher_user.id,
        method="cash",
        note=None,
        paid_date=None,
        background_tasks=background_tasks,
    )
    assert result.status == "pending_confirmation"

    payments = await list_payments_for_invoice(db, invoice_id=invoice.id)
    assert payments[0].status == "pending_review"


async def test_teacher_cannot_record_payment_for_child_outside_their_group(db, tenant, child, admin_user, background_tasks):
    from tests.conftest import make_user

    other_teacher = await make_user(db, tenant_id=tenant.id, role="teacher", phone="998901000001")
    invoice = await _create_invoice(db, tenant=tenant, child=child, admin_user=admin_user, background_tasks=background_tasks)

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
            background_tasks=background_tasks,
        )


async def test_confirm_manual_payment_transitions_to_paid(db, tenant, child, teacher_user, admin_user, background_tasks):
    invoice = await _create_invoice(db, tenant=tenant, child=child, admin_user=admin_user, background_tasks=background_tasks)
    await record_manual_payment(
        db,
        tenant_id=tenant.id,
        invoice_id=invoice.id,
        role="teacher",
        user_id=teacher_user.id,
        method="cash",
        note=None,
        paid_date=None,
        background_tasks=background_tasks,
    )

    confirmed = await confirm_manual_payment(
        db,
        tenant_id=tenant.id,
        invoice_id=invoice.id,
        actor_user_id=admin_user.id,
        background_tasks=background_tasks,
    )
    assert confirmed.status == "paid"

    payments = await list_payments_for_invoice(db, invoice_id=invoice.id)
    assert payments[0].status == "paid"


async def test_confirm_manual_payment_fails_when_not_pending_confirmation(db, tenant, child, admin_user, background_tasks):
    invoice = await _create_invoice(db, tenant=tenant, child=child, admin_user=admin_user, background_tasks=background_tasks)
    with pytest.raises(InvoiceError):
        await confirm_manual_payment(
            db,
            tenant_id=tenant.id,
            invoice_id=invoice.id,
            actor_user_id=admin_user.id,
            background_tasks=background_tasks,
        )


async def test_reject_manual_payment_returns_invoice_to_pending(db, tenant, child, teacher_user, admin_user, background_tasks):
    invoice = await _create_invoice(db, tenant=tenant, child=child, admin_user=admin_user, background_tasks=background_tasks)
    await record_manual_payment(
        db,
        tenant_id=tenant.id,
        invoice_id=invoice.id,
        role="teacher",
        user_id=teacher_user.id,
        method="cash",
        note=None,
        paid_date=None,
        background_tasks=background_tasks,
    )

    rejected = await reject_manual_payment(
        db, tenant_id=tenant.id, invoice_id=invoice.id, comment="notogri", actor_user_id=admin_user.id
    )
    assert rejected.status == "pending"

    payments = await list_payments_for_invoice(db, invoice_id=invoice.id)
    assert payments[0].status == "rejected"
    assert payments[0].review_comment == "notogri"


async def test_invoices_list_respects_limit(db, tenant, child, admin_user, background_tasks):
    for period in ("2026-01", "2026-02", "2026-03"):
        await _create_invoice(db, tenant=tenant, child=child, admin_user=admin_user, background_tasks=background_tasks, period=period)

    limited = await get_invoices_for_claims(db, tenant_id=tenant.id, role="tenant_admin", user_id=admin_user.id, limit=1)
    assert len(limited) == 1

    all_invoices = await get_invoices_for_claims(db, tenant_id=tenant.id, role="tenant_admin", user_id=admin_user.id)
    assert len(all_invoices) == 3


async def test_invoices_list_filters_by_period_regardless_of_default_limit(
    db, tenant, group, admin_user, background_tasks
):
    from app.modules.children.models import Child

    # Har biri bitta oy uchun invoysi bo'lgan default limitdan (200) ko'proq bola —
    # eski oyni server tomonida filtrlamasak, ular natijadan tushib qolishi kerak edi.
    children = []
    for i in range(3):
        c = Child(tenant_id=tenant.id, group_id=group.id, first_name="Bola", last_name=str(i))
        db.add(c)
        children.append(c)
    await db.commit()

    for c in children:
        await _create_invoice(
            db, tenant=tenant, child=c, admin_user=admin_user, background_tasks=background_tasks, period="2026-01"
        )
        await _create_invoice(
            db, tenant=tenant, child=c, admin_user=admin_user, background_tasks=background_tasks, period="2026-02"
        )

    january = await get_invoices_for_claims(
        db, tenant_id=tenant.id, role="tenant_admin", user_id=admin_user.id, period="2026-01"
    )
    assert len(january) == 3
    assert all(inv.period == "2026-01" for inv in january)


async def test_invoices_list_filters_by_child_id(db, tenant, group, admin_user, background_tasks):
    from app.modules.children.models import Child

    child_a = Child(tenant_id=tenant.id, group_id=group.id, first_name="A", last_name="Bola")
    child_b = Child(tenant_id=tenant.id, group_id=group.id, first_name="B", last_name="Bola")
    db.add_all([child_a, child_b])
    await db.commit()

    await _create_invoice(db, tenant=tenant, child=child_a, admin_user=admin_user, background_tasks=background_tasks)
    await _create_invoice(db, tenant=tenant, child=child_b, admin_user=admin_user, background_tasks=background_tasks)

    only_a = await get_invoices_for_claims(
        db, tenant_id=tenant.id, role="tenant_admin", user_id=admin_user.id, child_id=child_a.id
    )
    assert len(only_a) == 1
    assert only_a[0].child_id == child_a.id


async def test_teacher_cannot_use_child_id_filter_to_see_other_group_invoices(
    db, tenant, group, teacher_user, admin_user, background_tasks
):
    from app.modules.children.models import Child

    other_group = await create_group(db, tenant_id=tenant.id, name="Boshqa guruh", age_range=None)
    outside_child = Child(tenant_id=tenant.id, group_id=other_group.id, first_name="Chet", last_name="Bola")
    db.add(outside_child)
    await db.commit()

    await _create_invoice(
        db, tenant=tenant, child=outside_child, admin_user=admin_user, background_tasks=background_tasks
    )

    result = await get_invoices_for_claims(
        db, tenant_id=tenant.id, role="teacher", user_id=teacher_user.id, child_id=outside_child.id
    )
    assert result == []


async def test_record_manual_payment_fails_when_invoice_not_pending(db, tenant, child, admin_user, background_tasks):
    invoice = await _create_invoice(db, tenant=tenant, child=child, admin_user=admin_user, background_tasks=background_tasks)
    await cancel_invoice_by_id(
        db, tenant_id=tenant.id, invoice_id=invoice.id, comment="bekor", actor_user_id=admin_user.id
    )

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
            background_tasks=background_tasks,
        )


async def test_pagination_does_not_drop_or_repeat_rows(db, tenant, child):
    """Bir davrda bir nechta invoys bo'lganda sahifalash barqaror bo'lishi kerak.

    Faqat `period` bo'yicha saralashda bir xil davrdagi qatorlar tartibi
    Postgres ixtiyorida qoladi — sahifalar orasida bir qator ikki marta chiqib,
    boshqasi tushib qolishi mumkin edi.
    """
    from app.modules.invoices.repository import create_invoice, list_invoices

    for index in range(10):
        await create_invoice(
            db,
            tenant_id=tenant.id,
            child_id=child.id,
            period="2026-08",  # hammasi BIR XIL davrda
            amount=amount("100000"),
            comment=f"#{index}",
        )
    await db.commit()

    seen: list = []
    for offset in range(0, 10, 3):
        page = await list_invoices(db, tenant_id=tenant.id, limit=3, offset=offset)
        seen.extend(inv.id for inv in page)

    assert len(seen) == 10
    assert len(set(seen)) == 10, "sahifalar orasida qator takrorlangan yoki tushib qolgan"
