import uuid
from decimal import Decimal

from sqlalchemy import delete as sa_delete
from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.sql import func

from app.modules.invoices.models import Invoice, InvoiceReminder, Payment


async def create_invoice(
    db: AsyncSession,
    *,
    tenant_id: uuid.UUID,
    child_id: uuid.UUID,
    period: str,
    amount: Decimal,
    comment: str | None = None,
    source: str = "manual",
) -> Invoice:
    invoice = Invoice(
        tenant_id=tenant_id,
        child_id=child_id,
        period=period,
        amount=amount,
        status="pending",
        comment=comment,
        source=source,
    )
    db.add(invoice)
    await db.flush()
    return invoice


async def get_invoice(
    db: AsyncSession, *, tenant_id: uuid.UUID, invoice_id: uuid.UUID, for_update: bool = False
) -> Invoice | None:
    query = select(Invoice).where(Invoice.id == invoice_id, Invoice.tenant_id == tenant_id)
    if for_update:
        query = query.with_for_update()
    result = await db.execute(query)
    return result.scalar_one_or_none()


async def get_invoice_by_id_only(
    db: AsyncSession, *, invoice_id: uuid.UUID, for_update: bool = False
) -> Invoice | None:
    """Tenant tekshiruvisiz — Payme webhook'i tenant kontekstisiz ishlaydi."""
    query = select(Invoice).where(Invoice.id == invoice_id)
    if for_update:
        query = query.with_for_update()
    result = await db.execute(query)
    return result.scalar_one_or_none()


async def list_invoices(
    db: AsyncSession,
    *,
    tenant_id: uuid.UUID,
    child_ids: list[uuid.UUID] | None = None,
    period: str | None = None,
    limit: int | None = None,
    offset: int = 0,
) -> list[Invoice]:
    query = select(Invoice).where(Invoice.tenant_id == tenant_id)
    if child_ids is not None:
        query = query.where(Invoice.child_id.in_(child_ids))
    if period is not None:
        query = query.where(Invoice.period == period)
    # Ikkinchi ustun tasodifiy emas: faqat `period` bo'yicha saralashda bir xil
    # davrdagi invoyslar tartibi Postgres ixtiyorida qoladi va sahifadan
    # sahifaga o'zgarishi mumkin — natijada bir qator ikki marta chiqib,
    # boshqasi umuman tushib qolishi mumkin.
    query = query.order_by(Invoice.period.desc(), Invoice.id).offset(offset)
    if limit is not None:
        query = query.limit(limit)
    result = await db.execute(query)
    return list(result.scalars().all())


def remaining_amount(invoice: Invoice) -> Decimal:
    """Invoys bo'yicha to'lanishi qolgan summa."""
    return Decimal(invoice.amount) - Decimal(invoice.paid_amount)


def status_for_balance(invoice: Invoice) -> str:
    """To'langan qismga qarab invoys holatini aniqlaydi.

    Bekor qilingan invoys holati o'zgarmaydi — unga to'lov qaytarilsa ham u
    bekor qilinganligicha qoladi.
    """
    if invoice.status == "cancelled":
        return "cancelled"
    if remaining_amount(invoice) <= 0:
        return "paid"
    if Decimal(invoice.paid_amount) > 0:
        return "partially_paid"
    return "pending"


async def apply_payment_to_invoice(db: AsyncSession, *, invoice: Invoice, amount: Decimal) -> Invoice:
    """To'langan summani invoysga qo'shadi va holatini yangilaydi.

    Pul hisobi faqat shu yerda va revert_payment_from_invoice'da o'zgaradi —
    shunda qoida bir joyda turadi va servislar orasida ikkiga bo'linib ketmaydi.
    """
    invoice.paid_amount = Decimal(invoice.paid_amount) + Decimal(amount)
    invoice.status = status_for_balance(invoice)
    await db.flush()
    return invoice


async def revert_payment_from_invoice(db: AsyncSession, *, invoice: Invoice, amount: Decimal) -> Invoice:
    """To'lov bekor qilinganda summani invoysdan ayiradi."""
    reverted = Decimal(invoice.paid_amount) - Decimal(amount)
    # Manfiy qoldiqqa tushib ketmaslik uchun — masalan, bir to'lov ikki marta
    # bekor qilinishga urinilsa.
    invoice.paid_amount = reverted if reverted > 0 else Decimal("0")
    invoice.status = status_for_balance(invoice)
    await db.flush()
    return invoice


async def update_invoice_amount(db: AsyncSession, *, invoice: Invoice, amount: Decimal) -> Invoice:
    invoice.amount = amount
    await db.flush()
    return invoice


async def cancel_invoice(db: AsyncSession, *, invoice: Invoice, comment: str) -> Invoice:
    invoice.status = "cancelled"
    invoice.cancel_comment = comment
    await db.flush()
    return invoice


async def create_payment(
    db: AsyncSession,
    *,
    invoice_id: uuid.UUID,
    amount: Decimal,
    gateway: str,
    external_id: str | None,
    status: str,
    idempotency_key: str,
    recorded_by: uuid.UUID | None = None,
    note: str | None = None,
) -> Payment:
    payment = Payment(
        invoice_id=invoice_id,
        amount=amount,
        gateway=gateway,
        external_id=external_id,
        status=status,
        idempotency_key=idempotency_key,
        recorded_by=recorded_by,
        note=note,
    )
    db.add(payment)
    await db.flush()
    return payment


async def get_pending_review_payment(db: AsyncSession, *, invoice_id: uuid.UUID) -> Payment | None:
    result = await db.execute(
        select(Payment)
        .where(Payment.invoice_id == invoice_id, Payment.status == "pending_review")
        .order_by(Payment.created_at.desc())
    )
    return result.scalars().first()


async def pending_review_amount_by_invoice(
    db: AsyncSession, *, invoice_ids: list[uuid.UUID]
) -> dict[uuid.UUID, Decimal]:
    """Invoys -> tasdiqlanishini kutayotgan summa.

    Ro'yxat uchun bitta so'rovda olinadi: har bir invoys uchun alohida so'rov
    yuborilsa, oylik ro'yxatda mingga yaqin so'rov ketardi.
    """
    if not invoice_ids:
        return {}
    result = await db.execute(
        select(Payment.invoice_id, func.sum(Payment.amount))
        .where(Payment.invoice_id.in_(invoice_ids), Payment.status == "pending_review")
        .group_by(Payment.invoice_id)
    )
    return {invoice_id: Decimal(total or 0) for invoice_id, total in result.all()}


async def get_payment_by_idempotency_key(
    db: AsyncSession, *, idempotency_key: str, for_update: bool = False
) -> Payment | None:
    query = select(Payment).where(Payment.idempotency_key == idempotency_key)
    if for_update:
        query = query.with_for_update()
    result = await db.execute(query)
    return result.scalar_one_or_none()


async def list_payments_for_invoice(db: AsyncSession, *, invoice_id: uuid.UUID) -> list[Payment]:
    result = await db.execute(
        select(Payment).where(Payment.invoice_id == invoice_id).order_by(Payment.created_at.desc())
    )
    return list(result.scalars().all())


async def list_payments_in_range(db: AsyncSession, *, from_ms: int, to_ms: int) -> list[Payment]:
    """Payme GetStatement uchun. Summa Payment.amount'dan olinadi — invoysning
    to'liq summasidan emas, chunki invoys bo'lib to'langan bo'lishi mumkin va
    u holda Payme bilan hisob-kitob mos kelmay qolardi."""
    result = await db.execute(
        select(Payment)
        .where(Payment.create_time_ms.is_not(None), Payment.create_time_ms >= from_ms, Payment.create_time_ms <= to_ms)
        .order_by(Payment.create_time_ms)
    )
    return list(result.scalars().all())


async def list_all_pending_invoices(db: AsyncSession) -> list[Invoice]:
    """Tenant cheklovisiz — kunlik eslatma yuborish vazifasi barcha tenantlar bo'yicha ishlaydi.

    Qisman to'langan invoyslar ham kiradi: ular bo'yicha qarz qolgan, ya'ni
    eslatma kerak.
    """
    result = await db.execute(
        select(Invoice).where(Invoice.status.in_(("pending", "partially_paid")))
    )
    return list(result.scalars().all())


async def get_reminder(db: AsyncSession, *, invoice_id: uuid.UUID, chat_id: str) -> InvoiceReminder | None:
    result = await db.execute(
        select(InvoiceReminder).where(InvoiceReminder.invoice_id == invoice_id, InvoiceReminder.chat_id == chat_id)
    )
    return result.scalar_one_or_none()


async def upsert_reminder(db: AsyncSession, *, invoice_id: uuid.UUID, chat_id: str, message_id: int) -> None:
    stmt = pg_insert(InvoiceReminder).values(invoice_id=invoice_id, chat_id=chat_id, message_id=message_id)
    stmt = stmt.on_conflict_do_update(
        constraint="uq_invoice_reminder_invoice_chat",
        set_={"message_id": message_id, "sent_at": func.now()},
    )
    await db.execute(stmt)


async def delete_reminders_for_invoice(db: AsyncSession, *, invoice_id: uuid.UUID) -> None:
    await db.execute(sa_delete(InvoiceReminder).where(InvoiceReminder.invoice_id == invoice_id))
