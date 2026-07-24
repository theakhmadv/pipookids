from app.modules.messages.schemas import MessageCreate
from app.modules.messages.service import get_messages_for_claims, send_message


async def _make_group(db, tenant, name="Boshqa guruh"):
    from app.modules.children.models import Group

    g = Group(tenant_id=tenant.id, name=name)
    db.add(g)
    await db.commit()
    return g


async def test_teacher_sees_tenant_and_own_group_but_not_other_group(db, tenant, group, admin_user, teacher_user):
    other_group = await _make_group(db, tenant)

    await send_message(
        db,
        tenant_id=tenant.id,
        sender_id=admin_user.id,
        sender_role="tenant_admin",
        payload=MessageCreate(scope="tenant", content="Umumiy elon"),
    )
    await send_message(
        db,
        tenant_id=tenant.id,
        sender_id=admin_user.id,
        sender_role="tenant_admin",
        payload=MessageCreate(scope="group", content="Ozimning guruhim", target_group_id=group.id),
    )
    await send_message(
        db,
        tenant_id=tenant.id,
        sender_id=admin_user.id,
        sender_role="tenant_admin",
        payload=MessageCreate(scope="group", content="Boshqa guruh", target_group_id=other_group.id),
    )

    messages = await get_messages_for_claims(db, tenant_id=tenant.id, role="teacher", user_id=teacher_user.id)
    contents = {m.content for m in messages}

    assert "Umumiy elon" in contents
    assert "Ozimning guruhim" in contents
    assert "Boshqa guruh" not in contents


async def test_teacher_cannot_see_individual_message_to_other_parent(
    db, tenant, admin_user, teacher_user, parent_user
):
    await send_message(
        db,
        tenant_id=tenant.id,
        sender_id=admin_user.id,
        sender_role="tenant_admin",
        payload=MessageCreate(
            scope="individual", content="Shaxsiy xabar", target_parent_phone=f"+{parent_user.phone}"
        ),
    )

    messages = await get_messages_for_claims(db, tenant_id=tenant.id, role="teacher", user_id=teacher_user.id)
    contents = {m.content for m in messages}
    assert "Shaxsiy xabar" not in contents


async def test_admin_sees_all_messages(db, tenant, admin_user):
    other_group = await _make_group(db, tenant)
    await send_message(
        db,
        tenant_id=tenant.id,
        sender_id=admin_user.id,
        sender_role="tenant_admin",
        payload=MessageCreate(scope="group", content="Boshqa guruh", target_group_id=other_group.id),
    )

    messages = await get_messages_for_claims(db, tenant_id=tenant.id, role="tenant_admin", user_id=admin_user.id)
    contents = {m.content for m in messages}
    assert "Boshqa guruh" in contents


async def test_messages_list_respects_limit(db, tenant, admin_user):
    for i in range(3):
        await send_message(
            db,
            tenant_id=tenant.id,
            sender_id=admin_user.id,
            sender_role="tenant_admin",
            payload=MessageCreate(scope="tenant", content=f"Xabar {i}"),
        )

    limited = await get_messages_for_claims(
        db, tenant_id=tenant.id, role="tenant_admin", user_id=admin_user.id, limit=1
    )
    assert len(limited) == 1

    all_messages = await get_messages_for_claims(db, tenant_id=tenant.id, role="tenant_admin", user_id=admin_user.id)
    assert len(all_messages) == 3
