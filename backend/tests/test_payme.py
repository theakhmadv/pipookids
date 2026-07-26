"""Payme JSON-RPC webhook'i uchun testlar.

Bu — tizimdagi pul aylanadigan yagona tashqi integratsiya, shu sababli har bir
metodning asosiy yo'li va idempotentligi qamrab olinadi.
"""

import uuid
from decimal import Decimal

import pytest

from app.modules.invoices.payme_schemas import (
    ERR_INCORRECT_AMOUNT,
    ERR_INVOICE_ALREADY_PAID,
    ERR_INVOICE_CANCELLED,
    ERR_INVOICE_HAS_PENDING_TRANSACTION,
    ERR_INVOICE_NOT_FOUND,
    ERR_TRANSACTION_NOT_FOUND,
    ERR_UNABLE_TO_PERFORM,
    PaymeError,
)
from app.modules.invoices.payme_service import (
    cancel_transaction,
    check_perform_transaction,
    check_transaction,
    create_transaction,
    perform_transaction,
    to_tiyin,
)
from app.modules.invoices.repository import create_invoice, get_invoice_by_id_only

AMOUNT = Decimal("450000")


async def _make_invoice(db, tenant, child, *, amount: Decimal = AMOUNT, status: str = "pending"):
    invoice = await create_invoice(
        db, tenant_id=tenant.id, child_id=child.id, period="2026-05", amount=amount
    )
    invoice.status = status
    await db.commit()
    return invoice


def _account(invoice, *, amount: Decimal | None = None) -> dict:
    return {
        "account": {"invoice_id": str(invoice.id)},
        "amount": to_tiyin(amount if amount is not None else invoice.amount),
    }


# --- CheckPerformTransaction -------------------------------------------------


async def test_check_perform_allows_pending_invoice(db, tenant, child):
    invoice = await _make_invoice(db, tenant, child)

    result = await check_perform_transaction(db, _account(invoice))

    assert result["allow"] is True
    # Fiskal rekvizitlar Payme talab qiladigan shaklda qaytishi kerak
    assert result["detail"]["items"][0]["price"] == to_tiyin(AMOUNT)


async def test_check_perform_rejects_unknown_invoice(db):
    with pytest.raises(PaymeError) as exc:
        await check_perform_transaction(
            db, {"account": {"invoice_id": str(uuid.uuid4())}, "amount": to_tiyin(AMOUNT)}
        )
    assert exc.value.code == ERR_INVOICE_NOT_FOUND


async def test_check_perform_rejects_malformed_invoice_id(db):
    with pytest.raises(PaymeError) as exc:
        await check_perform_transaction(db, {"account": {"invoice_id": "not-a-uuid"}, "amount": 1})
    assert exc.value.code == ERR_INVOICE_NOT_FOUND


async def test_check_perform_rejects_amount_above_invoice(db, tenant, child):
    """Invoysdan katta summa rad etiladi. Kichikroq summa endi qonuniy —
    invoys bo'lib to'lanishi mumkin (test_partial_payments.py ga qarang)."""
    invoice = await _make_invoice(db, tenant, child)

    with pytest.raises(PaymeError) as exc:
        await check_perform_transaction(db, _account(invoice, amount=AMOUNT + Decimal("1")))
    assert exc.value.code == ERR_INCORRECT_AMOUNT


async def test_check_perform_rejects_paid_invoice(db, tenant, child):
    invoice = await _make_invoice(db, tenant, child, status="paid")

    with pytest.raises(PaymeError) as exc:
        await check_perform_transaction(db, _account(invoice))
    assert exc.value.code == ERR_INVOICE_ALREADY_PAID


async def test_check_perform_rejects_cancelled_invoice(db, tenant, child):
    invoice = await _make_invoice(db, tenant, child, status="cancelled")

    with pytest.raises(PaymeError) as exc:
        await check_perform_transaction(db, _account(invoice))
    assert exc.value.code == ERR_INVOICE_CANCELLED


# --- CreateTransaction -------------------------------------------------------


async def test_create_transaction_returns_pending_state(db, tenant, child):
    invoice = await _make_invoice(db, tenant, child)

    result = await create_transaction(db, {"id": "txn-1", **_account(invoice), "time": 1700000000000})

    assert result["state"] == 1
    assert result["create_time"] > 0


async def test_create_transaction_is_idempotent(db, tenant, child):
    invoice = await _make_invoice(db, tenant, child)
    params = {"id": "txn-2", **_account(invoice), "time": 1700000000000}

    first = await create_transaction(db, params)
    second = await create_transaction(db, params)

    # Payme so'rovni qayta yuborsa, o'sha tranzaksiya qaytishi kerak — yangisi emas
    assert first["transaction"] == second["transaction"]
    assert first["create_time"] == second["create_time"]


async def test_create_second_transaction_for_same_invoice_is_rejected(db, tenant, child):
    invoice = await _make_invoice(db, tenant, child)
    await create_transaction(db, {"id": "txn-3a", **_account(invoice), "time": 1700000000000})

    with pytest.raises(PaymeError) as exc:
        await create_transaction(db, {"id": "txn-3b", **_account(invoice), "time": 1700000000001})
    assert exc.value.code == ERR_INVOICE_HAS_PENDING_TRANSACTION


async def test_create_transaction_rejects_amount_above_invoice(db, tenant, child):
    invoice = await _make_invoice(db, tenant, child)

    with pytest.raises(PaymeError) as exc:
        await create_transaction(
            db,
            {"id": "txn-4", **_account(invoice, amount=AMOUNT + Decimal("1")), "time": 1700000000000},
        )
    assert exc.value.code == ERR_INCORRECT_AMOUNT


# --- PerformTransaction ------------------------------------------------------


async def test_perform_transaction_marks_invoice_paid(db, tenant, child, background_tasks):
    invoice = await _make_invoice(db, tenant, child)
    await create_transaction(db, {"id": "txn-5", **_account(invoice), "time": 1700000000000})

    result = await perform_transaction(db, {"id": "txn-5"}, background_tasks=background_tasks)

    assert result["state"] == 2
    refreshed = await get_invoice_by_id_only(db, invoice_id=invoice.id)
    assert refreshed.status == "paid"


async def test_perform_transaction_is_idempotent(db, tenant, child, background_tasks):
    invoice = await _make_invoice(db, tenant, child)
    await create_transaction(db, {"id": "txn-6", **_account(invoice), "time": 1700000000000})

    first = await perform_transaction(db, {"id": "txn-6"}, background_tasks=background_tasks)
    second = await perform_transaction(db, {"id": "txn-6"}, background_tasks=background_tasks)

    # Ikki marta to'lov qayd etilmasligi kerak — perform_time o'zgarmaydi
    assert first["perform_time"] == second["perform_time"]
    assert second["state"] == 2


async def test_perform_unknown_transaction_is_rejected(db, background_tasks):
    with pytest.raises(PaymeError) as exc:
        await perform_transaction(db, {"id": "yo'q-tranzaksiya"}, background_tasks=background_tasks)
    assert exc.value.code == ERR_TRANSACTION_NOT_FOUND


async def test_perform_cancelled_transaction_is_rejected(db, tenant, child, background_tasks):
    invoice = await _make_invoice(db, tenant, child)
    await create_transaction(db, {"id": "txn-7", **_account(invoice), "time": 1700000000000})
    await cancel_transaction(db, {"id": "txn-7", "reason": 3})

    with pytest.raises(PaymeError) as exc:
        await perform_transaction(db, {"id": "txn-7"}, background_tasks=background_tasks)
    assert exc.value.code == ERR_UNABLE_TO_PERFORM


# --- CancelTransaction -------------------------------------------------------


async def test_cancel_pending_transaction_returns_state_minus_one(db, tenant, child):
    invoice = await _make_invoice(db, tenant, child)
    await create_transaction(db, {"id": "txn-8", **_account(invoice), "time": 1700000000000})

    result = await cancel_transaction(db, {"id": "txn-8", "reason": 3})

    assert result["state"] == -1
    refreshed = await get_invoice_by_id_only(db, invoice_id=invoice.id)
    assert refreshed.status == "pending"


async def test_cancel_performed_transaction_returns_state_minus_two(db, tenant, child, background_tasks):
    invoice = await _make_invoice(db, tenant, child)
    await create_transaction(db, {"id": "txn-9", **_account(invoice), "time": 1700000000000})
    await perform_transaction(db, {"id": "txn-9"}, background_tasks=background_tasks)

    result = await cancel_transaction(db, {"id": "txn-9", "reason": 5})

    # Bajarilgan tranzaksiyani bekor qilish -2 holatini beradi va invoys qayta
    # to'lanmagan holatga qaytadi
    assert result["state"] == -2
    refreshed = await get_invoice_by_id_only(db, invoice_id=invoice.id)
    assert refreshed.status == "pending"


async def test_cancel_transaction_is_idempotent(db, tenant, child):
    invoice = await _make_invoice(db, tenant, child)
    await create_transaction(db, {"id": "txn-10", **_account(invoice), "time": 1700000000000})

    first = await cancel_transaction(db, {"id": "txn-10", "reason": 3})
    second = await cancel_transaction(db, {"id": "txn-10", "reason": 3})

    assert first["cancel_time"] == second["cancel_time"]
    assert second["state"] == -1


# --- CheckTransaction --------------------------------------------------------


async def test_check_transaction_reports_current_state(db, tenant, child, background_tasks):
    invoice = await _make_invoice(db, tenant, child)
    await create_transaction(db, {"id": "txn-11", **_account(invoice), "time": 1700000000000})
    await perform_transaction(db, {"id": "txn-11"}, background_tasks=background_tasks)

    result = await check_transaction(db, {"id": "txn-11"})

    assert result["state"] == 2
    assert result["perform_time"] > 0
    assert result["cancel_time"] == 0


async def test_check_unknown_transaction_is_rejected(db):
    with pytest.raises(PaymeError) as exc:
        await check_transaction(db, {"id": "yo'q"})
    assert exc.value.code == ERR_TRANSACTION_NOT_FOUND
