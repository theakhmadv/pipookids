import base64
import time
import uuid
from decimal import Decimal

from fastapi import BackgroundTasks
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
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
from app.modules.invoices.repository import (
    create_payment,
    delete_reminders_for_invoice,
    get_invoice_by_id_only,
    get_payment_by_idempotency_key,
    list_payments_for_invoice,
    list_payments_in_range,
    update_invoice_status,
)


def _now_ms() -> int:
    return int(time.time() * 1000)


def to_tiyin(amount: Decimal) -> int:
    """So'mni tiyinga o'tkazadi — Payme summalarni tiyinda yuboradi/kutadi."""
    return int(Decimal(amount) * 100)


def build_checkout_url(*, invoice_id: uuid.UUID, amount: Decimal) -> str:
    params = f"m={settings.payme_merchant_id};ac.invoice_id={invoice_id};a={to_tiyin(amount)}"
    encoded = base64.b64encode(params.encode()).decode()
    return f"{settings.payme_checkout_base_url}/{encoded}"


async def _get_invoice_from_account(db: AsyncSession, params: dict, *, for_update: bool = False):
    account = params.get("account") or {}
    invoice_id_raw = account.get("invoice_id")
    if not invoice_id_raw:
        raise PaymeError(ERR_INVOICE_NOT_FOUND, "Invoys topilmadi", "Счёт не найден", "Invoice not found")
    try:
        invoice_id = uuid.UUID(str(invoice_id_raw))
    except ValueError as exc:
        raise PaymeError(ERR_INVOICE_NOT_FOUND, "Invoys topilmadi", "Счёт не найден", "Invoice not found") from exc

    invoice = await get_invoice_by_id_only(db, invoice_id=invoice_id, for_update=for_update)
    if invoice is None:
        raise PaymeError(ERR_INVOICE_NOT_FOUND, "Invoys topilmadi", "Счёт не найден", "Invoice not found")
    return invoice


def _check_amount(invoice, amount: int | None) -> None:
    if amount is None or int(amount) != to_tiyin(invoice.amount):
        raise PaymeError(ERR_INCORRECT_AMOUNT, "Summa noto'g'ri", "Неверная сумма", "Incorrect amount")


# Buxgalter tasdiqlagan fiskal chek rekvizitlari (tasnif.soliq.uz), QQSsiz xizmat sifatida
FISCAL_ITEM_CODE = "11199008018000000"
FISCAL_PACKAGE_CODE = "1506604"
FISCAL_UNITS = 113  # tasnif.soliq.uz: unitId 113 — so'm
FISCAL_VAT_PERCENT = 0


def _build_fiscal_detail(invoice) -> dict:
    return {
        "receipt_type": 0,
        "items": [
            {
                "title": f"Bog'cha uchun to'lov — {invoice.period}",
                "price": to_tiyin(invoice.amount),
                "count": 1,
                "code": FISCAL_ITEM_CODE,
                "package_code": FISCAL_PACKAGE_CODE,
                "units": FISCAL_UNITS,
                "vat_percent": FISCAL_VAT_PERCENT,
            }
        ],
    }


async def check_perform_transaction(db: AsyncSession, params: dict) -> dict:
    invoice = await _get_invoice_from_account(db, params)
    if invoice.status == "paid":
        raise PaymeError(
            ERR_INVOICE_ALREADY_PAID, "Invoys allaqachon to'langan", "Счёт уже оплачен", "Invoice already paid"
        )
    if invoice.status == "cancelled":
        raise PaymeError(
            ERR_INVOICE_CANCELLED, "Invoys bekor qilingan", "Счёт отменён", "Invoice cancelled"
        )
    _check_amount(invoice, params.get("amount"))
    return {"allow": True, "detail": _build_fiscal_detail(invoice)}


async def create_transaction(db: AsyncSession, params: dict) -> dict:
    payme_id = params.get("id")
    if not payme_id:
        raise PaymeError(-32602, "id parametri kerak", "Требуется параметр id", "id parameter required")

    existing = await get_payment_by_idempotency_key(db, idempotency_key=payme_id)
    if existing is not None:
        if existing.payme_state != 1:
            raise PaymeError(
                ERR_UNABLE_TO_PERFORM,
                "Tranzaksiya holati mos kelmaydi",
                "Неверное состояние транзакции",
                "Invalid transaction state",
            )
        return {"create_time": existing.create_time_ms, "transaction": str(existing.id), "state": existing.payme_state}

    invoice = await _get_invoice_from_account(db, params, for_update=True)
    if invoice.status == "paid":
        raise PaymeError(
            ERR_INVOICE_ALREADY_PAID, "Invoys allaqachon to'langan", "Счёт уже оплачен", "Invoice already paid"
        )
    if invoice.status == "cancelled":
        raise PaymeError(
            ERR_INVOICE_CANCELLED, "Invoys bekor qilingan", "Счёт отменён", "Invoice cancelled"
        )
    _check_amount(invoice, params.get("amount"))

    # invoice qatori yuqorida FOR UPDATE bilan qulflangan — shu tufayli shu invoys uchun
    # bir vaqtda kelgan ikkita CreateTransaction so'rovi ketma-ket ishlaydi va ikkalasi
    # ham "kutilayotgan tranzaksiya yo'q" holatini ko'rib, ikkita to'lov yaratolmaydi.
    other_payments = await list_payments_for_invoice(db, invoice_id=invoice.id)
    if any(p.payme_state == 1 for p in other_payments):
        raise PaymeError(
            ERR_INVOICE_HAS_PENDING_TRANSACTION,
            "Ushbu invoys uchun boshqa tranzaksiya kutilmoqda",
            "По этому счёту уже есть транзакция в ожидании",
            "Another transaction is already pending for this invoice",
        )

    now = _now_ms()
    payment = await create_payment(
        db,
        invoice_id=invoice.id,
        gateway="payme",
        external_id=payme_id,
        status="pending",
        idempotency_key=payme_id,
    )
    payment.payme_time = params.get("time")
    payment.create_time_ms = now
    payment.payme_state = 1
    await db.commit()

    return {"create_time": now, "transaction": str(payment.id), "state": 1}


async def perform_transaction(db: AsyncSession, params: dict, *, background_tasks: BackgroundTasks) -> dict:
    payment = await get_payment_by_idempotency_key(db, idempotency_key=params.get("id"), for_update=True)
    if payment is None:
        raise PaymeError(
            ERR_TRANSACTION_NOT_FOUND, "Tranzaksiya topilmadi", "Транзакция не найдена", "Transaction not found"
        )

    if payment.payme_state == 2:
        return {"transaction": str(payment.id), "perform_time": payment.perform_time_ms, "state": 2}

    if payment.payme_state != 1:
        raise PaymeError(
            ERR_UNABLE_TO_PERFORM,
            "Tranzaksiyani bajarib bo'lmaydi",
            "Невозможно выполнить транзакцию",
            "Unable to perform transaction",
        )

    now = _now_ms()
    payment.payme_state = 2
    payment.perform_time_ms = now
    payment.status = "paid"

    invoice = await get_invoice_by_id_only(db, invoice_id=payment.invoice_id, for_update=True)
    if invoice is not None:
        await update_invoice_status(db, invoice=invoice, status="paid")
        await delete_reminders_for_invoice(db, invoice_id=invoice.id)

    await db.commit()

    if invoice is not None:
        from app.modules.invoices.notifications import notify_invoice_paid_background

        background_tasks.add_task(notify_invoice_paid_background, invoice_id=invoice.id, method="payme")

    return {"transaction": str(payment.id), "perform_time": now, "state": 2}


async def cancel_transaction(db: AsyncSession, params: dict) -> dict:
    payment = await get_payment_by_idempotency_key(db, idempotency_key=params.get("id"), for_update=True)
    if payment is None:
        raise PaymeError(
            ERR_TRANSACTION_NOT_FOUND, "Tranzaksiya topilmadi", "Транзакция не найдена", "Transaction not found"
        )

    if payment.payme_state in (-1, -2):
        return {"transaction": str(payment.id), "cancel_time": payment.cancel_time_ms, "state": payment.payme_state}

    now = _now_ms()
    new_state = -2 if payment.payme_state == 2 else -1
    payment.payme_state = new_state
    payment.cancel_time_ms = now
    payment.cancel_reason = params.get("reason")
    payment.status = "cancelled"

    invoice = await get_invoice_by_id_only(db, invoice_id=payment.invoice_id, for_update=True)
    if invoice is not None:
        await update_invoice_status(db, invoice=invoice, status="pending")

    await db.commit()
    return {"transaction": str(payment.id), "cancel_time": now, "state": new_state}


async def check_transaction(db: AsyncSession, params: dict) -> dict:
    payment = await get_payment_by_idempotency_key(db, idempotency_key=params.get("id"))
    if payment is None:
        raise PaymeError(
            ERR_TRANSACTION_NOT_FOUND, "Tranzaksiya topilmadi", "Транзакция не найдена", "Transaction not found"
        )

    return {
        "create_time": payment.create_time_ms or 0,
        "perform_time": payment.perform_time_ms or 0,
        "cancel_time": payment.cancel_time_ms or 0,
        "transaction": str(payment.id),
        "state": payment.payme_state,
        "reason": payment.cancel_reason,
    }


async def get_statement(db: AsyncSession, params: dict) -> dict:
    from_ms = int(params.get("from", 0))
    to_ms = int(params.get("to", 0))
    rows = await list_payments_in_range(db, from_ms=from_ms, to_ms=to_ms)

    transactions = [
        {
            "id": payment.idempotency_key,
            "time": payment.payme_time,
            "amount": to_tiyin(amount),
            "account": {"invoice_id": str(payment.invoice_id)},
            "create_time": payment.create_time_ms or 0,
            "perform_time": payment.perform_time_ms or 0,
            "cancel_time": payment.cancel_time_ms or 0,
            "transaction": str(payment.id),
            "state": payment.payme_state,
            "reason": payment.cancel_reason,
        }
        for payment, amount in rows
    ]
    return {"transactions": transactions}
