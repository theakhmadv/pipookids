import uuid

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.roles import Role
from app.core.security import hash_password
from app.modules.tenants.models import Tenant
from app.modules.tenants.repository import create_tenant, get_tenant, list_tenants
from app.modules.tenants.schemas import (
    TenantAdminCreateRequest,
    TenantAdminOut,
    TenantCreateRequest,
    TenantDetailOut,
)
from app.modules.users.models import User
from app.modules.users.repository import create_user, get_by_email, list_by_tenant


class TenantAccessError(Exception):
    pass


class TenantAdminCreateError(Exception):
    pass


async def create_tenant_org(db: AsyncSession, payload: TenantCreateRequest) -> Tenant:
    tenant = await create_tenant(
        db,
        name=payload.name,
        inn=payload.inn,
        license_number=payload.license_number,
        address=payload.address,
        phone=payload.phone,
        plan=payload.plan,
    )
    await db.commit()
    return tenant


async def get_all_tenants(db: AsyncSession) -> list[Tenant]:
    return await list_tenants(db)


async def get_tenant_detail(db: AsyncSession, *, tenant_id: uuid.UUID, role: str, user_tenant_id: uuid.UUID | None) -> TenantDetailOut:
    if role != Role.SUPER_ADMIN.value and tenant_id != user_tenant_id:
        raise TenantAccessError("Bu bog'cha ma'lumotlariga ruxsatingiz yo'q")

    tenant = await get_tenant(db, tenant_id=tenant_id)
    if tenant is None:
        raise TenantAccessError("Bog'cha topilmadi")

    admins = await list_by_tenant(db, tenant_id=tenant_id, role=Role.TENANT_ADMIN.value)

    return TenantDetailOut(
        id=tenant.id,
        name=tenant.name,
        plan=tenant.plan,
        status=tenant.status,
        subscription_status=tenant.subscription_status,
        inn=tenant.inn,
        license_number=tenant.license_number,
        address=tenant.address,
        phone=tenant.phone,
        created_at=tenant.created_at,
        admins=[TenantAdminOut.model_validate(a) for a in admins],
    )


async def add_tenant_admin(db: AsyncSession, *, tenant_id: uuid.UUID, payload: TenantAdminCreateRequest) -> User:
    tenant = await get_tenant(db, tenant_id=tenant_id)
    if tenant is None:
        raise TenantAccessError("Bog'cha topilmadi")

    if await get_by_email(db, payload.email) is not None:
        raise TenantAdminCreateError("Bu email allaqachon ro'yxatdan o'tgan")

    admin = await create_user(
        db,
        tenant_id=tenant_id,
        role=Role.TENANT_ADMIN.value,
        first_name=payload.first_name,
        last_name=payload.last_name,
        email=payload.email,
        phone=payload.phone,
        password_hash=hash_password(payload.password),
    )
    await db.commit()
    return admin
