import uuid

import pytest

from app.core.roles import Role
from app.modules.tenants.schemas import TenantAdminCreateRequest, TenantCreateRequest
from app.modules.tenants.service import (
    TenantAccessError,
    TenantAdminCreateError,
    add_tenant_admin,
    create_tenant_org,
    get_tenant_detail,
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
