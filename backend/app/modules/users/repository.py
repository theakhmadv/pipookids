import uuid

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.users.models import User


async def get_by_email(db: AsyncSession, email: str) -> User | None:
    result = await db.execute(select(User).where(User.email == email))
    return result.scalar_one_or_none()


async def get_by_id(db: AsyncSession, user_id: uuid.UUID) -> User | None:
    result = await db.execute(select(User).where(User.id == user_id))
    return result.scalar_one_or_none()


async def create_user(
    db: AsyncSession,
    *,
    tenant_id: uuid.UUID | None,
    role: str,
    email: str,
    phone: str | None,
    password_hash: str,
) -> User:
    user = User(tenant_id=tenant_id, role=role, email=email, phone=phone, password_hash=password_hash)
    db.add(user)
    await db.flush()
    return user
