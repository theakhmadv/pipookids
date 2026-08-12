import uuid
from dataclasses import dataclass
from datetime import date, datetime, time, timezone
from decimal import Decimal

from fastapi import BackgroundTasks
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.roles import Role
from app.modules.audit.repository import create_audit_log
from app.modules.children.repository import (
    get_child,
    get_group_for_teacher,
    is_parent_of_child,
    list_children,
    list_children_for_parent,
)
from app.modules.invoices.models import Invoice
from app.modules.invoices.notifications import (
    notify_invoice_created_background,
    notify_invoice_paid_background,
    notify_invoices_created_bulk_background,
)
from app.modules.invoices.repository import (
    apply_payment_to_invoice,
    cancel_invoice,
    create_invoice,
    create_payment,
    delete_reminders_for_invoice,
    get_invoice,
    get_pending_review_payment,
    list_invoices,
    list_payments_for_invoice,
    pending_review_amount_by_invoice,
    remaining_amount,
    status_for_balance,
    update_invoice_amount,
)
from app.modules.invoices.schemas import (
    InvoiceBulkGenerateRequest,
    InvoiceCreate,
    InvoiceDetailOut,
    InvoiceOut,
    PaymentOut,
)
from app.modules.users.repository import list_by_ids as list_users_by_ids


class InvoiceError(Exception):
    pass


@dataclass
class BulkGenerateResult:
    """Yaratilgan invoyslar va o'tkazib yuborilganlar soni — admin "150 tadan 12 tasi
    allaqachon mavjud edi" degan aniq javob olishi uchun."""

    created: list[Invoice]
    skipped: int


def _now_ms() -> int:
    return int(datetime.now(timezone.utc).timestamp() * 1000)


def _date_to_ms(value: date) -> int:
    return int(datetime.combine(value, time.min, tzinfo=timezone.utc).timestamp() * 1000)


async def _teacher_child_ids(db: AsyncSession, *, tenant_id: uuid.UUID, teacher_id: uuid.UUID) -> list[uuid.UUID]:
    group = await get_group_for_teacher(db, tenant_id=tenant_id, teacher_id=teacher_id)
    if group is None:
        return []
    children = await list_children(db, tenant_id=tenant_id, group_id=group.id)
    return [c.id for c in children]


async def add_invoice(
    db: AsyncSession,
    *,
    tenant_id: uuid.UUID,
    payload: InvoiceCreate,
    actor_user_id: uuid.UUID,
    background_tasks: BackgroundTasks,
) -> Invoice:
    child = await get_child(db, tenant_id=tenant_id, child_id=payload.child_id)
    if child is None:
        raise InvoiceError("Bola topilmadi")

    # Qo'lda yaratilgan invoyslar cheklanmaydi: bir oy ichida bolaga oylik to'lovdan
    # tashqari ovqat, ekskursiya yoki qo'shimcha mashg'ulot uchun ham invoys
    # chiqarilishi mumkin.
    invoice = await create_invoice(
        db,
        tenant_id=tenant_id,
        child_id=payload.child_id,
        period=payload.period,
        amount=payload.amount,
        comment=payload.comment,
        source="manual",
    )
    await create_audit_log(
        db,
        tenant_id=tenant_id,
        actor_user_id=actor_user_id,
        action="invoice.create",
        entity_type="invoice",
        entity_id=invoice.id,
        details={"child_id": str(payload.child_id), "period": payload.period, "amount": str(payload.amount)},
    )
    try:
        await db.commit()
    except IntegrityError as exc:
        await db.rollback()
        raise InvoiceError("Invoysni saqlab bo'lmadi. Sahifani yangilab, qayta urinib ko'ring.") from exc

    background_tasks.add_task(notify_invoice_created_background, invoice_id=invoice.id)
    return invoice


async def generate_monthly_invoices(
    db: AsyncSession,
    *,
    tenant_id: uuid.UUID,
    payload: InvoiceBulkGenerateRequest,
    actor_user_id: uuid.UUID,
    background_tasks: BackgroundTasks,
) -> BulkGenerateResult:
    # Faqat faol bolalar: bog'chadan ketgan bolaga invoys chiqarilib, ota-onasiga
    # to'lov talabi yuborilmasligi kerak.
    children = await list_children(db, tenant_id=tenant_id, group_id=payload.group_id, is_active=True)

    # Shu davr uchun allaqachon generatsiya qilingan bolalar o'tkazib yuboriladi —
    # generatsiya ikki marta ishga tushirilsa ham dublikat yaratilmaydi. Qo'lda
    # yaratilgan invoyslar bunga to'sqinlik qilmaydi: ular alohida xarajatlar uchun
    # bo'lib, oylik to'lovni almashtirmaydi. Bazadagi qisman unique indeks buni
    # oxirgi himoya sifatida ham kafolatlaydi.
    existing = await list_invoices(db, tenant_id=tenant_id, period=payload.period)
    already_invoiced = {
        inv.child_id for inv in existing if inv.status != "cancelled" and inv.source == "bulk"
    }

    created: list[Invoice] = []
    for child in children:
        if child.id in already_invoiced:
            continue
        invoice = await create_invoice(
            db,
            tenant_id=tenant_id,
            child_id=child.id,
            period=payload.period,
            amount=payload.amount,
            comment=payload.comment,
            source="bulk",
        )
        created.append(invoice)

    skipped = len(children) - len(created)

    await create_audit_log(
        db,
        tenant_id=tenant_id,
        actor_user_id=actor_user_id,
        action="invoice.generate_bulk",
        entity_type="invoice",
        entity_id=None,
        details={
            "period": payload.period,
            "amount": str(payload.amount),
            "count": len(created),
            "skipped": skipped,
            "group_id": str(payload.group_id) if payload.group_id else None,
        },
    )

    try:
        await db.commit()
    except IntegrityError as exc:
        # Ikki admin bir vaqtda generatsiya qilsa, qisman unique indeks ishga tushadi.
        await db.rollback()
        raise InvoiceError(
            "Bu davr uchun invoyslar allaqachon yaratilgan. Sahifani yangilab, ro'yxatni tekshiring."
        ) from exc

    invoice_ids = [invoice.id for invoice in created]
    if invoice_ids:
        # Xabarnomalar javob qaytarilgandan keyin yuboriladi — 150 bola uchun bu
        # ~250 ta Telegram xabari va bir necha daqiqa vaqt oladi.
        background_tasks.add_task(notify_invoices_created_bulk_background, invoice_ids=invoice_ids)

    return BulkGenerateResult(created=created, skipped=skipped)


async def cancel_invoice_by_id(
    db: AsyncSession, *, tenant_id: uuid.UUID, invoice_id: uuid.UUID, comment: str, actor_user_id: uuid.UUID
) -> Invoice:
    invoice = await get_invoice(db, tenant_id=tenant_id, invoice_id=invoice_id, for_update=True)
    if invoice is None:
        raise InvoiceError("Invoys topilmadi")
    if invoice.status == "paid":
        raise InvoiceError("To'langan invoysni bekor qilib bo'lmaydi")
    if invoice.status == "cancelled":
        raise InvoiceError("Invoys allaqachon bekor qilingan")
    if Decimal(invoice.paid_amount) > 0:
        raise InvoiceError(
            f"Bu invoys bo'yicha {invoice.paid_amount:.0f} so'm to'langan — "
            "qisman to'langan invoysni bekor qilib bo'lmaydi"
        )
    if invoice.status == "pending_confirmation":
        raise InvoiceError(
            "Tasdiqlanishini kutayotgan to'lovli invoysni bekor qilib bo'lmaydi — avval to'lovni tasdiqlang yoki rad eting"
        )

    pending_payments = await list_payments_for_invoice(db, invoice_id=invoice.id)
    if any(p.gateway == "payme" and p.payme_state == 1 for p in pending_payments):
        raise InvoiceError(
            "Ushbu invoys uchun Payme orqali tranzaksiya kutilmoqda, bekor qilib bo'lmaydi"
        )

    await cancel_invoice(db, invoice=invoice, comment=comment)
    await delete_reminders_for_invoice(db, invoice_id=invoice.id)
    await create_audit_log(
        db,
        tenant_id=tenant_id,
        actor_user_id=actor_user_id,
        action="invoice.cancel",
        entity_type="invoice",
        entity_id=invoice.id,
        details={"comment": comment, "amount": str(invoice.amount), "period": invoice.period},
    )
    await db.commit()
    return invoice


async def update_invoice_amount_by_id(
    db: AsyncSession,
    *,
    tenant_id: uuid.UUID,
    invoice_id: uuid.UUID,
    amount: Decimal,
    actor_user_id: uuid.UUID,
) -> Invoice:
    invoice = await get_invoice(db, tenant_id=tenant_id, invoice_id=invoice_id, for_update=True)
    if invoice is None:
        raise InvoiceError("Invoys topilmadi")
    if invoice.status not in ("pending", "partially_paid"):
        raise InvoiceError("Faqat to'lanmagan invoysning summasini o'zgartirish mumkin")
    if amount < Decimal(invoice.paid_amount):
        raise InvoiceError(
            f"Yangi summa allaqachon to'langan {invoice.paid_amount:.0f} so'mdan kam bo'lishi mumkin emas"
        )

    old_amount = invoice.amount
    await update_invoice_amount(db, invoice=invoice, amount=amount)
    # Summa to'langan qismga tenglashtirilsa, invoys yopilgan bo'ladi.
    invoice.status = status_for_balance(invoice)
    await create_audit_log(
        db,
        tenant_id=tenant_id,
        actor_user_id=actor_user_id,
        action="invoice.update_amount",
        entity_type="invoice",
        entity_id=invoice.id,
        details={"old_amount": str(old_amount), "new_amount": str(amount)},
    )
    await db.commit()
    return invoice


async def _with_pending_amounts(db: AsyncSession, invoices: list[Invoice]) -> list[InvoiceOut]:
    """Har bir invoysga tasdiqlanishini kutayotgan summani qo'shadi.

    Busiz ro'yxat 412 000 lik hisobni butunligicha "tasdiqlanishi kutilmoqda"
    deb ko'rsatardi — holbuki kutayotgani tarbiyachi qayd etgan 206 000.
    """
    pending = await pending_review_amount_by_invoice(db, invoice_ids=[i.id for i in invoices])
    out = []
    for invoice in invoices:
        item = InvoiceOut.model_validate(invoice)
        item.pending_amount = pending.get(invoice.id, Decimal("0"))
        out.append(item)
    return out


async def get_invoices_for_claims(
    db: AsyncSession,
    *,
    tenant_id: uuid.UUID,
    role: str,
    user_id: uuid.UUID,
    period: str | None = None,
    child_id: uuid.UUID | None = None,
    limit: int | None = None,
    offset: int = 0,
) -> list[InvoiceOut]:
    if role == Role.PARENT.value:
        children = await list_children_for_parent(db, tenant_id=tenant_id, parent_id=user_id)
        child_ids = [c.id for c in children]
        if child_id is not None:
            child_ids = [c for c in child_ids if c == child_id]
    elif role == Role.TEACHER.value:
        child_ids = await _teacher_child_ids(db, tenant_id=tenant_id, teacher_id=user_id)
        if child_id is not None:
            child_ids = [c for c in child_ids if c == child_id]
    else:
        child_ids = [child_id] if child_id is not None else None

    invoices = await list_invoices(
        db, tenant_id=tenant_id, child_ids=child_ids, period=period, limit=limit, offset=offset
    )
    return await _with_pending_amounts(db, invoices)


async def get_invoice_detail(
    db: AsyncSession, *, tenant_id: uuid.UUID, invoice_id: uuid.UUID, role: str, user_id: uuid.UUID
) -> InvoiceDetailOut:
    invoice = await get_invoice(db, tenant_id=tenant_id, invoice_id=invoice_id)
    if invoice is None:
        raise InvoiceError("Invoys topilmadi")

    if role == Role.PARENT.value and not await is_parent_of_child(db, parent_id=user_id, child_id=invoice.child_id):
        raise InvoiceError("Bu invoys sizga tegishli emas")
    if role == Role.TEACHER.value:
        child_ids = await _teacher_child_ids(db, tenant_id=tenant_id, teacher_id=user_id)
        if invoice.child_id not in child_ids:
            raise InvoiceError("Bu invoys sizga tegishli emas")

    child = await get_child(db, tenant_id=tenant_id, child_id=invoice.child_id)
    payments = await list_payments_for_invoice(db, invoice_id=invoice.id)

    # Kim kiritganini bitta so'rovda olamiz — bo'lib to'langan invoysda bir nechta
    # to'lov bo'lishi mumkin va har biri uchun alohida so'rov ketishi kerak emas.
    recorder_ids = {p.recorded_by for p in payments if p.recorded_by is not None}
    recorders = await list_users_by_ids(db, user_ids=list(recorder_ids)) if recorder_ids else []
    recorder_names = {u.id: f"{u.first_name} {u.last_name}" for u in recorders}

    paid_at: datetime | None = None
    payment_outs: list[PaymentOut] = []
    for payment in payments:
        # To'lovlar yangisidan eskisiga saralangan, shuning uchun birinchi
        # topilgan tasdiqlangan to'lov — eng oxirgisi.
        if payment.status == "paid" and payment.perform_time_ms and paid_at is None:
            paid_at = datetime.fromtimestamp(payment.perform_time_ms / 1000, tz=timezone.utc)

        recorder_name = recorder_names.get(payment.recorded_by) if payment.recorded_by else None

        payment_outs.append(
            PaymentOut(
                id=payment.id,
                invoice_id=payment.invoice_id,
                amount=payment.amount,
                gateway=payment.gateway,
                external_id=payment.external_id,
                status=payment.status,
                note=payment.note,
                review_comment=payment.review_comment,
                recorded_by_name=recorder_name,
                created_at=payment.created_at,
            )
        )

    # Invoysning umumiy maydonlari InvoiceOut orqali ko'chiriladi, qo'lda emas:
    # aks holda InvoiceOut'ga yangi maydon qo'shilganda uni shu yerda ham qo'shish
    # esdan chiqadi va endpoint ValidationError bilan qulaydi (aynan shunday bo'lgan).
    base = InvoiceOut.model_validate(invoice)
    # To'lovlar allaqachon o'qilgan — qayta so'rov yubormaymiz.
    base.pending_amount = sum(
        (Decimal(p.amount) for p in payment_outs if p.status == "pending_review"), Decimal("0")
    )

    return InvoiceDetailOut(
        **base.model_dump(),
        child_first_name=child.first_name if child else "",
        child_last_name=child.last_name if child else "",
        paid_at=paid_at,
        payments=payment_outs,
    )


async def record_manual_payment(
    db: AsyncSession,
    *,
    tenant_id: uuid.UUID,
    invoice_id: uuid.UUID,
    role: str,
    user_id: uuid.UUID,
    method: str,
    note: str | None,
    paid_date: date | None,
    background_tasks: BackgroundTasks,
    amount: Decimal | None = None,
) -> Invoice:
    invoice = await get_invoice(db, tenant_id=tenant_id, invoice_id=invoice_id, for_update=True)
    if invoice is None:
        raise InvoiceError("Invoys topilmadi")
    if invoice.status not in ("pending", "partially_paid"):
        raise InvoiceError("Faqat to'lanmagan invoyslar uchun to'lov qayd etish mumkin")

    if role == Role.TEACHER.value:
        child_ids = await _teacher_child_ids(db, tenant_id=tenant_id, teacher_id=user_id)
        if invoice.child_id not in child_ids:
            raise InvoiceError("Bu invoys sizga tegishli emas")

    # Summa ko'rsatilmasa — qolgan qarzning hammasi to'langan deb hisoblanadi.
    remaining = remaining_amount(invoice)
    paid_now = remaining if amount is None else Decimal(amount)
    if paid_now <= 0:
        raise InvoiceError("To'lov summasi noldan katta bo'lishi kerak")
    if paid_now > remaining:
        raise InvoiceError(
            f"To'lov summasi qoldiqdan ({remaining:.0f} so'm) katta bo'lishi mumkin emas"
        )

    is_admin = role == Role.TENANT_ADMIN.value
    payment = await create_payment(
        db,
        invoice_id=invoice.id,
        amount=paid_now,
        gateway=method,
        external_id=None,
        status="paid" if is_admin else "pending_review",
        idempotency_key=str(uuid.uuid4()),
        recorded_by=user_id,
        note=note,
    )

    if method == "bank_transfer" and paid_date is not None:
        payment.perform_time_ms = _date_to_ms(paid_date)
    elif is_admin:
        payment.perform_time_ms = _now_ms()

    if is_admin:
        # Admin o'zi qayd etgan to'lov darhol hisobga olinadi.
        await apply_payment_to_invoice(db, invoice=invoice, amount=paid_now)
    else:
        # Tarbiyachi qayd etgan to'lov admin tasdiqlagunicha hisobga olinmaydi.
        invoice.status = "pending_confirmation"

    await delete_reminders_for_invoice(db, invoice_id=invoice.id)
    await create_audit_log(
        db,
        tenant_id=tenant_id,
        actor_user_id=user_id,
        action="invoice.record_payment",
        entity_type="invoice",
        entity_id=invoice.id,
        details={
            "method": method,
            "amount": str(paid_now),
            "resulting_status": invoice.status,
            "note": note,
        },
    )
    await db.commit()

    if is_admin:
        background_tasks.add_task(
            notify_invoice_paid_background,
            invoice_id=invoice.id,
            method=method,
            paid_amount=paid_now,
        )

    return invoice


async def confirm_manual_payment(
    db: AsyncSession,
    *,
    tenant_id: uuid.UUID,
    invoice_id: uuid.UUID,
    actor_user_id: uuid.UUID,
    background_tasks: BackgroundTasks,
) -> Invoice:
    invoice = await get_invoice(db, tenant_id=tenant_id, invoice_id=invoice_id, for_update=True)
    if invoice is None:
        raise InvoiceError("Invoys topilmadi")
    if invoice.status != "pending_confirmation":
        raise InvoiceError("Bu invoys tasdiqlanishini kutmayapti")

    payment = await get_pending_review_payment(db, invoice_id=invoice.id)
    if payment is None:
        raise InvoiceError("Tasdiqlash uchun to'lov topilmadi")

    payment.status = "paid"
    if payment.perform_time_ms is None:
        payment.perform_time_ms = _now_ms()
    # Tarbiyachi qayd etgan summa endi hisobga olinadi. Invoys to'liq yopilmasa
    # "qisman to'langan" holatida qoladi.
    await apply_payment_to_invoice(db, invoice=invoice, amount=Decimal(payment.amount))

    await create_audit_log(
        db,
        tenant_id=tenant_id,
        actor_user_id=actor_user_id,
        action="invoice.confirm_payment",
        entity_type="invoice",
        entity_id=invoice.id,
        details={"method": payment.gateway, "amount": str(payment.amount)},
    )
    await db.commit()

    background_tasks.add_task(
        notify_invoice_paid_background,
        invoice_id=invoice.id,
        method=payment.gateway,
        paid_amount=Decimal(payment.amount),
    )

    return invoice


async def reject_manual_payment(
    db: AsyncSession, *, tenant_id: uuid.UUID, invoice_id: uuid.UUID, comment: str, actor_user_id: uuid.UUID
) -> Invoice:
    invoice = await get_invoice(db, tenant_id=tenant_id, invoice_id=invoice_id, for_update=True)
    if invoice is None:
        raise InvoiceError("Invoys topilmadi")
    if invoice.status != "pending_confirmation":
        raise InvoiceError("Bu invoys tasdiqlanishini kutmayapti")

    payment = await get_pending_review_payment(db, invoice_id=invoice.id)
    if payment is None:
        raise InvoiceError("Rad etish uchun to'lov topilmadi")

    payment.status = "rejected"
    payment.review_comment = comment
    # Rad etilgan to'lov hech qachon hisobga olinmagan edi, shuning uchun faqat
    # holat qaytariladi — oldin to'langan qismlar bo'lsa "qisman to'langan"ga.
    invoice.status = status_for_balance(invoice)

    await create_audit_log(
        db,
        tenant_id=tenant_id,
        actor_user_id=actor_user_id,
        action="invoice.reject_payment",
        entity_type="invoice",
        entity_id=invoice.id,
        details={"comment": comment, "method": payment.gateway, "amount": str(payment.amount)},
    )
    await db.commit()
    return invoice
