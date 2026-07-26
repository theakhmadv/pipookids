"""Oylik invoys generatsiyasi uchun testlar — dublikat va nofaol bola himoyasi."""

from decimal import Decimal

import pytest

from app.modules.children.models import Child
from app.modules.invoices.schemas import InvoiceBulkGenerateRequest
from app.modules.invoices.service import InvoiceError, generate_monthly_invoices
from app.modules.invoices.repository import list_invoices


def _payload(period: str = "2026-09", group_id=None) -> InvoiceBulkGenerateRequest:
    return InvoiceBulkGenerateRequest(period=period, amount=Decimal("500000"), group_id=group_id)


async def test_running_generation_twice_does_not_create_duplicates(
    db, tenant, group, child, admin_user, background_tasks
):
    """Admin generatsiyani ikki marta bossa, ota-onaga ikkita to'lov talabi
    ketmasligi kerak."""
    first = await generate_monthly_invoices(
        db,
        tenant_id=tenant.id,
        payload=_payload(group_id=group.id),
        actor_user_id=admin_user.id,
        background_tasks=background_tasks,
    )
    second = await generate_monthly_invoices(
        db,
        tenant_id=tenant.id,
        payload=_payload(group_id=group.id),
        actor_user_id=admin_user.id,
        background_tasks=background_tasks,
    )

    assert len(first.created) == 1
    assert len(second.created) == 0
    assert second.skipped == 1

    invoices = await list_invoices(db, tenant_id=tenant.id, period="2026-09")
    assert len(invoices) == 1


async def test_generation_skips_inactive_children(db, tenant, group, child, admin_user, background_tasks):
    """Bog'chadan ketgan bolaga invoys chiqarilmasligi kerak."""
    departed = Child(
        tenant_id=tenant.id, group_id=group.id, first_name="Ketgan", last_name="Bola", is_active=False
    )
    db.add(departed)
    await db.commit()

    result = await generate_monthly_invoices(
        db,
        tenant_id=tenant.id,
        payload=_payload(group_id=group.id),
        actor_user_id=admin_user.id,
        background_tasks=background_tasks,
    )

    assert len(result.created) == 1
    assert result.created[0].child_id == child.id


async def test_cancelled_invoice_allows_regenerating_same_period(
    db, tenant, group, child, admin_user, background_tasks
):
    """Xato summa bilan chiqarilgan invoysni bekor qilgach, o'sha davr uchun
    yangisini chiqarish mumkin bo'lishi kerak."""
    first = await generate_monthly_invoices(
        db,
        tenant_id=tenant.id,
        payload=_payload(group_id=group.id),
        actor_user_id=admin_user.id,
        background_tasks=background_tasks,
    )
    first.created[0].status = "cancelled"
    await db.commit()

    second = await generate_monthly_invoices(
        db,
        tenant_id=tenant.id,
        payload=_payload(group_id=group.id),
        actor_user_id=admin_user.id,
        background_tasks=background_tasks,
    )

    assert len(second.created) == 1
    assert second.skipped == 0


async def test_unique_index_blocks_duplicate_bulk_at_database_level(db, tenant, child):
    """Xizmat qatlamidagi tekshiruv chetlab o'tilsa ham, baza generatsiya
    dublikatini to'sadi."""
    from sqlalchemy.exc import IntegrityError

    from app.modules.invoices.repository import create_invoice

    await create_invoice(
        db,
        tenant_id=tenant.id,
        child_id=child.id,
        period="2026-10",
        amount=Decimal("100000"),
        source="bulk",
    )
    await db.commit()

    with pytest.raises(IntegrityError):
        await create_invoice(
            db,
            tenant_id=tenant.id,
            child_id=child.id,
            period="2026-10",
            amount=Decimal("100000"),
            source="bulk",
        )
        await db.commit()
    await db.rollback()


async def test_multiple_manual_invoices_per_month_are_allowed(db, tenant, child, admin_user, background_tasks):
    """Bir oy ichida bolaga bir nechta qo'lda invoys chiqarish mumkin bo'lishi kerak
    — oylik to'lov, ovqat, ekskursiya kabi alohida xarajatlar uchun."""
    from app.modules.invoices.schemas import InvoiceCreate
    from app.modules.invoices.service import add_invoice

    for label, amount_value in [("Ovqat", "150000"), ("Ekskursiya", "80000"), ("To'garak", "200000")]:
        await add_invoice(
            db,
            tenant_id=tenant.id,
            payload=InvoiceCreate(
                child_id=child.id, period="2026-11", amount=Decimal(amount_value), comment=label
            ),
            actor_user_id=admin_user.id,
            background_tasks=background_tasks,
        )

    invoices = await list_invoices(db, tenant_id=tenant.id, period="2026-11")
    assert len(invoices) == 3
    assert all(inv.source == "manual" for inv in invoices)


async def test_manual_invoice_does_not_block_monthly_generation(
    db, tenant, group, child, admin_user, background_tasks
):
    """Qo'lda qo'shilgan qo'shimcha xarajat oylik generatsiyani to'smasligi kerak."""
    from app.modules.invoices.schemas import InvoiceCreate
    from app.modules.invoices.service import add_invoice

    await add_invoice(
        db,
        tenant_id=tenant.id,
        payload=InvoiceCreate(
            child_id=child.id, period="2026-12", amount=Decimal("150000"), comment="Ovqat"
        ),
        actor_user_id=admin_user.id,
        background_tasks=background_tasks,
    )

    result = await generate_monthly_invoices(
        db,
        tenant_id=tenant.id,
        payload=_payload(period="2026-12", group_id=group.id),
        actor_user_id=admin_user.id,
        background_tasks=background_tasks,
    )

    assert len(result.created) == 1
    assert result.created[0].source == "bulk"
    assert len(await list_invoices(db, tenant_id=tenant.id, period="2026-12")) == 2
