from sqlalchemy.ext.asyncio import AsyncSession

from app.core.roles import Role
from app.core.security import create_access_token, create_refresh_token, hash_password
from app.modules.tenants.repository import create_tenant
from app.modules.tenants.schemas import TenantOnboardRequest
from app.modules.users.repository import create_user, get_by_email


class TenantOnboardError(Exception):
    pass


async def onboard_tenant(db: AsyncSession, payload: TenantOnboardRequest) -> dict:
    if await get_by_email(db, payload.admin_email) is not None:
        raise TenantOnboardError("Bu email allaqachon ro'yxatdan o'tgan")

    tenant = await create_tenant(db, name=payload.tenant_name)
    admin = await create_user(
        db,
        tenant_id=tenant.id,
        role=Role.TENANT_ADMIN.value,
        email=payload.admin_email,
        phone=payload.admin_phone,
        password_hash=hash_password(payload.admin_password),
    )
    await db.commit()

    access_token = create_access_token(user_id=str(admin.id), tenant_id=str(tenant.id), role=admin.role)
    refresh_token = create_refresh_token(user_id=str(admin.id))
    return {"tenant": tenant, "access_token": access_token, "refresh_token": refresh_token}
