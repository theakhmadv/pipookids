import uuid

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.roles import Role
from app.modules.children.repository import get_child, is_parent_of_child, list_children, list_children_for_parent
from app.modules.invoices.models import Invoice
from app.modules.invoices.repository import (
    create_invoice,
    get_invoice,
    list_invoices,
    list_payments_for_invoice,
)
from app.modules.invoices.schemas import (
    InvoiceBulkGenerateRequest,
    InvoiceCreate,
    InvoiceDetailOut,
    PaymentOut,
)


class InvoiceError(Exception):
    pass


async def add_invoice(db: AsyncSession, *, tenant_id: uuid.UUID, payload: InvoiceCreate) -> Invoice:
    child = await get_child(db, tenant_id=tenant_id, child_id=payload.child_id)
    if child is None:
        raise InvoiceError("Bola topilmadi")

    invoice = await create_invoice(
        db,
        tenant_id=tenant_id,
        child_id=payload.child_id,
        period=payload.period,
        amount=payload.amount,
        comment=payload.comment,
    )
    await db.commit()
    return invoice


async def generate_monthly_invoices(
    db: AsyncSession, *, tenant_id: uuid.UUID, payload: InvoiceBulkGenerateRequest
) -> list[Invoice]:
    children = await list_children(db, tenant_id=tenant_id, group_id=payload.group_id)
    created: list[Invoice] = []
    for child in children:
        invoice = await create_invoice(
            db,
            tenant_id=tenant_id,
            child_id=child.id,
            period=payload.period,
            amount=payload.amount,
            comment=payload.comment,
        )
        created.append(invoice)
    await db.commit()
    return created


async def get_invoices_for_claims(
    db: AsyncSession, *, tenant_id: uuid.UUID, role: str, user_id: uuid.UUID
) -> list[Invoice]:
    if role == Role.PARENT.value:
        children = await list_children_for_parent(db, tenant_id=tenant_id, parent_id=user_id)
        child_ids = [c.id for c in children]
        return await list_invoices(db, tenant_id=tenant_id, child_ids=child_ids)
    return await list_invoices(db, tenant_id=tenant_id)


async def get_invoice_detail(
    db: AsyncSession, *, tenant_id: uuid.UUID, invoice_id: uuid.UUID, role: str, user_id: uuid.UUID
) -> InvoiceDetailOut:
    invoice = await get_invoice(db, tenant_id=tenant_id, invoice_id=invoice_id)
    if invoice is None:
        raise InvoiceError("Invoys topilmadi")

    if role == Role.PARENT.value and not await is_parent_of_child(db, parent_id=user_id, child_id=invoice.child_id):
        raise InvoiceError("Bu invoys sizga tegishli emas")

    child = await get_child(db, tenant_id=tenant_id, child_id=invoice.child_id)
    payments = await list_payments_for_invoice(db, invoice_id=invoice.id)

    return InvoiceDetailOut(
        id=invoice.id,
        child_id=invoice.child_id,
        period=invoice.period,
        amount=invoice.amount,
        status=invoice.status,
        comment=invoice.comment,
        created_at=invoice.created_at,
        child_first_name=child.first_name if child else "",
        child_last_name=child.last_name if child else "",
        payments=[PaymentOut.model_validate(p) for p in payments],
    )
