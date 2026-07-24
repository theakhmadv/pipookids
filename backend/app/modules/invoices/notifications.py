import asyncio
import uuid
from decimal import Decimal

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.core.database import async_session_maker
from app.core.telegram import send_telegram_message
from app.modules.children.models import Child
from app.modules.children.repository import get_child, list_parents_for_child
from app.modules.invoices.models import Invoice
from app.modules.invoices.payme_service import build_checkout_url
from app.modules.invoices.repository import get_invoice_by_id_only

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


async def _send_to_chats(
    chat_ids: list[str],
    text: str,
    *,
    button_text: str | None = None,
    button_url: str | None = None,
) -> None:
    if not chat_ids:
        return
    await asyncio.gather(
        *[
            send_telegram_message(
                chat_id, text, parse_mode="HTML", button_text=button_text, button_url=button_url
            )
            for chat_id in chat_ids
        ]
    )


def _created_message(invoice: Invoice, child: Child) -> tuple[str, str | None, str | None]:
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

    return text, button_text, button_url


def _paid_message(invoice: Invoice, child: Child, method: str) -> str:
    return (
        "✅ <b>To'lov qabul qilindi</b>\n\n"
        f"👶 Farzand: {child.first_name} {child.last_name}\n"
        f"📅 Davr: {invoice.period}\n"
        f"💰 Summa: {_format_som(invoice.amount)}\n"
        f"💳 Usul: {METHOD_LABELS.get(method, method)}\n\n"
        "Rahmat!"
    )


async def notify_invoice_created(db: AsyncSession, *, invoice: Invoice, child: Child) -> None:
    chat_ids = await _parent_chat_ids(db, child_id=child.id)
    if not chat_ids:
        return
    text, button_text, button_url = _created_message(invoice, child)
    await _send_to_chats(chat_ids, text, button_text=button_text, button_url=button_url)


async def notify_invoice_paid(db: AsyncSession, *, invoice: Invoice, child: Child, method: str) -> None:
    chat_ids = await _parent_chat_ids(db, child_id=child.id)
    if not chat_ids:
        return
    text = _paid_message(invoice, child, method)
    await _send_to_chats(chat_ids, text)


async def notify_invoice_created_background(*, invoice_id: uuid.UUID) -> None:
    """FastAPI BackgroundTasks orqali chaqiriladi — so'rov sessiyasi allaqachon
    yopilgan bo'lishi mumkinligi uchun o'z DB sessiyasini ochadi."""
    async with async_session_maker() as db:
        invoice = await get_invoice_by_id_only(db, invoice_id=invoice_id)
        if invoice is None:
            return
        child = await get_child(db, tenant_id=invoice.tenant_id, child_id=invoice.child_id)
        if child is None:
            return
        await notify_invoice_created(db, invoice=invoice, child=child)


async def notify_invoice_paid_background(*, invoice_id: uuid.UUID, method: str) -> None:
    """FastAPI BackgroundTasks orqali chaqiriladi — o'z DB sessiyasini ochadi."""
    async with async_session_maker() as db:
        invoice = await get_invoice_by_id_only(db, invoice_id=invoice_id)
        if invoice is None:
            return
        child = await get_child(db, tenant_id=invoice.tenant_id, child_id=invoice.child_id)
        if child is None:
            return
        await notify_invoice_paid(db, invoice=invoice, child=child, method=method)


async def notify_invoices_created_bulk(db: AsyncSession, *, pairs: list[tuple[Invoice, Child]]) -> None:
    """Ko'p invoys generatsiya qilinganda — chat_id'larni ketma-ket (bitta DB
    sessiyasi orqali), xabarlarni esa parallel (Telegram'ga tarmoq so'rovlari
    sifatida) yuboradi, shunda so'rov bitta sekin bola tufayli osilib qolmaydi.
    """
    to_send: list[tuple[list[str], str, str | None, str | None]] = []
    for invoice, child in pairs:
        chat_ids = await _parent_chat_ids(db, child_id=child.id)
        if not chat_ids:
            continue
        text, button_text, button_url = _created_message(invoice, child)
        to_send.append((chat_ids, text, button_text, button_url))

    await asyncio.gather(
        *[
            _send_to_chats(chat_ids, text, button_text=button_text, button_url=button_url)
            for chat_ids, text, button_text, button_url in to_send
        ]
    )
