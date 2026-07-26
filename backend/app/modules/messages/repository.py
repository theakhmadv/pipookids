import uuid

from sqlalchemy import or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.roles import Role
from app.modules.children.models import Child, ParentChild
from app.modules.messages.models import Message
from app.modules.users.models import User


async def create_message(
    db: AsyncSession,
    *,
    tenant_id: uuid.UUID,
    sender_id: uuid.UUID,
    scope: str,
    content: str,
    target_group_id: uuid.UUID | None,
    target_user_id: uuid.UUID | None,
) -> Message:
    message = Message(
        tenant_id=tenant_id,
        sender_id=sender_id,
        scope=scope,
        content=content,
        target_group_id=target_group_id,
        target_user_id=target_user_id,
    )
    db.add(message)
    await db.flush()
    return message


async def get_message(db: AsyncSession, *, message_id: uuid.UUID) -> Message | None:
    result = await db.execute(select(Message).where(Message.id == message_id))
    return result.scalar_one_or_none()


async def list_all_for_tenant(
    db: AsyncSession, *, tenant_id: uuid.UUID, limit: int | None = None, offset: int = 0
) -> list[Message]:
    query = select(Message).where(Message.tenant_id == tenant_id).order_by(Message.sent_at.desc()).offset(offset)
    if limit is not None:
        query = query.limit(limit)
    result = await db.execute(query)
    return list(result.scalars().all())


async def list_for_parent(
    db: AsyncSession,
    *,
    tenant_id: uuid.UUID,
    parent_id: uuid.UUID,
    group_ids: list[uuid.UUID],
    limit: int | None = None,
    offset: int = 0,
) -> list[Message]:
    conditions = [Message.scope == "tenant", Message.target_user_id == parent_id]
    if group_ids:
        conditions.append(Message.target_group_id.in_(group_ids))

    query = (
        select(Message)
        .where(Message.tenant_id == tenant_id, or_(*conditions))
        .order_by(Message.sent_at.desc())
        .offset(offset)
    )
    if limit is not None:
        query = query.limit(limit)
    result = await db.execute(query)
    return list(result.scalars().all())


async def list_for_teacher(
    db: AsyncSession,
    *,
    tenant_id: uuid.UUID,
    group_id: uuid.UUID | None,
    limit: int | None = None,
    offset: int = 0,
) -> list[Message]:
    conditions = [Message.scope == "tenant"]
    if group_id is not None:
        conditions.append(Message.target_group_id == group_id)

    query = (
        select(Message)
        .where(Message.tenant_id == tenant_id, or_(*conditions))
        .order_by(Message.sent_at.desc())
        .offset(offset)
    )
    if limit is not None:
        query = query.limit(limit)
    result = await db.execute(query)
    return list(result.scalars().all())


async def get_parent_group_ids(db: AsyncSession, *, tenant_id: uuid.UUID, parent_id: uuid.UUID) -> list[uuid.UUID]:
    result = await db.execute(
        select(Child.group_id)
        .join(ParentChild, ParentChild.child_id == Child.id)
        .where(Child.tenant_id == tenant_id, ParentChild.parent_id == parent_id, Child.group_id.is_not(None))
    )
    return [row[0] for row in result.all()]


async def get_recipient_parent_ids(
    db: AsyncSession,
    *,
    tenant_id: uuid.UUID,
    scope: str,
    target_group_id: uuid.UUID | None,
    target_user_id: uuid.UUID | None,
) -> list[uuid.UUID]:
    if scope == "individual":
        return [target_user_id] if target_user_id is not None else []

    if scope == "group":
        result = await db.execute(
            select(ParentChild.parent_id.distinct())
            .join(Child, Child.id == ParentChild.child_id)
            .where(Child.tenant_id == tenant_id, Child.group_id == target_group_id)
        )
        return [row[0] for row in result.all()]

    result = await db.execute(
        select(User.id).where(User.tenant_id == tenant_id, User.role == Role.PARENT.value)
    )
    return [row[0] for row in result.all()]


async def get_chat_ids_for_users(db: AsyncSession, *, user_ids: list[uuid.UUID]) -> list[str]:
    if not user_ids:
        return []
    result = await db.execute(
        select(User.telegram_chat_id).where(User.id.in_(user_ids), User.telegram_chat_id.is_not(None))
    )
    return [row[0] for row in result.all()]
