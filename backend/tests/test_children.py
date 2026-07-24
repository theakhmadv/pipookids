import uuid

import pytest

from app.modules.children.schemas import ChildCreate, ChildUpdate
from app.modules.children.service import (
    ChildrenError,
    add_child,
    get_children_for_claims,
    remove_child,
    update_child_detail,
)
from tests.conftest import make_user


def _child_payload(*, group_id, suffix="1") -> ChildCreate:
    return ChildCreate(
        first_name="Bola",
        last_name=f"Familya{suffix}",
        middle_name="Sharif",
        birth_date="2020-01-01",
        birth_certificate_number=f"AB12345{suffix}",
        pinfl="1" * 14,
        group_id=group_id,
    )


async def test_add_child_creates_audit_log(db, tenant, group, admin_user):
    from app.modules.audit.repository import list_audit_logs

    child = await add_child(
        db, tenant_id=tenant.id, payload=_child_payload(group_id=group.id), actor_user_id=admin_user.id
    )
    assert child.first_name == "Bola"

    logs = await list_audit_logs(db, tenant_id=tenant.id)
    assert any(log.action == "child.create" and log.entity_id == child.id for log in logs)


async def test_admin_sees_all_children_in_tenant(db, tenant, group, admin_user):
    await add_child(db, tenant_id=tenant.id, payload=_child_payload(group_id=group.id, suffix="1"), actor_user_id=admin_user.id)
    await add_child(db, tenant_id=tenant.id, payload=_child_payload(group_id=group.id, suffix="2"), actor_user_id=admin_user.id)

    children = await get_children_for_claims(
        db, tenant_id=tenant.id, role="tenant_admin", user_id=admin_user.id, group_id=None
    )
    assert len(children) == 2


async def test_children_list_respects_limit_and_offset(db, tenant, group, admin_user):
    for i in range(3):
        await add_child(
            db, tenant_id=tenant.id, payload=_child_payload(group_id=group.id, suffix=str(i)), actor_user_id=admin_user.id
        )

    page = await get_children_for_claims(
        db, tenant_id=tenant.id, role="tenant_admin", user_id=admin_user.id, group_id=None, limit=1, offset=0
    )
    assert len(page) == 1

    all_children = await get_children_for_claims(
        db, tenant_id=tenant.id, role="tenant_admin", user_id=admin_user.id, group_id=None
    )
    assert len(all_children) == 3


async def test_parent_only_sees_own_children(db, tenant, group, admin_user, parent_user, child):
    other_child = await add_child(
        db, tenant_id=tenant.id, payload=_child_payload(group_id=group.id, suffix="9"), actor_user_id=admin_user.id
    )

    children = await get_children_for_claims(
        db, tenant_id=tenant.id, role="parent", user_id=parent_user.id, group_id=None
    )
    child_ids = {c.id for c in children}
    assert child.id in child_ids
    assert other_child.id not in child_ids


async def test_update_child_detail_creates_audit_log(db, tenant, group, admin_user, child):
    from app.modules.audit.repository import list_audit_logs

    await update_child_detail(
        db,
        tenant_id=tenant.id,
        child_id=child.id,
        payload=ChildUpdate(first_name="Yangilangan"),
        actor_user_id=admin_user.id,
    )

    logs = await list_audit_logs(db, tenant_id=tenant.id)
    assert any(log.action == "child.update" and log.entity_id == child.id for log in logs)


async def test_remove_child_creates_audit_log_and_deletes(db, tenant, admin_user, child):
    from app.modules.audit.repository import list_audit_logs
    from app.modules.children.repository import get_child

    await remove_child(db, tenant_id=tenant.id, child_id=child.id, actor_user_id=admin_user.id)

    assert await get_child(db, tenant_id=tenant.id, child_id=child.id) is None

    logs = await list_audit_logs(db, tenant_id=tenant.id)
    assert any(log.action == "child.delete" and log.entity_id == child.id for log in logs)


async def test_remove_child_fails_when_invoice_exists(db, tenant, child, admin_user):
    from app.modules.invoices.schemas import InvoiceCreate
    from app.modules.invoices.service import add_invoice
    from fastapi import BackgroundTasks

    await add_invoice(
        db,
        tenant_id=tenant.id,
        payload=InvoiceCreate(child_id=child.id, period="2026-01", amount="10000"),
        actor_user_id=admin_user.id,
        background_tasks=BackgroundTasks(),
    )

    with pytest.raises(ChildrenError):
        await remove_child(db, tenant_id=tenant.id, child_id=child.id, actor_user_id=admin_user.id)
