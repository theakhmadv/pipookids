from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.tenants.models import Tenant


async def create_tenant(db: AsyncSession, *, name: str) -> Tenant:
    tenant = Tenant(name=name)
    db.add(tenant)
    await db.flush()
    return tenant
