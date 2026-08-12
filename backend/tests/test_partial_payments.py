"""Bo'lib to'lash uchun testlar.

Asosiy invariant: invoice.paid_amount har doim tasdiqlangan to'lovlar
yig'indisiga teng bo'lishi kerak, va qoldiq hech qachon manfiy bo'lmasligi kerak.
"""

from datetime import date
from decimal import Decimal

import pytest

from app.modules.invoices.payme_schemas import ERR_INCORRECT_AMOUNT, ERR_UNABLE_TO_PERFORM, PaymeError
from app.modules.invoices.payme_service import (
    cancel_transaction,
    check_perform_transaction,
    create_transaction,
    perform_transaction,
    to_tiyin,
)
from app.modules.invoices.repository import (
    create_invoice,
    get_invoice_by_id_only,
    list_payments_for_invoice,
    remaining_amount,
)
from app.modules.invoices.service import (
    InvoiceError,
    cancel_invoice_by_id,
    confirm_manual_payment,
    get_invoice_detail,
    get_invoices_for_claims,
    record_manual_payment,
    reject_manual_payment,
)

TOTAL = Decimal("2000000")


async def _invoice(db, tenant, child, *, amount: Decimal = TOTAL):
    inv = await create_invoice(
        db, tenant_id=tenant.id, child_id=child.id, period="2026-09", amount=amount, source="bulk"
    )
    await db.commit()
    return inv


async def _assert_balance_matches_payments(db, invoice) -> None:
    payments = await list_payments_for_invoice(db, invoice_id=invoice.id)
    expected = sum((Decimal(p.amount) for p in payments if p.status == "paid"), Decimal("0"))
    assert Decimal(invoice.paid_amount) == expected, "paid_amount to'lovlar yig'indisiga teng emas"


# --- Naqd/bank (qo'lda) qisman to'lovlar ------------------------------------


async def test_admin_partial_cash_payment_leaves_remaining(db, tenant, child, admin_user, background_tasks):
    """2 000 000 invoysga 1 000 000 to'lansa, qoldiq 1 000 000 bo'lib qoladi."""
    invoice = await _invoice(db, tenant, child)

    result = await record_manual_payment(
        db,
        tenant_id=tenant.id,
        invoice_id=invoice.id,
        role="tenant_admin",
        user_id=admin_user.id,
        method="cash",
        note=None,
        paid_date=None,
        amount=Decimal("1000000"),
        background_tasks=background_tasks,
    )

    assert result.status == "partially_paid"
    assert Decimal(result.paid_amount) == Decimal("1000000")
    assert remaining_amount(result) == Decimal("1000000")
    await _assert_balance_matches_payments(db, result)


async def test_successive_partial_payments_close_the_invoice(db, tenant, child, admin_user, background_tasks):
    invoice = await _invoice(db, tenant, child)

    for part in [Decimal("500000"), Decimal("700000"), Decimal("800000")]:
        result = await record_manual_payment(
            db,
            tenant_id=tenant.id,
            invoice_id=invoice.id,
            role="tenant_admin",
            user_id=admin_user.id,
            method="cash",
            note=None,
            paid_date=None,
            amount=part,
            background_tasks=background_tasks,
        )

    assert result.status == "paid"
    assert remaining_amount(result) == 0
    await _assert_balance_matches_payments(db, result)


async def test_payment_larger_than_remaining_is_rejected(db, tenant, child, admin_user, background_tasks):
    invoice = await _invoice(db, tenant, child)

    with pytest.raises(InvoiceError, match="qoldiqdan"):
        await record_manual_payment(
            db,
            tenant_id=tenant.id,
            invoice_id=invoice.id,
            role="tenant_admin",
            user_id=admin_user.id,
            method="cash",
            note=None,
            paid_date=None,
            amount=TOTAL + Decimal("1"),
            background_tasks=background_tasks,
        )


async def test_amount_defaults_to_full_remaining(db, tenant, child, admin_user, background_tasks):
    """Summa ko'rsatilmasa — qolgan qarzning hammasi to'langan deb hisoblanadi."""
    invoice = await _invoice(db, tenant, child)

    result = await record_manual_payment(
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

    assert result.status == "paid"
    assert Decimal(result.paid_amount) == TOTAL


# --- Tarbiyachi qayd etgan to'lovni tasdiqlash/rad etish --------------------


async def test_teacher_partial_payment_counts_only_after_confirmation(
    db, tenant, child, teacher_user, admin_user, background_tasks
):
    invoice = await _invoice(db, tenant, child)

    await record_manual_payment(
        db,
        tenant_id=tenant.id,
        invoice_id=invoice.id,
        role="teacher",
        user_id=teacher_user.id,
        method="cash",
        note=None,
        paid_date=None,
        amount=Decimal("600000"),
        background_tasks=background_tasks,
    )
    # Tasdiqlanmagan to'lov hisobga olinmaydi
    assert Decimal(invoice.paid_amount) == 0
    assert invoice.status == "pending_confirmation"

    confirmed = await confirm_manual_payment(
        db,
        tenant_id=tenant.id,
        invoice_id=invoice.id,
        actor_user_id=admin_user.id,
        background_tasks=background_tasks,
    )

    assert confirmed.status == "partially_paid"
    assert Decimal(confirmed.paid_amount) == Decimal("600000")
    await _assert_balance_matches_payments(db, confirmed)


async def test_the_waiting_amount_is_the_receipt_not_the_whole_invoice(
    db, tenant, child, teacher_user, admin_user, background_tasks
):
    """412 000 lik hisobga 206 000 kelgan bo'lsa, kutayotgani 206 000.

    Ro'yxat va "tasdiqlanishi kutilmoqda" kartochkasi shu songa tayanadi.
    Busiz ular butun hisobni kutayotgan deb ko'rsatardi va admin nimani
    tasdiqlayotganini bilmasdi.
    """
    invoice = await _invoice(db, tenant, child, amount=Decimal("412000"))

    await record_manual_payment(
        db,
        tenant_id=tenant.id,
        invoice_id=invoice.id,
        role="teacher",
        user_id=teacher_user.id,
        method="bank_transfer",
        note=None,
        paid_date=date(2026, 9, 3),
        amount=Decimal("206000"),
        background_tasks=background_tasks,
    )

    detail = await get_invoice_detail(
        db, tenant_id=tenant.id, invoice_id=invoice.id, role="tenant_admin", user_id=admin_user.id
    )
    assert detail.pending_amount == Decimal("206000")
    assert detail.paid_amount == 0
    assert detail.status == "pending_confirmation"

    listed = await get_invoices_for_claims(
        db, tenant_id=tenant.id, role="tenant_admin", user_id=admin_user.id
    )
    assert next(i for i in listed if i.id == invoice.id).pending_amount == Decimal("206000")

    # Tasdiqlangach kutayotgan summa qolmaydi, pul esa hisobga o'tadi.
    await confirm_manual_payment(
        db,
        tenant_id=tenant.id,
        invoice_id=invoice.id,
        actor_user_id=admin_user.id,
        background_tasks=background_tasks,
    )
    after = await get_invoice_detail(
        db, tenant_id=tenant.id, invoice_id=invoice.id, role="tenant_admin", user_id=admin_user.id
    )
    assert after.pending_amount == 0
    assert after.paid_amount == Decimal("206000")
    assert after.status == "partially_paid"


async def test_an_admin_recorded_payment_waits_for_nobody(db, tenant, child, admin_user, background_tasks):
    """Admin o'zi qayd etganda kutadigan narsa yo'q — pul darhol hisobga o'tadi."""
    invoice = await _invoice(db, tenant, child, amount=Decimal("412000"))

    await record_manual_payment(
        db,
        tenant_id=tenant.id,
        invoice_id=invoice.id,
        role="tenant_admin",
        user_id=admin_user.id,
        method="bank_transfer",
        note=None,
        paid_date=date(2026, 9, 3),
        amount=Decimal("206000"),
        background_tasks=background_tasks,
    )

    detail = await get_invoice_detail(
        db, tenant_id=tenant.id, invoice_id=invoice.id, role="tenant_admin", user_id=admin_user.id
    )
    assert (detail.pending_amount, detail.paid_amount, detail.status) == (
        Decimal("0"),
        Decimal("206000"),
        "partially_paid",
    )


async def test_rejecting_payment_returns_to_previous_balance(
    db, tenant, child, teacher_user, admin_user, background_tasks
):
    invoice = await _invoice(db, tenant, child)

    # Avval admin 400 000 qayd etadi — bu hisobga olinadi
    await record_manual_payment(
        db,
        tenant_id=tenant.id,
        invoice_id=invoice.id,
        role="tenant_admin",
        user_id=admin_user.id,
        method="cash",
        note=None,
        paid_date=None,
        amount=Decimal("400000"),
        background_tasks=background_tasks,
    )
    # Keyin tarbiyachi yana 300 000 qayd etadi va admin uni rad etadi
    await record_manual_payment(
        db,
        tenant_id=tenant.id,
        invoice_id=invoice.id,
        role="teacher",
        user_id=teacher_user.id,
        method="cash",
        note=None,
        paid_date=None,
        amount=Decimal("300000"),
        background_tasks=background_tasks,
    )

    rejected = await reject_manual_payment(
        db,
        tenant_id=tenant.id,
        invoice_id=invoice.id,
        comment="Pul kelmadi",
        actor_user_id=admin_user.id,
    )

    # Rad etilgan summa hisobga olinmaydi, oldingi 400 000 joyida qoladi
    assert rejected.status == "partially_paid"
    assert Decimal(rejected.paid_amount) == Decimal("400000")
    await _assert_balance_matches_payments(db, rejected)


async def test_partially_paid_invoice_cannot_be_cancelled(db, tenant, child, admin_user, background_tasks):
    invoice = await _invoice(db, tenant, child)
    await record_manual_payment(
        db,
        tenant_id=tenant.id,
        invoice_id=invoice.id,
        role="tenant_admin",
        user_id=admin_user.id,
        method="cash",
        note=None,
        paid_date=None,
        amount=Decimal("100000"),
        background_tasks=background_tasks,
    )

    with pytest.raises(InvoiceError, match="to'langan"):
        await cancel_invoice_by_id(
            db,
            tenant_id=tenant.id,
            invoice_id=invoice.id,
            comment="Kerak emas",
            actor_user_id=admin_user.id,
        )


# --- Payme orqali qisman to'lov --------------------------------------------


async def test_payme_accepts_amount_below_total(db, tenant, child):
    invoice = await _invoice(db, tenant, child)

    result = await check_perform_transaction(
        db,
        {"account": {"invoice_id": str(invoice.id)}, "amount": to_tiyin(Decimal("750000"))},
    )

    assert result["allow"] is True
    # Fiskal chek to'lanayotgan summa uchun tuziladi, invoysning to'liq qiymati uchun emas
    assert result["detail"]["items"][0]["price"] == to_tiyin(Decimal("750000"))


async def test_payme_rejects_amount_above_remaining(db, tenant, child, admin_user, background_tasks):
    invoice = await _invoice(db, tenant, child)
    await record_manual_payment(
        db,
        tenant_id=tenant.id,
        invoice_id=invoice.id,
        role="tenant_admin",
        user_id=admin_user.id,
        method="cash",
        note=None,
        paid_date=None,
        amount=Decimal("1500000"),
        background_tasks=background_tasks,
    )

    # Qoldiq 500 000 — undan ko'p to'lashga urinish rad etiladi
    with pytest.raises(PaymeError) as exc:
        await check_perform_transaction(
            db,
            {"account": {"invoice_id": str(invoice.id)}, "amount": to_tiyin(Decimal("600000"))},
        )
    assert exc.value.code == ERR_INCORRECT_AMOUNT


async def test_payme_rejects_zero_amount(db, tenant, child):
    invoice = await _invoice(db, tenant, child)

    with pytest.raises(PaymeError) as exc:
        await check_perform_transaction(db, {"account": {"invoice_id": str(invoice.id)}, "amount": 0})
    assert exc.value.code == ERR_INCORRECT_AMOUNT


async def test_payme_partial_perform_updates_balance(db, tenant, child, background_tasks):
    invoice = await _invoice(db, tenant, child)
    params = {
        "id": "partial-1",
        "account": {"invoice_id": str(invoice.id)},
        "amount": to_tiyin(Decimal("800000")),
        "time": 1700000000000,
    }
    await create_transaction(db, params)
    await perform_transaction(db, {"id": "partial-1"}, background_tasks=background_tasks)

    refreshed = await get_invoice_by_id_only(db, invoice_id=invoice.id)
    assert refreshed.status == "partially_paid"
    assert Decimal(refreshed.paid_amount) == Decimal("800000")
    await _assert_balance_matches_payments(db, refreshed)


async def test_two_payme_payments_close_the_invoice(db, tenant, child, background_tasks):
    invoice = await _invoice(db, tenant, child)

    for key, amount in [("p1", Decimal("1200000")), ("p2", Decimal("800000"))]:
        await create_transaction(
            db,
            {
                "id": key,
                "account": {"invoice_id": str(invoice.id)},
                "amount": to_tiyin(amount),
                "time": 1700000000000,
            },
        )
        await perform_transaction(db, {"id": key}, background_tasks=background_tasks)

    refreshed = await get_invoice_by_id_only(db, invoice_id=invoice.id)
    assert refreshed.status == "paid"
    assert remaining_amount(refreshed) == 0
    await _assert_balance_matches_payments(db, refreshed)


async def test_cancelling_performed_payme_payment_restores_remaining(db, tenant, child, background_tasks):
    invoice = await _invoice(db, tenant, child)
    await create_transaction(
        db,
        {
            "id": "refund-1",
            "account": {"invoice_id": str(invoice.id)},
            "amount": to_tiyin(Decimal("900000")),
            "time": 1700000000000,
        },
    )
    await perform_transaction(db, {"id": "refund-1"}, background_tasks=background_tasks)
    await cancel_transaction(db, {"id": "refund-1", "reason": 5})

    refreshed = await get_invoice_by_id_only(db, invoice_id=invoice.id)
    assert Decimal(refreshed.paid_amount) == 0
    assert refreshed.status == "pending"
    await _assert_balance_matches_payments(db, refreshed)


async def test_cancelling_one_of_two_payments_keeps_the_other(db, tenant, child, background_tasks):
    """Bir necha qismdan biri qaytarilsa, qolganlari saqlanib qolishi kerak."""
    invoice = await _invoice(db, tenant, child)

    for key, amount in [("keep", Decimal("600000")), ("refund", Decimal("400000"))]:
        await create_transaction(
            db,
            {
                "id": key,
                "account": {"invoice_id": str(invoice.id)},
                "amount": to_tiyin(amount),
                "time": 1700000000000,
            },
        )
        await perform_transaction(db, {"id": key}, background_tasks=background_tasks)

    await cancel_transaction(db, {"id": "refund", "reason": 5})

    refreshed = await get_invoice_by_id_only(db, invoice_id=invoice.id)
    assert Decimal(refreshed.paid_amount) == Decimal("600000")
    assert refreshed.status == "partially_paid"
    await _assert_balance_matches_payments(db, refreshed)


async def test_payme_blocked_while_manual_payment_awaits_review(
    db, tenant, child, teacher_user, background_tasks
):
    """Qo'lda kiritilgan to'lov ko'rikda turganda onlayn to'lovga ruxsat berilmaydi —
    aks holda bitta qarz ikki marta to'lanib qolishi mumkin."""
    invoice = await _invoice(db, tenant, child)
    await record_manual_payment(
        db,
        tenant_id=tenant.id,
        invoice_id=invoice.id,
        role="teacher",
        user_id=teacher_user.id,
        method="cash",
        note=None,
        paid_date=None,
        amount=Decimal("500000"),
        background_tasks=background_tasks,
    )

    with pytest.raises(PaymeError) as exc:
        await check_perform_transaction(
            db,
            {"account": {"invoice_id": str(invoice.id)}, "amount": to_tiyin(Decimal("100000"))},
        )
    assert exc.value.code == ERR_UNABLE_TO_PERFORM


async def test_payme_can_pay_remainder_after_a_cash_payment(
    db, tenant, child, admin_user, background_tasks
):
    """Naqd qisman to'lovdan keyin qoldiq Payme orqali to'lanishi kerak.

    Naqd to'lovda payme_state ustuni to'ldirilib qolgan edi va Payme uni
    "kutilayotgan tranzaksiya" deb o'qirdi — CreateTransaction -31052 bilan rad
    etilardi, ya'ni bir marta naqd kiritilgan invoysni ota-ona umuman onlayn
    to'lay olmasdi.
    """
    invoice = await _invoice(db, tenant, child)
    await record_manual_payment(
        db,
        tenant_id=tenant.id,
        invoice_id=invoice.id,
        role="tenant_admin",
        user_id=admin_user.id,
        method="cash",
        note=None,
        paid_date=None,
        amount=Decimal("800000"),
        background_tasks=background_tasks,
    )

    payments = await list_payments_for_invoice(db, invoice_id=invoice.id)
    assert all(p.payme_state is None for p in payments), "naqd to'lovda payme_state to'ldirilmasligi kerak"

    created = await create_transaction(
        db,
        {
            "id": "after-cash",
            "account": {"invoice_id": str(invoice.id)},
            "amount": to_tiyin(Decimal("1200000")),
            "time": 1700000000000,
        },
    )
    assert created["state"] == 1

    await perform_transaction(db, {"id": "after-cash"}, background_tasks=background_tasks)

    refreshed = await get_invoice_by_id_only(db, invoice_id=invoice.id)
    assert Decimal(refreshed.paid_amount) == TOTAL
    assert refreshed.status == "paid"
    await _assert_balance_matches_payments(db, refreshed)


async def test_invoice_with_rejected_cash_payment_can_be_cancelled(
    db, tenant, child, admin_user, teacher_user, background_tasks
):
    """Rad etilgan naqd to'lov invoysni bekor qilishga to'sqinlik qilmasligi kerak.

    Rad etilgan to'lov ham payme_state=1 bilan yozilardi va bekor qilish
    "Payme orqali tranzaksiya kutilmoqda" xatosi bilan to'xtardi.
    """
    invoice = await _invoice(db, tenant, child)
    await record_manual_payment(
        db,
        tenant_id=tenant.id,
        invoice_id=invoice.id,
        role="teacher",
        user_id=teacher_user.id,
        method="cash",
        note=None,
        paid_date=None,
        amount=Decimal("300000"),
        background_tasks=background_tasks,
    )
    rejected = await reject_manual_payment(
        db, tenant_id=tenant.id, invoice_id=invoice.id, comment="xato kiritilgan", actor_user_id=admin_user.id
    )
    assert rejected.status == "pending"
    assert Decimal(rejected.paid_amount) == 0

    cancelled = await cancel_invoice_by_id(
        db, tenant_id=tenant.id, invoice_id=invoice.id, comment="bola ketdi", actor_user_id=admin_user.id
    )
    assert cancelled.status == "cancelled"
