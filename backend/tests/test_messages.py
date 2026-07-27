import pytest

from app.modules.messages.schemas import MessageCreate
from app.modules.messages.service import (
    MESSAGE_SEND_LIMIT,
    MessageError,
    get_messages_for_claims,
    send_message,
)


async def _make_group(db, tenant, name="Boshqa guruh"):
    from app.modules.children.models import Group

    g = Group(tenant_id=tenant.id, name=name)
    db.add(g)
    await db.commit()
    return g


async def _make_group_with_parent(db, tenant, name="Boshqa guruh"):
    import uuid

    from app.modules.children.models import Child
    from app.modules.children.repository import link_parent
    from tests.conftest import make_user

    other_group = await _make_group(db, tenant, name=name)
    other_child = Child(tenant_id=tenant.id, group_id=other_group.id, first_name="Boshqa", last_name="Bola")
    db.add(other_child)
    await db.commit()
    other_parent = await make_user(
        db, tenant_id=tenant.id, role="parent", phone=f"99892{uuid.uuid4().int % 10**7:07d}"
    )
    await link_parent(db, parent_id=other_parent.id, child_id=other_child.id, relation="mother")
    await db.commit()
    return other_group, other_parent


async def test_teacher_sees_tenant_and_own_group_but_not_other_group(db, tenant, group, admin_user, teacher_user, background_tasks):
    other_group = await _make_group(db, tenant)

    await send_message(
        db,
        tenant_id=tenant.id,
        sender_id=admin_user.id,
        sender_role="tenant_admin",
        payload=MessageCreate(scope="tenant", content="Umumiy elon"),
        background_tasks=background_tasks,
    )
    await send_message(
        db,
        tenant_id=tenant.id,
        sender_id=admin_user.id,
        sender_role="tenant_admin",
        payload=MessageCreate(scope="group", content="Ozimning guruhim", target_group_id=group.id),
        background_tasks=background_tasks,
    )
    await send_message(
        db,
        tenant_id=tenant.id,
        sender_id=admin_user.id,
        sender_role="tenant_admin",
        payload=MessageCreate(scope="group", content="Boshqa guruh", target_group_id=other_group.id),
        background_tasks=background_tasks,
    )

    messages = await get_messages_for_claims(db, tenant_id=tenant.id, role="teacher", user_id=teacher_user.id)
    contents = {m.content for m in messages}

    assert "Umumiy elon" in contents
    assert "Ozimning guruhim" in contents
    assert "Boshqa guruh" not in contents


async def test_teacher_cannot_send_group_message_to_other_group(db, tenant, teacher_user, background_tasks):
    other_group = await _make_group(db, tenant)

    with pytest.raises(MessageError):
        await send_message(
            db,
            tenant_id=tenant.id,
            sender_id=teacher_user.id,
            sender_role="teacher",
            payload=MessageCreate(scope="group", content="Boshqa guruh", target_group_id=other_group.id),
            background_tasks=background_tasks,
        )


async def test_teacher_cannot_send_tenant_wide_message(db, tenant, teacher_user, background_tasks):
    with pytest.raises(MessageError):
        await send_message(
            db,
            tenant_id=tenant.id,
            sender_id=teacher_user.id,
            sender_role="teacher",
            payload=MessageCreate(scope="tenant", content="Umumiy elon"),
            background_tasks=background_tasks,
        )


async def test_teacher_can_message_own_group_parent_individually(db, tenant, teacher_user, parent_user, background_tasks):
    message = await send_message(
        db,
        tenant_id=tenant.id,
        sender_id=teacher_user.id,
        sender_role="teacher",
        payload=MessageCreate(
            scope="individual", content="Shaxsiy xabar", target_parent_phone=f"+{parent_user.phone}"
        ),
        background_tasks=background_tasks,
    )
    assert message.target_user_id == parent_user.id


async def test_teacher_cannot_message_parent_outside_own_group(db, tenant, teacher_user, background_tasks):
    _, other_parent = await _make_group_with_parent(db, tenant)

    with pytest.raises(MessageError):
        await send_message(
            db,
            tenant_id=tenant.id,
            sender_id=teacher_user.id,
            sender_role="teacher",
            payload=MessageCreate(
                scope="individual", content="Shaxsiy xabar", target_parent_phone=f"+{other_parent.phone}"
            ),
            background_tasks=background_tasks,
        )


async def test_teacher_cannot_see_individual_message_to_other_parent(
    db, tenant, admin_user, teacher_user, parent_user, background_tasks
):
    await send_message(
        db,
        tenant_id=tenant.id,
        sender_id=admin_user.id,
        sender_role="tenant_admin",
        payload=MessageCreate(
            scope="individual", content="Shaxsiy xabar", target_parent_phone=f"+{parent_user.phone}"
        ),
        background_tasks=background_tasks,
    )

    messages = await get_messages_for_claims(db, tenant_id=tenant.id, role="teacher", user_id=teacher_user.id)
    contents = {m.content for m in messages}
    assert "Shaxsiy xabar" not in contents


async def test_admin_sees_all_messages(db, tenant, admin_user, background_tasks):
    other_group = await _make_group(db, tenant)
    await send_message(
        db,
        tenant_id=tenant.id,
        sender_id=admin_user.id,
        sender_role="tenant_admin",
        payload=MessageCreate(scope="group", content="Boshqa guruh", target_group_id=other_group.id),
        background_tasks=background_tasks,
    )

    messages = await get_messages_for_claims(db, tenant_id=tenant.id, role="tenant_admin", user_id=admin_user.id)
    contents = {m.content for m in messages}
    assert "Boshqa guruh" in contents


async def test_messages_list_respects_limit(db, tenant, admin_user, background_tasks):
    for i in range(3):
        await send_message(
            db,
            tenant_id=tenant.id,
            sender_id=admin_user.id,
            sender_role="tenant_admin",
            payload=MessageCreate(scope="tenant", content=f"Xabar {i}"),
            background_tasks=background_tasks,
        )

    limited = await get_messages_for_claims(
        db, tenant_id=tenant.id, role="tenant_admin", user_id=admin_user.id, limit=1
    )
    assert len(limited) == 1

    all_messages = await get_messages_for_claims(db, tenant_id=tenant.id, role="tenant_admin", user_id=admin_user.id)
    assert len(all_messages) == 3


async def test_sending_too_many_messages_is_throttled(db, tenant, admin_user, background_tasks):
    for i in range(MESSAGE_SEND_LIMIT):
        await send_message(
            db,
            tenant_id=tenant.id,
            sender_id=admin_user.id,
            sender_role="tenant_admin",
            payload=MessageCreate(scope="tenant", content=f"Xabar {i}"),
            background_tasks=background_tasks,
        )

    with pytest.raises(MessageError, match="Juda ko'p xabar"):
        await send_message(
            db,
            tenant_id=tenant.id,
            sender_id=admin_user.id,
            sender_role="tenant_admin",
            payload=MessageCreate(scope="tenant", content="Ortiqcha xabar"),
            background_tasks=background_tasks,
        )


async def test_message_still_sends_when_redis_is_down(
    db, tenant, admin_user, background_tasks, monkeypatch
):
    """Redis o'chsa ham admin ota-onalarga xabar yubora olishi kerak.

    Spam cheklovi — himoya qatlami, xizmatning sharti emas. Ilgari Redis javob
    bermasa xabar yuborish 500 bilan qulardi.
    """
    from app.modules.messages import service as messages_service

    async def _boom(*args, **kwargs):
        raise ConnectionError("Redis javob bermayapti")

    monkeypatch.setattr(messages_service.redis_client, "incr", _boom)

    message = await send_message(
        db,
        tenant_id=tenant.id,
        sender_id=admin_user.id,
        sender_role="tenant_admin",
        payload=MessageCreate(scope="tenant", content="Redis o'chgan bo'lsa ham ketadi"),
        background_tasks=background_tasks,
    )
    assert message.scope == "tenant"
