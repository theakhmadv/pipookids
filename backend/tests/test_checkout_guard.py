"""To'lov havolasi faqat to'lash mumkin bo'lgan invoysga beriladi.

Ilgari tekshiruv faqat qoldiqqa qarardi. Bekor qilingan invoysning qoldig'i
esa noldan katta bo'lib qolaveradi — ya'ni ota-ona havolani olardi, uni
bosardi va xatoni PAYME sahifasida ko'rardi. Bog'chaning ilovasi jim,
sababni esa begona to'lov sahifasi aytadi: eng chalkash holat.

Tasdiqlanishini kutayotgan to'lovli invoys ham shunday. U yerda xavf
kattaroq: tarbiyachi naqdni qayd etgan, admin hali tasdiqlamagan — shu
oynada onlayn to'lov ochilsa, bitta qarz ikki marta to'lanishi mumkin.
"""

from decimal import Decimal

import httpx
import pytest

from app.core.config import settings
from app.core.database import get_db
from app.core.security import create_access_token
from app.main import app
from app.modules.invoices.repository import create_invoice
from app.modules.invoices.service import record_manual_payment

AMOUNT = Decimal("1500000")


@pytest.fixture
async def client(db):
    async def _get_db():
        yield db

    app.dependency_overrides[get_db] = _get_db
    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as c:
        yield c
    app.dependency_overrides.clear()


@pytest.fixture(autouse=True)
def _payme_configured(monkeypatch):
    """Payme sozlanmagan bo'lsa endpoint 503 qaytaradi va tekshiruvga yetib bormaydi."""
    monkeypatch.setattr(settings, "payme_merchant_id", "test-merchant")


def _headers(admin_user) -> dict:
    token = create_access_token(
        user_id=str(admin_user.id), tenant_id=str(admin_user.tenant_id), role="tenant_admin"
    )
    return {"Authorization": f"Bearer {token}"}


async def _invoice(db, tenant, child, *, status: str | None = None):
    invoice = await create_invoice(
        db, tenant_id=tenant.id, child_id=child.id, period="2026-09", amount=AMOUNT
    )
    if status is not None:
        invoice.status = status
    await db.commit()
    return invoice


async def test_a_payable_invoice_still_gets_a_link(client, db, tenant, child, admin_user):
    invoice = await _invoice(db, tenant, child)

    response = await client.get(f"/invoices/{invoice.id}/checkout", headers=_headers(admin_user))

    assert response.status_code == 200, response.text
    assert response.json()["checkout_url"].startswith(settings.payme_checkout_base_url)


async def test_a_cancelled_invoice_gets_no_link(client, db, tenant, child, admin_user):
    invoice = await _invoice(db, tenant, child, status="cancelled")

    response = await client.get(f"/invoices/{invoice.id}/checkout", headers=_headers(admin_user))

    assert response.status_code == 400, response.text
    assert "bekor qilingan" in response.json()["detail"].lower()


async def test_an_invoice_awaiting_confirmation_gets_no_link(
    client, db, tenant, child, admin_user, teacher_user, background_tasks
):
    """Tarbiyachi naqdni qayd etgan, admin hali ko'rmagan."""
    invoice = await _invoice(db, tenant, child)
    child.group_id = teacher_user.group_id
    await db.commit()

    await record_manual_payment(
        db,
        tenant_id=tenant.id,
        invoice_id=invoice.id,
        role="teacher",
        user_id=teacher_user.id,
        method="cash",
        note=None,
        paid_date=None,
        background_tasks=background_tasks,
    )
    assert invoice.status == "pending_confirmation"

    response = await client.get(f"/invoices/{invoice.id}/checkout", headers=_headers(admin_user))

    assert response.status_code == 400, response.text
    assert "tasdiqlanishini kutmoqda" in response.json()["detail"].lower()


async def test_a_paid_invoice_gets_no_link(client, db, tenant, child, admin_user):
    invoice = await _invoice(db, tenant, child, status="paid")

    response = await client.get(f"/invoices/{invoice.id}/checkout", headers=_headers(admin_user))

    assert response.status_code == 400, response.text


async def test_a_partially_paid_invoice_can_still_be_topped_up(
    client, db, tenant, child, admin_user, background_tasks
):
    """Qisman to'langan invoys ochiq qoladi — qoldiqni to'lash yo'li yopilmasin."""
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
        amount=Decimal("500000"),
        background_tasks=background_tasks,
    )
    assert invoice.status == "partially_paid"

    response = await client.get(f"/invoices/{invoice.id}/checkout", headers=_headers(admin_user))

    assert response.status_code == 200, response.text
