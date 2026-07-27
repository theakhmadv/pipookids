"""Guruhlar sahifasi ortidagi qoidalar.

Guruh — davomat, tarbiyachi ko'rinishi va hisobotlarning tayanchi, shuning uchun
uni o'chirish va tarbiyachi biriktirish alohida tekshiriladi.
"""

import pytest

from app.modules.children.models import Child
from app.modules.children.repository import create_child, get_group_for_teacher
from app.modules.children.schemas import GroupCreate, GroupUpdate
from app.modules.children.service import (
    ChildrenError,
    add_group,
    get_groups,
    remove_group,
    update_group_detail,
)
from tests.conftest import make_user


async def _group(db, tenant, name="Yangi guruh", age_range="3-4"):
    return await add_group(
        db, tenant_id=tenant.id, payload=GroupCreate(name=name, age_range=age_range)
    )


# --- Ro'yxat ------------------------------------------------------------------


async def test_group_list_counts_children_and_names_the_teacher(db, tenant, group, child, teacher_user):
    groups = await get_groups(db, tenant_id=tenant.id)

    found = next(g for g in groups if g.id == group.id)
    assert found.children_count == 1
    assert found.teacher_name == f"{teacher_user.first_name} {teacher_user.last_name}"


async def test_deactivated_children_are_not_counted(db, tenant, group, child):
    child.is_active = False
    await db.commit()

    groups = await get_groups(db, tenant_id=tenant.id)

    assert next(g for g in groups if g.id == group.id).children_count == 0


async def test_group_without_a_teacher_has_no_name(db, tenant):
    created = await _group(db, tenant, name="Tarbiyachisiz")

    groups = await get_groups(db, tenant_id=tenant.id)

    found = next(g for g in groups if g.id == created.id)
    assert found.teacher_name is None
    assert found.children_count == 0


# --- Tahrirlash ---------------------------------------------------------------


async def test_name_and_age_range_can_be_changed(db, tenant, group, admin_user):
    updated = await update_group_detail(
        db,
        tenant_id=tenant.id,
        group_id=group.id,
        payload=GroupUpdate(name="Chinnigul", age_range="5-6"),
        actor_user_id=admin_user.id,
    )

    assert updated.name == "Chinnigul"
    assert updated.age_range == "5-6"


async def test_assigning_a_teacher_frees_their_previous_group(db, tenant, group, teacher_user, admin_user):
    """Tarbiyachi bir vaqtda bitta guruhda bo'ladi — ikkinchisiga biriktirilsa,
    eskisidan yechilishi kerak, aks holda qaysi guruh uniki ekani noaniq qoladi."""
    other = await _group(db, tenant, name="Ikkinchi guruh")

    await update_group_detail(
        db,
        tenant_id=tenant.id,
        group_id=other.id,
        payload=GroupUpdate(teacher_id=teacher_user.id),
        actor_user_id=admin_user.id,
    )

    await db.refresh(group)
    assert group.teacher_id is None
    assert other.teacher_id == teacher_user.id

    current = await get_group_for_teacher(db, tenant_id=tenant.id, teacher_id=teacher_user.id)
    assert current.id == other.id


async def test_teacher_can_be_removed_from_a_group(db, tenant, group, teacher_user, admin_user):
    updated = await update_group_detail(
        db,
        tenant_id=tenant.id,
        group_id=group.id,
        payload=GroupUpdate(teacher_id=None),
        actor_user_id=admin_user.id,
    )

    assert updated.teacher_id is None


async def test_a_parent_cannot_be_assigned_as_teacher(db, tenant, group, parent_user, admin_user):
    with pytest.raises(ChildrenError, match="Tarbiyachi topilmadi"):
        await update_group_detail(
            db,
            tenant_id=tenant.id,
            group_id=group.id,
            payload=GroupUpdate(teacher_id=parent_user.id),
            actor_user_id=admin_user.id,
        )


async def test_a_teacher_from_another_kindergarten_is_rejected(db, tenant, group, admin_user):
    from app.modules.tenants.models import Tenant

    other_tenant = Tenant(name="Boshqa bog'cha")
    db.add(other_tenant)
    await db.commit()
    stranger = await make_user(db, tenant_id=other_tenant.id, role="teacher")

    with pytest.raises(ChildrenError, match="Tarbiyachi topilmadi"):
        await update_group_detail(
            db,
            tenant_id=tenant.id,
            group_id=group.id,
            payload=GroupUpdate(teacher_id=stranger.id),
            actor_user_id=admin_user.id,
        )


async def test_another_kindergartens_group_cannot_be_edited(db, tenant, admin_user):
    from app.modules.tenants.models import Tenant
    from app.modules.children.models import Group

    other_tenant = Tenant(name="Boshqa bog'cha")
    db.add(other_tenant)
    await db.commit()
    stranger_group = Group(tenant_id=other_tenant.id, name="Begona guruh")
    db.add(stranger_group)
    await db.commit()

    with pytest.raises(ChildrenError, match="Guruh topilmadi"):
        await update_group_detail(
            db,
            tenant_id=tenant.id,
            group_id=stranger_group.id,
            payload=GroupUpdate(name="Egallab olindi"),
            actor_user_id=admin_user.id,
        )


# --- O'chirish ----------------------------------------------------------------


async def test_empty_group_can_be_deleted(db, tenant, admin_user):
    created = await _group(db, tenant, name="Bo'sh guruh")

    await remove_group(db, tenant_id=tenant.id, group_id=created.id, actor_user_id=admin_user.id)

    assert all(g.id != created.id for g in await get_groups(db, tenant_id=tenant.id))


async def test_group_with_children_cannot_be_deleted(db, tenant, group, child, admin_user):
    with pytest.raises(ChildrenError, match="1 ta bola"):
        await remove_group(db, tenant_id=tenant.id, group_id=group.id, actor_user_id=admin_user.id)


async def test_deactivated_children_still_block_deletion(db, tenant, group, child, admin_user):
    """Nofaol bola ham guruhga bog'langan — guruh o'chsa, uning yozuvi buziladi."""
    child.is_active = False
    await db.commit()

    with pytest.raises(ChildrenError, match="1 ta bola"):
        await remove_group(db, tenant_id=tenant.id, group_id=group.id, actor_user_id=admin_user.id)


async def test_deleting_a_group_is_written_to_the_audit_log(db, tenant, admin_user):
    from app.modules.audit.repository import list_audit_logs

    created = await _group(db, tenant, name="Yozib qo'yiladigan")
    await remove_group(db, tenant_id=tenant.id, group_id=created.id, actor_user_id=admin_user.id)

    logs = await list_audit_logs(db, tenant_id=tenant.id)
    assert any(log.action == "group.delete" and log.entity_id == created.id for log in logs)


async def test_children_moved_out_free_the_group(db, tenant, group, child, admin_user):
    other = await _group(db, tenant, name="Ko'chirilgan guruh")
    child.group_id = other.id
    await db.commit()

    await remove_group(db, tenant_id=tenant.id, group_id=group.id, actor_user_id=admin_user.id)

    remaining = await get_groups(db, tenant_id=tenant.id)
    assert [g.id for g in remaining] == [other.id]
    assert next(g for g in remaining if g.id == other.id).children_count == 1
