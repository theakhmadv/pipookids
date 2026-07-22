import uuid
from decimal import Decimal

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.core.telegram import send_telegram_message
from app.modules.children.models import Child
from app.modules.children.repository import list_parents_for_child
from app.modules.invoices.models import Invoice
from app.modules.invoices.payme_service import build_checkout_url

METHOD_LABELS = {
    "payme": "Onlayn (Payme)",
    "cash": "Naqd",
    "bank_transfer": "Bank o'tkazmasi",
}


def _format_som(amount: Decimal) -> str:
    return f"{int(amount):,} so'm".replace(",", ",")


async def _parent_chat_ids(db: AsyncSession, *, child_id: uuid.UUID) -> list[str]:
    parents = await list_parents_for_child(db, child_id=child_id)
    return [p.telegram_chat_id for p, _ in parents if p.telegram_chat_id]


async def notify_invoice_created(db: AsyncSession, *, invoice: Invoice, child: Child) -> None:
    chat_ids = await _parent_chat_ids(db, child_id=child.id)
    if not chat_ids:
        return

    text = (
        f"🧾 <b>{child.first_name} {child.last_name}</b> uchun yangi to'lov\n\n"
        f"📅 Davr: {invoice.period}\n"
        f"💰 Summa: {_format_som(invoice.amount)}\n\n"
        "Iltimos, belgilangan muddatda to'lovni amalga oshiring."
    )

    button_text = None
    button_url = None
    if settings.payme_merchant_id:
        button_text = "💳 To'lash"
        button_url = build_checkout_url(invoice_id=invoice.id, amount=invoice.amount)

    for chat_id in chat_ids:
        await send_telegram_message(
            chat_id, text, parse_mode="HTML", button_text=button_text, button_url=button_url
        )


async def notify_invoice_paid(db: AsyncSession, *, invoice: Invoice, child: Child, method: str) -> None:
    chat_ids = await _parent_chat_ids(db, child_id=child.id)
    if not chat_ids:
        return

    text = (
        "✅ <b>To'lov qabul qilindi</b>\n\n"
        f"👶 Farzand: {child.first_name} {child.last_name}\n"
        f"📅 Davr: {invoice.period}\n"
        f"💰 Summa: {_format_som(invoice.amount)}\n"
        f"💳 Usul: {METHOD_LABELS.get(method, method)}\n\n"
        "Rahmat!"
    )

    for chat_id in chat_ids:
        await send_telegram_message(chat_id, text, parse_mode="HTML")
