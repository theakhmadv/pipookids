import uuid

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.phone import normalize_phone
from app.core.redis import redis_client
from app.core.roles import Role
from app.core.telegram import broadcast_telegram_message
from app.modules.children.repository import get_group, get_group_for_teacher
from app.modules.messages.models import Message
from app.modules.messages.repository import (
    create_message,
    get_chat_ids_for_users,
    get_parent_group_ids,
    get_recipient_parent_ids,
    list_all_for_tenant,
    list_for_parent,
    list_for_teacher,
)
from app.modules.messages.schemas import MessageCreate
from app.modules.users.repository import get_by_phone


class MessageError(Exception):
    pass


MESSAGE_SEND_LIMIT = 30
MESSAGE_SEND_WINDOW_SECONDS = 10 * 60


async def _enforce_message_send_limit(sender_id: uuid.UUID) -> None:
    """Bitta yuboruvchi qisqa vaqt ichida cheksiz xabar (va shu orqali Telegram
    orqali spam) yubormasligi uchun cheklov qo'yadi."""
    key = f"message_send:{sender_id}"
    count = await redis_client.incr(key)
    if count == 1:
        await redis_client.expire(key, MESSAGE_SEND_WINDOW_SECONDS)
    if count > MESSAGE_SEND_LIMIT:
        raise MessageError("Juda ko'p xabar yuborildi. Iltimos, birozdan so'ng qayta urinib ko'ring.")


async def send_message(
    db: AsyncSession, *, tenant_id: uuid.UUID, sender_id: uuid.UUID, sender_role: str, payload: MessageCreate
) -> Message:
    await _enforce_message_send_limit(sender_id)

    if sender_role == Role.TEACHER.value and payload.scope == "tenant":
        raise MessageError("Tarbiyachi faqat o'z guruhiga yoki guruhidagi ota-onalarga xabar yubora oladi")

    if payload.scope == "group":
        if payload.target_group_id is None:
            raise MessageError("Guruh tanlanmagan")
        group = await get_group(db, tenant_id=tenant_id, group_id=payload.target_group_id)
        if group is None:
            raise MessageError("Guruh topilmadi")

        if sender_role == Role.TEACHER.value:
            teacher_group = await get_group_for_teacher(db, tenant_id=tenant_id, teacher_id=sender_id)
            if teacher_group is None or teacher_group.id != payload.target_group_id:
                raise MessageError("Tarbiyachi faqat o'z guruhiga xabar yubora oladi")

    target_user_id: uuid.UUID | None = None
    if payload.scope == "individual":
        if payload.target_parent_phone is None:
            raise MessageError("Qabul qiluvchi tanlanmagan")
        recipient = await get_by_phone(db, normalize_phone(payload.target_parent_phone))
        if recipient is None or recipient.tenant_id != tenant_id or recipient.role != Role.PARENT.value:
            raise MessageError("Qabul qiluvchi ota-ona topilmadi")

        if sender_role == Role.TEACHER.value:
            teacher_group = await get_group_for_teacher(db, tenant_id=tenant_id, teacher_id=sender_id)
            parent_group_ids = await get_parent_group_ids(db, tenant_id=tenant_id, parent_id=recipient.id)
            if teacher_group is None or teacher_group.id not in parent_group_ids:
                raise MessageError("Tarbiyachi faqat o'z guruhidagi ota-onalarga xabar yubora oladi")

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
    db: AsyncSession,
    *,
    tenant_id: uuid.UUID,
    role: str,
    user_id: uuid.UUID,
    limit: int | None = None,
    offset: int = 0,
) -> list[Message]:
    if role == Role.PARENT.value:
        group_ids = await get_parent_group_ids(db, tenant_id=tenant_id, parent_id=user_id)
        return await list_for_parent(
            db, tenant_id=tenant_id, parent_id=user_id, group_ids=group_ids, limit=limit, offset=offset
        )
    if role == Role.TEACHER.value:
        teacher_group = await get_group_for_teacher(db, tenant_id=tenant_id, teacher_id=user_id)
        return await list_for_teacher(
            db,
            tenant_id=tenant_id,
            group_id=teacher_group.id if teacher_group else None,
            limit=limit,
            offset=offset,
        )
    return await list_all_for_tenant(db, tenant_id=tenant_id, limit=limit, offset=offset)
