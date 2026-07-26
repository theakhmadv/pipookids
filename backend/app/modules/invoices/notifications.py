import logging
import uuid
from decimal import Decimal
from html import escape as _html_escape

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.core.database import async_session_maker
from app.core.telegram import broadcast_telegram_message, delete_telegram_message, send_telegram_message
from app.modules.children.models import Child
from app.modules.children.repository import get_child, list_parents_for_child
from app.modules.invoices.models import Invoice
from app.modules.invoices.payme_service import build_checkout_url
from app.modules.invoices.repository import (
    get_invoice_by_id_only,
    get_reminder,
    list_all_pending_invoices,
    upsert_reminder,
)

logger = logging.getLogger("pipookids.invoices.notifications")

METHOD_LABELS = {
    "payme": "Onlayn (Payme)",
    "cash": "Naqd",
    "bank_transfer": "Bank o'tkazmasi",
}


def _format_som(amount: Decimal) -> str:
    return f"{int(amount):,} so'm".replace(",", " ")


def _child_name(child: Child) -> str:
    """HTML rejimida yuboriladigan xabarlarga qo'yishdan oldin bola ismini
    qochiradi — aks holda ism maydoniga kiritilgan `<`/`>`/`&` Telegram
    xabar formatini buzishi yoki soxta havola/matn kiritishga imkon berishi mumkin."""
    return _html_escape(f"{child.first_name} {child.last_name}")


async def _parent_chat_ids(db: AsyncSession, *, child_id: uuid.UUID) -> list[str]:
    parents = await list_parents_for_child(db, child_id=child_id)
    return [p.telegram_chat_id for p, _ in parents if p.telegram_chat_id]


async def _send_to_chats(
    chat_ids: list[str],
    text: str,
    *,
    button_text: str | None = None,
    button_url: str | None = None,
) -> tuple[int, int]:
    return await broadcast_telegram_message(
        chat_ids, text, parse_mode="HTML", button_text=button_text, button_url=button_url
    )


def _created_message(invoice: Invoice, child: Child) -> tuple[str, str | None, str | None]:
    text = (
        f"🧾 <b>{_child_name(child)}</b> uchun yangi to'lov\n\n"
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


def _reminder_message(invoice: Invoice, child: Child) -> tuple[str, str | None, str | None]:
    remaining = Decimal(invoice.amount) - Decimal(invoice.paid_amount)

    if Decimal(invoice.paid_amount) > 0:
        # Qisman to'langan — ota-ona qancha to'laganini ko'rsa, qolgan qarz
        # tushunarli bo'ladi.
        body = (
            f"📅 Davr: {invoice.period}\n"
            f"💰 Jami: {_format_som(invoice.amount)}\n"
            f"✅ To'langan: {_format_som(invoice.paid_amount)}\n"
            f"📌 Qolgan qarz: <b>{_format_som(remaining)}</b>"
        )
    else:
        body = f"📅 Davr: {invoice.period}\n💰 Summa: {_format_som(remaining)}"

    text = (
        f"⏰ <b>Eslatma:</b> {_child_name(child)} uchun to'lov hali amalga oshirilmagan\n\n"
        f"{body}\n\n"
        "Iltimos, imkon qadar tezroq to'lovni amalga oshiring."
    )

    button_text = None
    button_url = None
    if settings.payme_merchant_id:
        button_text = "💳 To'lash"
        button_url = build_checkout_url(invoice_id=invoice.id, amount=remaining)

    return text, button_text, button_url


def _paid_message(invoice: Invoice, child: Child, method: str, paid_amount: Decimal | None) -> str:
    """To'lov qabul qilingani haqidagi xabar.

    Invoys bo'lib to'lanayotgan bo'lsa, ota-ona qancha to'laganini va qancha
    qolganini ko'rishi kerak — aks holda "to'lov qabul qilindi" xabari qarz
    yopilgandek tuyuladi.
    """
    amount = invoice.amount if paid_amount is None else paid_amount
    remaining = Decimal(invoice.amount) - Decimal(invoice.paid_amount)

    lines = [
        "✅ <b>To'lov qabul qilindi</b>\n",
        f"👶 Farzand: {_child_name(child)}",
        f"📅 Davr: {invoice.period}",
        f"💰 To'landi: {_format_som(amount)}",
        f"💳 Usul: {METHOD_LABELS.get(method, method)}",
    ]

    if remaining > 0:
        lines.append(f"\n📌 Qolgan qarz: <b>{_format_som(remaining)}</b>")
    else:
        lines.append("\nQarz to'liq yopildi. Rahmat!")

    return "\n".join(lines)


async def notify_invoice_created(db: AsyncSession, *, invoice: Invoice, child: Child) -> None:
    chat_ids = await _parent_chat_ids(db, child_id=child.id)
    if not chat_ids:
        return
    text, button_text, button_url = _created_message(invoice, child)
    await _send_to_chats(chat_ids, text, button_text=button_text, button_url=button_url)


async def notify_invoice_paid(
    db: AsyncSession,
    *,
    invoice: Invoice,
    child: Child,
    method: str,
    paid_amount: Decimal | None = None,
) -> None:
    chat_ids = await _parent_chat_ids(db, child_id=child.id)
    if not chat_ids:
        return
    text = _paid_message(invoice, child, method, paid_amount)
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


async def notify_invoice_paid_background(
    *, invoice_id: uuid.UUID, method: str, paid_amount: Decimal | None = None
) -> None:
    """FastAPI BackgroundTasks orqali chaqiriladi — o'z DB sessiyasini ochadi."""
    async with async_session_maker() as db:
        invoice = await get_invoice_by_id_only(db, invoice_id=invoice_id)
        if invoice is None:
            return
        child = await get_child(db, tenant_id=invoice.tenant_id, child_id=invoice.child_id)
        if child is None:
            return
        await notify_invoice_paid(
            db, invoice=invoice, child=child, method=method, paid_amount=paid_amount
        )


async def send_invoice_reminders() -> None:
    """Har kuni chaqiriladi (telegram_bot.py'dagi rejalashtiruvchi orqali) — to'lanmagan
    (status='pending') har bir invoys uchun ota-onalarga eslatma yuboradi. Oldingi kunning
    eslatma xabari yangisi yuborilishidan oldin o'chiriladi, shunda chatda faqat bitta —
    eng oxirgi — eslatma qoladi."""
    async with async_session_maker() as db:
        invoices = await list_all_pending_invoices(db)
        for invoice in invoices:
            child = await get_child(db, tenant_id=invoice.tenant_id, child_id=invoice.child_id)
            if child is None:
                continue

            chat_ids = await _parent_chat_ids(db, child_id=child.id)
            if not chat_ids:
                continue

            text, button_text, button_url = _reminder_message(invoice, child)
            for chat_id in chat_ids:
                existing = await get_reminder(db, invoice_id=invoice.id, chat_id=chat_id)
                if existing is not None:
                    await delete_telegram_message(chat_id, existing.message_id)

                message_id = await send_telegram_message(
                    chat_id, text, parse_mode="HTML", button_text=button_text, button_url=button_url
                )
                if message_id is not None:
                    await upsert_reminder(db, invoice_id=invoice.id, chat_id=chat_id, message_id=message_id)
                    # Har bir xabar yuborilgach darhol commit qilinadi — shunda jarayon
                    # o'rtada uzilib qolsa ham, allaqachon yuborilgan eslatmalar kuzatuvi
                    # yo'qolib, ertaga takroriy (dublikat) xabarlarga olib kelmaydi.
                    await db.commit()


async def notify_invoices_created_bulk_background(*, invoice_ids: list[uuid.UUID]) -> None:
    """Oylik invoyslar generatsiya qilingandan keyin BackgroundTasks orqali chaqiriladi.

    150 bolaga invoys chiqarilganda ~250 ta Telegram xabari yuboriladi. Bu HTTP
    so'rovi ichida bajarilsa, admin bir necha daqiqa kutadi va so'rov timeout
    bo'ladi — shuning uchun javob qaytarilgandan keyin fon rejimida ishlaydi.
    Yuborish tezligi core.telegram cheklagichi orqali sekundiga 25 ta bilan
    chegaralangan, ya'ni Telegram 429 bermaydi.
    """
    sent_total = 0
    failed_total = 0

    async with async_session_maker() as db:
        for invoice_id in invoice_ids:
            invoice = await get_invoice_by_id_only(db, invoice_id=invoice_id)
            if invoice is None:
                continue
            child = await get_child(db, tenant_id=invoice.tenant_id, child_id=invoice.child_id)
            if child is None:
                continue

            chat_ids = await _parent_chat_ids(db, child_id=child.id)
            if not chat_ids:
                continue

            text, button_text, button_url = _created_message(invoice, child)
            sent, failed = await _send_to_chats(
                chat_ids, text, button_text=button_text, button_url=button_url
            )
            sent_total += sent
            failed_total += failed

    logger.info(
        "Oylik invoys xabarnomalari: %s ta yuborildi, %s ta yuborilmadi (%s ta invoys)",
        sent_total,
        failed_total,
        len(invoice_ids),
    )
