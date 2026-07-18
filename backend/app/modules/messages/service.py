import secrets
import uuid

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.core.redis import redis_client
from app.core.roles import Role
from app.modules.children.repository import get_group
from app.modules.messages.models import Message
from app.modules.messages.repository import (
    create_message,
    get_chat_ids_for_users,
    get_parent_group_ids,
    get_recipient_parent_ids,
    list_all_for_tenant,
    list_for_parent,
)
from app.modules.messages.schemas import MessageCreate
from app.modules.messages.telegram_client import broadcast_telegram_message
from app.modules.users.repository import get_by_email


class MessageError(Exception):
    pass


async def send_message(
    db: AsyncSession, *, tenant_id: uuid.UUID, sender_id: uuid.UUID, sender_role: str, payload: MessageCreate
) -> Message:
    if sender_role == Role.TEACHER.value and payload.scope != "group":
        raise MessageError("Tarbiyachi faqat o'z guruhiga xabar yubora oladi")

    if payload.scope == "group":
        if payload.target_group_id is None:
            raise MessageError("Guruh tanlanmagan")
        group = await get_group(db, tenant_id=tenant_id, group_id=payload.target_group_id)
        if group is None:
            raise MessageError("Guruh topilmadi")

    target_user_id: uuid.UUID | None = None
    if payload.scope == "individual":
        if payload.target_parent_email is None:
            raise MessageError("Qabul qiluvchi tanlanmagan")
        recipient = await get_by_email(db, payload.target_parent_email)
        if recipient is None or recipient.tenant_id != tenant_id or recipient.role != Role.PARENT.value:
            raise MessageError("Qabul qiluvchi ota-ona topilmadi")
        target_user_id = recipient.id

    message = await create_message(
        db,
        tenant_id=tenant_id,
        sender_id=sender_id,
        scope=payload.scope,
        content=payload.content,
        target_group_id=payload.target_group_id,
        target_user_id=target_user_id,
    )
    await db.commit()

    parent_ids = await get_recipient_parent_ids(
        db,
        tenant_id=tenant_id,
        scope=payload.scope,
        target_group_id=payload.target_group_id,
        target_user_id=target_user_id,
    )
    chat_ids = await get_chat_ids_for_users(db, user_ids=parent_ids)
    await broadcast_telegram_message(chat_ids, payload.content)

    return message


async def get_messages_for_claims(
    db: AsyncSession, *, tenant_id: uuid.UUID, role: str, user_id: uuid.UUID
) -> list[Message]:
    if role == Role.PARENT.value:
        group_ids = await get_parent_group_ids(db, tenant_id=tenant_id, parent_id=user_id)
        return await list_for_parent(db, tenant_id=tenant_id, parent_id=user_id, group_ids=group_ids)
    return await list_all_for_tenant(db, tenant_id=tenant_id)


TELEGRAM_LINK_KEY_PREFIX = "telegram_link:"


async def generate_telegram_link_code(*, user_id: uuid.UUID) -> str:
    code = secrets.token_urlsafe(6)
    await redis_client.set(
        f"{TELEGRAM_LINK_KEY_PREFIX}{code}",
        str(user_id),
        ex=settings.telegram_link_token_expire_minutes * 60,
    )
    return code


async def resolve_telegram_link_code(*, code: str) -> uuid.UUID | None:
    key = f"{TELEGRAM_LINK_KEY_PREFIX}{code}"
    user_id = await redis_client.getdel(key)
    if user_id is None:
        return None
    return uuid.UUID(user_id)
