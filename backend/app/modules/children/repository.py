import uuid
from datetime import date

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.children.models import Child, Group, ParentChild


async def create_group(db: AsyncSession, *, tenant_id: uuid.UUID, name: str, age_range: str | None) -> Group:
    group = Group(tenant_id=tenant_id, name=name, age_range=age_range)
    db.add(group)
    await db.flush()
    return group


async def get_group(db: AsyncSession, *, tenant_id: uuid.UUID, group_id: uuid.UUID) -> Group | None:
    result = await db.execute(
        select(Group).where(Group.id == group_id, Group.tenant_id == tenant_id)
    )
    return result.scalar_one_or_none()


async def list_groups(db: AsyncSession, *, tenant_id: uuid.UUID) -> list[Group]:
    result = await db.execute(select(Group).where(Group.tenant_id == tenant_id).order_by(Group.name))
    return list(result.scalars().all())


async def create_child(
    db: AsyncSession,
    *,
    tenant_id: uuid.UUID,
    full_name: str,
    birth_date: date | None,
    group_id: uuid.UUID | None,
) -> Child:
    child = Child(tenant_id=tenant_id, full_name=full_name, birth_date=birth_date, group_id=group_id)
    db.add(child)
    await db.flush()
    return child


async def get_child(db: AsyncSession, *, tenant_id: uuid.UUID, child_id: uuid.UUID) -> Child | None:
    result = await db.execute(
        select(Child).where(Child.id == child_id, Child.tenant_id == tenant_id)
    )
    return result.scalar_one_or_none()


async def list_children(
    db: AsyncSession, *, tenant_id: uuid.UUID, group_id: uuid.UUID | None = None
) -> list[Child]:
    query = select(Child).where(Child.tenant_id == tenant_id)
    if group_id is not None:
        query = query.where(Child.group_id == group_id)
    result = await db.execute(query.order_by(Child.full_name))
    return list(result.scalars().all())


async def list_children_for_parent(
    db: AsyncSession, *, tenant_id: uuid.UUID, parent_id: uuid.UUID
) -> list[Child]:
    result = await db.execute(
        select(Child)
        .join(ParentChild, ParentChild.child_id == Child.id)
        .where(Child.tenant_id == tenant_id, ParentChild.parent_id == parent_id)
        .order_by(Child.full_name)
    )
    return list(result.scalars().all())


async def link_parent(db: AsyncSession, *, parent_id: uuid.UUID, child_id: uuid.UUID) -> ParentChild:
    link = ParentChild(parent_id=parent_id, child_id=child_id)
    db.add(link)
    await db.flush()
    return link


async def is_parent_of_child(db: AsyncSession, *, parent_id: uuid.UUID, child_id: uuid.UUID) -> bool:
    result = await db.execute(
        select(ParentChild).where(ParentChild.parent_id == parent_id, ParentChild.child_id == child_id)
    )
    return result.scalar_one_or_none() is not None
