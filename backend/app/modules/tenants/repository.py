import uuid

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.tenants.models import Tenant


async def create_tenant(
    db: AsyncSession,
    *,
    name: str,
    inn: str | None = None,
    license_number: str | None = None,
    address: str | None = None,
    phone: str | None = None,
    plan: str = "trial",
) -> Tenant:
    tenant = Tenant(
        name=name,
        inn=inn,
        license_number=license_number,
        address=address,
        phone=phone,
        plan=plan,
    )
    db.add(tenant)
    await db.flush()
    return tenant


async def get_tenant(db: AsyncSession, *, tenant_id: uuid.UUID) -> Tenant | None:
    result = await db.execute(select(Tenant).where(Tenant.id == tenant_id))
    return result.scalar_one_or_none()


async def list_tenants(db: AsyncSession) -> list[Tenant]:
    result = await db.execute(select(Tenant).order_by(Tenant.name))
    return list(result.scalars().all())
