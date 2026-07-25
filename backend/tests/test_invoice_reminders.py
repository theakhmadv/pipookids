import uuid
from decimal import Decimal

import pytest
from sqlalchemy.ext.asyncio import async_sessionmaker

from app.modules.children.models import Child
from app.modules.children.repository import link_parent
from app.modules.invoices import notifications as notifications_module
from app.modules.invoices.models import Invoice
from app.modules.invoices.notifications import send_invoice_reminders
from app.modules.invoices.repository import get_reminder
from tests.conftest import make_user


@pytest.fixture
async def patched_notifications_db(engine, monkeypatch):
    """send_invoice_reminders() o'z DB sessiyasini ochadi (chunki u so'rov
    kontekstisiz, rejalashtiruvchi orqali ishlaydi) — testda u ham test bazasiga
    ulanishi uchun async_session_maker'ni almashtiramiz."""
    test_session_maker = async_sessionmaker(engine, expire_on_commit=False)
    monkeypatch.setattr(notifications_module, "async_session_maker", test_session_maker)


class _FakeTelegram:
    def __init__(self):
        self.sent: list[tuple[str, str]] = []
        self.deleted: list[tuple[str, int]] = []
        self._next_id = 1

    async def send(self, chat_id, text, *, parse_mode=None, button_text=None, button_url=None):
        self.sent.append((chat_id, text))
        message_id = self._next_id
        self._next_id += 1
        return message_id

    async def delete(self, chat_id, message_id):
        self.deleted.append((chat_id, message_id))
        return True


@pytest.fixture
def fake_telegram(monkeypatch):
    fake = _FakeTelegram()
    monkeypatch.setattr(notifications_module, "send_telegram_message", fake.send)
    monkeypatch.setattr(notifications_module, "delete_telegram_message", fake.delete)
    return fake


async def _make_invoice(db, *, tenant, child, status="pending", period="2026-05"):
    invoice = Invoice(tenant_id=tenant.id, child_id=child.id, period=period, amount=Decimal("1000"), status=status)
    db.add(invoice)
    await db.commit()
    return invoice


async def _linked_parent(db, *, tenant, child, chat_id):
    parent = await make_user(
        db,
        tenant_id=tenant.id,
        role="parent",
        phone=f"99895{uuid.uuid4().int % 10**7:07d}",
        telegram_chat_id=chat_id,
    )
    await link_parent(db, parent_id=parent.id, child_id=child.id, relation="mother")
    return parent


async def test_pending_invoice_gets_reminder_and_tracking_row(
    db, tenant, child, fake_telegram, patched_notifications_db
):
    await _linked_parent(db, tenant=tenant, child=child, chat_id="555")
    invoice = await _make_invoice(db, tenant=tenant, child=child)

    await send_invoice_reminders()

    assert len(fake_telegram.sent) == 1
    assert fake_telegram.sent[0][0] == "555"

    reminder = await get_reminder(db, invoice_id=invoice.id, chat_id="555")
    assert reminder is not None
    assert reminder.message_id == 1


async def test_second_run_deletes_previous_message_before_resending(
    db, tenant, child, fake_telegram, patched_notifications_db
):
    await _linked_parent(db, tenant=tenant, child=child, chat_id="555")
    invoice = await _make_invoice(db, tenant=tenant, child=child)

    await send_invoice_reminders()
    await send_invoice_reminders()

    assert len(fake_telegram.sent) == 2
    assert fake_telegram.deleted == [("555", 1)]

    reminder = await get_reminder(db, invoice_id=invoice.id, chat_id="555")
    assert reminder.message_id == 2


async def test_paid_invoice_is_not_reminded(db, tenant, child, fake_telegram, patched_notifications_db):
    await _linked_parent(db, tenant=tenant, child=child, chat_id="555")
    await _make_invoice(db, tenant=tenant, child=child, status="paid")

    await send_invoice_reminders()

    assert fake_telegram.sent == []


async def test_invoice_with_no_linked_parent_is_skipped(db, tenant, child, fake_telegram, patched_notifications_db):
    await _make_invoice(db, tenant=tenant, child=child)

    await send_invoice_reminders()

    assert fake_telegram.sent == []


async def test_reminder_escapes_html_special_characters_in_child_name(
    db, tenant, group, fake_telegram, patched_notifications_db
):
    malicious_child = Child(
        tenant_id=tenant.id,
        group_id=group.id,
        first_name="<b>Hack</b>",
        last_name='<a href="https://evil.example">er</a>',
    )
    db.add(malicious_child)
    await db.commit()

    await _linked_parent(db, tenant=tenant, child=malicious_child, chat_id="555")
    await _make_invoice(db, tenant=tenant, child=malicious_child)

    await send_invoice_reminders()

    assert len(fake_telegram.sent) == 1
    text = fake_telegram.sent[0][1]
    assert "<a href" not in text
    assert "<b>Hack" not in text
    assert "&lt;b&gt;Hack&lt;/b&gt;" in text


async def test_cancelling_invoice_removes_reminder_tracking(
    db, tenant, child, admin_user, fake_telegram, patched_notifications_db
):
    from app.modules.invoices.service import cancel_invoice_by_id

    await _linked_parent(db, tenant=tenant, child=child, chat_id="555")
    invoice = await _make_invoice(db, tenant=tenant, child=child)

    await send_invoice_reminders()
    assert await get_reminder(db, invoice_id=invoice.id, chat_id="555") is not None

    await cancel_invoice_by_id(
        db, tenant_id=tenant.id, invoice_id=invoice.id, comment="test", actor_user_id=admin_user.id
    )

    assert await get_reminder(db, invoice_id=invoice.id, chat_id="555") is None
