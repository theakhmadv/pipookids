import uuid

import pytest

from app.core.roles import Role
from app.modules.tenants.schemas import TenantAdminCreateRequest, TenantCreateRequest
from app.modules.tenants.service import (
    TenantAccessError,
    TenantAdminCreateError,
    TenantUpdateError,
    add_tenant_admin,
    create_tenant_org,
    get_all_tenants_summary,
    get_platform_summary,
    get_tenant_detail,
    remove_tenant_admin,
    update_tenant_admin_status,
    update_tenant_status,
)


async def test_create_tenant_org(db):
    tenant = await create_tenant_org(db, TenantCreateRequest(name="Yangi bog'cha"))
    assert tenant.name == "Yangi bog'cha"
    assert tenant.plan == "trial"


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


async def test_update_tenant_admin_status(db, tenant, admin_user):
    updated = await update_tenant_admin_status(
        db, tenant_id=tenant.id, admin_id=admin_user.id, is_active=False, actor_user_id=admin_user.id
    )
    assert updated.is_active is False


async def test_cannot_update_admin_status_for_other_tenant(db, tenant, admin_user):
    other_tenant = await create_tenant_org(db, TenantCreateRequest(name="Boshqa bog'cha"))
    with pytest.raises(TenantAccessError):
        await update_tenant_admin_status(
            db, tenant_id=other_tenant.id, admin_id=admin_user.id, is_active=False, actor_user_id=admin_user.id
        )


async def test_remove_tenant_admin(db, tenant, admin_user):
    from tests.conftest import make_user

    super_admin = await make_user(db, tenant_id=None, role="super_admin", email="super@test.uz")

    await remove_tenant_admin(db, tenant_id=tenant.id, admin_id=admin_user.id, actor_user_id=super_admin.id)
    detail = await get_tenant_detail(db, tenant_id=tenant.id, role="super_admin", user_tenant_id=None)
    assert all(a.id != admin_user.id for a in detail.admins)


async def test_platform_summary(db, tenant, group, child, admin_user, teacher_user, parent_user):
    summary = await get_platform_summary(db)
    assert summary.total_tenants >= 1
    assert summary.total_children >= 1
    assert summary.total_staff >= 1
    assert summary.total_parents >= 1
