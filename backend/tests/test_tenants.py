import uuid
from datetime import date
from decimal import Decimal

import pytest
from sqlalchemy import select

from app.core.roles import Role
from app.modules.attendance.models import Attendance
from app.modules.audit.models import AuditLog
from app.modules.invoices.models import Invoice, InvoiceReminder, Payment
from app.modules.messages.models import Message
from app.modules.tenants.schemas import (
    TenantAdminCreateRequest,
    TenantAdminUpdateRequest,
    TenantCreateRequest,
    TenantUpdateRequest,
)
from app.modules.tenants.service import (
    TenantAccessError,
    TenantAdminCreateError,
    TenantUpdateError,
    add_tenant_admin,
    create_tenant_org,
    delete_tenant,
    get_all_tenants_summary,
    get_platform_summary,
    get_tenant_detail,
    remove_tenant_admin,
    update_tenant_admin,
    update_tenant_info,
    update_tenant_status,
)
from app.modules.tenants.repository import get_tenant
from app.modules.users.models import User


def _tenant_payload(**overrides) -> TenantCreateRequest:
    defaults = dict(name="Yangi bog'cha", inn="123456789", license_number="LIC-1", address="Toshkent")
    defaults.update(overrides)
    return TenantCreateRequest(**defaults)


async def test_create_tenant_org(db):
    tenant = await create_tenant_org(db, _tenant_payload())
    assert tenant.name == "Yangi bog'cha"
    assert tenant.plan == "trial"
    assert tenant.inn == "123456789"


async def test_add_tenant_admin(db, tenant):
    admin = await add_tenant_admin(
        db,
        tenant_id=tenant.id,
        payload=TenantAdminCreateRequest(
            first_name="Admin", last_name="Ismi", email="new-admin@test.uz", password="Testpass123"
        ),
    )
    assert admin.role == Role.TENANT_ADMIN.value
    assert admin.tenant_id == tenant.id


async def test_add_tenant_admin_duplicate_email_fails(db, tenant):
    payload = TenantAdminCreateRequest(
        first_name="Admin", last_name="Ismi", email="dup-admin@test.uz", password="Testpass123"
    )
    await add_tenant_admin(db, tenant_id=tenant.id, payload=payload)

    with pytest.raises(TenantAdminCreateError):
        await add_tenant_admin(db, tenant_id=tenant.id, payload=payload)


async def test_tenant_admin_can_view_own_tenant(db, tenant, admin_user):
    detail = await get_tenant_detail(
        db, tenant_id=tenant.id, role="tenant_admin", user_tenant_id=tenant.id
    )
    assert detail.id == tenant.id
    assert any(a.id == admin_user.id for a in detail.admins)


async def test_tenant_admin_cannot_view_other_tenant(db, tenant):
    other_tenant_id = uuid.uuid4()
    with pytest.raises(TenantAccessError):
        await get_tenant_detail(db, tenant_id=other_tenant_id, role="tenant_admin", user_tenant_id=tenant.id)


async def test_super_admin_can_view_any_tenant(db, tenant):
    detail = await get_tenant_detail(db, tenant_id=tenant.id, role="super_admin", user_tenant_id=None)
    assert detail.id == tenant.id


async def test_a_parent_does_not_see_the_admins_email(db, tenant, admin_user, parent_user):
    """Adminning pochtasi — uning kirish nomi.

    Bu so'rovni bog'chaning har qanday foydalanuvchisi yubora oladi, ota-ona
    ham. Ism qoladi — kimga murojaat qilishni bilish uchun shuning o'zi
    yetadi — lekin parol tanlashga urinadigan odamga yarim ishni tayyorlab
    berishning hojati yo'q.
    """
    detail = await get_tenant_detail(db, tenant_id=tenant.id, role="parent", user_tenant_id=tenant.id)

    admin = next(a for a in detail.admins if a.id == admin_user.id)
    assert admin.email is None
    assert admin.first_name == admin_user.first_name

    # Adminning o'ziga esa ko'rinadi — u baribir o'z ro'yxatini boshqaradi.
    own = await get_tenant_detail(db, tenant_id=tenant.id, role="tenant_admin", user_tenant_id=tenant.id)
    assert next(a for a in own.admins if a.id == admin_user.id).email == admin_user.email


async def test_tenant_detail_includes_counts(db, tenant, group, child, admin_user, teacher_user, parent_user):
    detail = await get_tenant_detail(db, tenant_id=tenant.id, role="super_admin", user_tenant_id=None)
    assert detail.children_count == 1
    assert detail.staff_count == 1
    assert detail.parents_count == 1


async def test_tenants_summary_includes_counts(db, tenant, group, child, teacher_user):
    summary = await get_all_tenants_summary(db)
    row = next(t for t in summary if t.id == tenant.id)
    assert row.children_count == 1
    assert row.staff_count == 1


async def test_update_tenant_status(db, tenant, admin_user):
    updated = await update_tenant_status(
        db, tenant_id=tenant.id, status="suspended", actor_user_id=admin_user.id
    )
    assert updated.status == "suspended"

    with pytest.raises(TenantUpdateError):
        await update_tenant_status(db, tenant_id=tenant.id, status="bogus", actor_user_id=admin_user.id)


async def test_update_tenant_info(db, tenant, admin_user):
    updated = await update_tenant_info(
        db,
        tenant_id=tenant.id,
        payload=TenantUpdateRequest(name="Yangilangan nom", address="Yangi manzil"),
        actor_user_id=admin_user.id,
    )
    assert updated.name == "Yangilangan nom"
    assert updated.address == "Yangi manzil"
    # Fields not included in the patch stay untouched
    assert updated.inn == tenant.inn


async def test_update_tenant_admin_fields_and_status(db, tenant, admin_user):
    updated = await update_tenant_admin(
        db,
        tenant_id=tenant.id,
        admin_id=admin_user.id,
        payload=TenantAdminUpdateRequest(first_name="Yangi", is_active=False),
        actor_user_id=admin_user.id,
    )
    assert updated.first_name == "Yangi"
    assert updated.is_active is False


async def test_update_tenant_admin_duplicate_email_fails(db, tenant, admin_user):
    other = await add_tenant_admin(
        db,
        tenant_id=tenant.id,
        payload=TenantAdminCreateRequest(
            first_name="Ikkinchi", last_name="Admin", email="second-admin@test.uz", password="Testpass123"
        ),
    )
    with pytest.raises(TenantAdminCreateError):
        await update_tenant_admin(
            db,
            tenant_id=tenant.id,
            admin_id=other.id,
            payload=TenantAdminUpdateRequest(email=admin_user.email),
            actor_user_id=admin_user.id,
        )


async def test_cannot_update_admin_for_other_tenant(db, tenant, admin_user):
    other_tenant = await create_tenant_org(db, _tenant_payload(name="Boshqa bog'cha"))
    with pytest.raises(TenantAccessError):
        await update_tenant_admin(
            db,
            tenant_id=other_tenant.id,
            admin_id=admin_user.id,
            payload=TenantAdminUpdateRequest(is_active=False),
            actor_user_id=admin_user.id,
        )


async def test_remove_tenant_admin(db, tenant, admin_user):
    from tests.conftest import make_user

    super_admin = await make_user(db, tenant_id=None, role="super_admin", email="super@test.uz")

    await remove_tenant_admin(db, tenant_id=tenant.id, admin_id=admin_user.id, actor_user_id=super_admin.id)
    detail = await get_tenant_detail(db, tenant_id=tenant.id, role="super_admin", user_tenant_id=None)
    assert all(a.id != admin_user.id for a in detail.admins)


async def test_remove_tenant_admin_with_sent_messages_fails_cleanly(db, tenant, admin_user):
    from app.modules.messages.models import Message
    from app.modules.users.repository import get_by_id
    from tests.conftest import make_user

    super_admin = await make_user(db, tenant_id=None, role="super_admin", email="super2@test.uz")
    admin_id = admin_user.id
    db.add(Message(tenant_id=tenant.id, sender_id=admin_id, scope="group", content="Salom"))
    await db.commit()

    with pytest.raises(TenantUpdateError):
        await remove_tenant_admin(db, tenant_id=tenant.id, admin_id=admin_id, actor_user_id=super_admin.id)

    # Admin haligacha mavjud — o'chirish muvaffaqiyatsiz bo'lganda yozuv saqlanib qolishi kerak
    assert await get_by_id(db, admin_id) is not None


async def test_nurse_counts_as_staff_everywhere(db, tenant, group, child, teacher_user, nurse_user):
    """Hamshira ham xodim.

    Sanoq faqat tarbiyachini hisoblaganida, hamshira roli qo'shilgach u hech
    bir ko'rsatkichda ko'rinmay qoldi: 5 tarbiyachi va 1 hamshirasi bor
    bog'cha uch joyda ham "5 xodim" bo'lib turardi. Uchalasi bir xil qoidaga
    tayanishi kerak, shuning uchun uchalasi ham shu yerda tekshiriladi.
    """
    detail = await get_tenant_detail(db, tenant_id=tenant.id, role="super_admin", user_tenant_id=None)
    row = next(t for t in await get_all_tenants_summary(db) if t.id == tenant.id)
    platform = await get_platform_summary(db)

    assert detail.staff_count == 2
    assert row.staff_count == 2
    assert platform.total_staff >= 2


async def test_platform_summary(db, tenant, group, child, admin_user, teacher_user, parent_user):
    summary = await get_platform_summary(db)
    assert summary.total_tenants >= 1
    assert summary.total_children >= 1
    assert summary.total_staff >= 1
    assert summary.total_parents >= 1


async def test_delete_tenant_cascades_all_related_data(
    db, tenant, group, child, admin_user, teacher_user, parent_user
):
    invoice = Invoice(tenant_id=tenant.id, child_id=child.id, period="2026-01", amount=Decimal("100000"))
    db.add(invoice)
    await db.flush()

    payment = Payment(invoice_id=invoice.id, amount=invoice.amount, idempotency_key="test-idem-1")
    reminder = InvoiceReminder(invoice_id=invoice.id, chat_id="123", message_id=1)
    message = Message(
        tenant_id=tenant.id, sender_id=admin_user.id, scope="group", content="Salom", target_group_id=group.id
    )
    attendance = Attendance(child_id=child.id, date=date(2026, 1, 1), status="present", marked_by=teacher_user.id)
    audit_log = AuditLog(tenant_id=tenant.id, actor_user_id=admin_user.id, action="test.action", entity_type="test")
    db.add_all([payment, reminder, message, attendance, audit_log])
    await db.commit()

    tenant_id = tenant.id
    await delete_tenant(db, tenant_id=tenant_id)

    assert await get_tenant(db, tenant_id=tenant_id) is None
    assert (await db.execute(select(Invoice).where(Invoice.tenant_id == tenant_id))).first() is None
    assert (await db.execute(select(Payment).where(Payment.invoice_id == invoice.id))).first() is None
    assert (
        await db.execute(select(InvoiceReminder).where(InvoiceReminder.invoice_id == invoice.id))
    ).first() is None
    assert (await db.execute(select(Message).where(Message.tenant_id == tenant_id))).first() is None
    assert (await db.execute(select(Attendance).where(Attendance.child_id == child.id))).first() is None
    assert (await db.execute(select(AuditLog).where(AuditLog.tenant_id == tenant_id))).first() is None
    assert (
        await db.execute(select(User).where(User.tenant_id == tenant_id))
    ).first() is None


async def test_delete_tenant_not_found(db):
    with pytest.raises(TenantAccessError):
        await delete_tenant(db, tenant_id=uuid.uuid4())
