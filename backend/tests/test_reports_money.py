"""Hisobotlardagi pul yig'indilari uchun testlar.

Bu yerda bitta aniq xato qamrab olinadi: to'lovlar yig'indisi Payment.amount
bo'yicha hisoblanishi kerak, Invoice.amount bo'yicha emas. Bo'lib to'langanda
farq darhol ko'rinadi — 1 000 000 lik invoysdan 400 000 to'lansa, dashboard
400 000 ko'rsatishi kerak, 1 000 000 emas.
"""

from datetime import datetime, timezone
from decimal import Decimal

from app.modules.invoices.repository import (
    apply_payment_to_invoice,
    create_invoice,
    create_payment,
)
from app.modules.reports.service import TASHKENT_TZ, get_period_summary
from app.modules.tenants.repository import sum_platform_revenue


def _now_ms() -> int:
    return int(datetime.now(timezone.utc).timestamp() * 1000)


async def _pay(db, invoice, amount: Decimal, *, key: str):
    payment = await create_payment(
        db,
        invoice_id=invoice.id,
        amount=amount,
        gateway="cash",
        external_id=None,
        status="paid",
        idempotency_key=key,
    )
    payment.perform_time_ms = _now_ms()
    await apply_payment_to_invoice(db, invoice=invoice, amount=amount)
    await db.commit()
    return payment


async def test_today_summary_counts_paid_amount_not_invoice_amount(db, tenant, group, child):
    """Qisman to'langan invoysdan faqat to'langan qismi hisobga olinishi kerak."""
    period = datetime.now(TASHKENT_TZ).strftime("%Y-%m")
    invoice = await create_invoice(
        db, tenant_id=tenant.id, child_id=child.id, period=period, amount=Decimal("1000000")
    )
    await db.commit()
    await _pay(db, invoice, Decimal("400000"), key="partial-report-1")

    summary = await get_period_summary(db, tenant_id=tenant.id)

    assert summary.total_payment == Decimal("400000"), (
        "Dashboard invoysning to'liq qiymatini emas, to'langan summani ko'rsatishi kerak"
    )


async def test_today_summary_sums_several_partial_payments(db, tenant, group, child):
    period = datetime.now(TASHKENT_TZ).strftime("%Y-%m")
    invoice = await create_invoice(
        db, tenant_id=tenant.id, child_id=child.id, period=period, amount=Decimal("1000000")
    )
    await db.commit()
    await _pay(db, invoice, Decimal("300000"), key="partial-report-2a")
    await _pay(db, invoice, Decimal("250000"), key="partial-report-2b")

    summary = await get_period_summary(db, tenant_id=tenant.id)

    # Ilgari bu 2 000 000 chiqardi: har bir to'lov uchun invoys qiymati qo'shilardi
    assert summary.total_payment == Decimal("550000")


async def test_today_summary_matches_across_several_invoices(db, tenant, group, child):
    """Foydalanuvchi bildirgan holat: uchta to'liq va bitta yarim to'lov."""
    period = datetime.now(TASHKENT_TZ).strftime("%Y-%m")
    amounts = [Decimal("1000"), Decimal("1000"), Decimal("1000")]
    for index, value in enumerate(amounts):
        invoice = await create_invoice(
            db, tenant_id=tenant.id, child_id=child.id, period=f"{period}", amount=value
        )
        await db.commit()
        await _pay(db, invoice, value, key=f"full-{index}")

    half = await create_invoice(
        db, tenant_id=tenant.id, child_id=child.id, period=period, amount=Decimal("1000")
    )
    await db.commit()
    await _pay(db, half, Decimal("500"), key="half-1")

    summary = await get_period_summary(db, tenant_id=tenant.id)

    # 1000 + 1000 + 1000 + 500 = 3500 (ilgari 4000 chiqardi)
    assert summary.total_payment == Decimal("3500")


async def test_platform_revenue_counts_paid_amount(db, tenant, child):
    """Super-admin ko'radigan platforma daromadi ham to'langan summa bo'yicha."""
    invoice = await create_invoice(
        db, tenant_id=tenant.id, child_id=child.id, period="2026-07", amount=Decimal("2000000")
    )
    await db.commit()
    await _pay(db, invoice, Decimal("750000"), key="platform-1")

    now = _now_ms()
    revenue = await sum_platform_revenue(db, ms_from=now - 60_000, ms_to=now + 60_000)

    assert revenue == Decimal("750000")


async def test_rejected_payment_is_not_counted(db, tenant, group, child):
    period = datetime.now(TASHKENT_TZ).strftime("%Y-%m")
    invoice = await create_invoice(
        db, tenant_id=tenant.id, child_id=child.id, period=period, amount=Decimal("500000")
    )
    await db.commit()

    payment = await create_payment(
        db,
        invoice_id=invoice.id,
        amount=Decimal("500000"),
        gateway="cash",
        external_id=None,
        status="rejected",
        idempotency_key="rejected-1",
    )
    payment.perform_time_ms = _now_ms()
    await db.commit()

    summary = await get_period_summary(db, tenant_id=tenant.id)

    assert summary.total_payment == Decimal("0")
