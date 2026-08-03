import uuid

import pytest

from app.modules.children.schemas import ChildCreate, ChildUpdate
from app.modules.children.service import (
    ChildrenError,
    add_child,
    add_parent_link,
    get_children_for_claims,
    remove_child,
    update_child_detail,
)
from app.modules.children.repository import is_parent_of_child, list_parents_for_child
from app.modules.tenants.schemas import TenantCreateRequest
from app.modules.tenants.service import create_tenant_org
from tests.conftest import make_user


def _child_payload(*, group_id, suffix="1") -> ChildCreate:
    # PINFIL har bir bola uchun noyob bo'lishi shart (uq_child_tenant_pinfl indeksi),
    # shuning uchun suffiks PINFIL ichiga ham qo'shiladi.
    return ChildCreate(
        first_name="Bola",
        last_name=f"Familya{suffix}",
        middle_name="Sharif",
        birth_date="2020-01-01",
        birth_certificate_number=f"AB12345{suffix}",
        pinfl=f"{suffix:0>14}"[-14:],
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


async def test_link_parent_by_pinfl_shared_across_tenants_does_not_crash(db, tenant, child):
    shared_pinfl = "9" * 14

    other_tenant = await create_tenant_org(
        db,
        TenantCreateRequest(name="Boshqa bog'cha", inn="999888777", license_number="LIC-X", address="Manzil"),
    )
    # Boshqa tenantda xuddi shu PINFIL bilan ota-ona bor — PINFIL DBda noyob emas
    await make_user(
        db, tenant_id=other_tenant.id, role="parent", pinfl=shared_pinfl, phone="998901000111"
    )
    correct_parent = await make_user(
        db, tenant_id=tenant.id, role="parent", pinfl=shared_pinfl, phone="998901000112"
    )

    await add_parent_link(db, tenant_id=tenant.id, child_id=child.id, parent_pinfl=shared_pinfl)

    assert await is_parent_of_child(db, parent_id=correct_parent.id, child_id=child.id)


async def test_link_parent_fails_for_unknown_pinfl(db, tenant, child):
    with pytest.raises(ChildrenError):
        await add_parent_link(db, tenant_id=tenant.id, child_id=child.id, parent_pinfl="0" * 14)


async def test_linking_same_parent_twice_gives_clear_error(db, tenant, child):
    """Ilgari takroriy bog'lash ushlanmagan IntegrityError bilan 500 qaytarardi."""
    pinfl = "7" * 14
    await make_user(db, tenant_id=tenant.id, role="parent", pinfl=pinfl, phone="998901000221")

    await add_parent_link(db, tenant_id=tenant.id, child_id=child.id, parent_pinfl=pinfl)

    with pytest.raises(ChildrenError, match="allaqachon"):
        await add_parent_link(db, tenant_id=tenant.id, child_id=child.id, parent_pinfl=pinfl)


async def test_link_parent_stores_relation(db, tenant, child):
    pinfl = "6" * 14
    parent = await make_user(db, tenant_id=tenant.id, role="parent", pinfl=pinfl, phone="998901000222")

    await add_parent_link(
        db, tenant_id=tenant.id, child_id=child.id, parent_pinfl=pinfl, relation="father"
    )

    parents = await list_parents_for_child(db, child_id=child.id)
    stored = {p.id: relation for p, relation in parents}
    assert stored[parent.id] == "father"


async def test_second_father_link_is_rejected(db, tenant, child):
    first_pinfl, second_pinfl = "5" * 14, "4" * 14
    await make_user(db, tenant_id=tenant.id, role="parent", pinfl=first_pinfl, phone="998901000223")
    await make_user(db, tenant_id=tenant.id, role="parent", pinfl=second_pinfl, phone="998901000224")

    await add_parent_link(
        db, tenant_id=tenant.id, child_id=child.id, parent_pinfl=first_pinfl, relation="father"
    )

    with pytest.raises(ChildrenError, match="otasi"):
        await add_parent_link(
            db, tenant_id=tenant.id, child_id=child.id, parent_pinfl=second_pinfl, relation="father"
        )


# --- Guvohnoma raqami formati ------------------------------------------------


class TestBirthCertificatePattern:
    """Qoida haqiqiy hujjatlarni qabul qilishi kerak.

    Ilgari u `^[A-Z]{1,3}(-[A-Z]{1,3})?\\d{6,7}$` edi va haqiqiy bog'chaning
    113 ta yozuvidan 73 tasini rad etardi — ya'ni admin ularni ilova orqali
    na qo'sha olardi, na tahrirlay olardi. Quyidagilar o'sha ro'yxatdan
    olingan, har bir uchraydigan ko'rinishdan bittadan.
    """

    @pytest.mark.parametrize(
        "certificate",
        [
            "TN45689115",        # yangi seriya, 8 raqam — eng ko'p uchraydi (72 ta)
            "III-SRN0016862",    # 29 ta
            "I-SRN0322247",      # 9 ta
            "V-AK795990",
            "VII-ИК723272",      # eski seriya, kirill harflari
            "II-HK503466",
            "TN№45689115",       # `№` bilan yuborilsa ham rad etilmasin
        ],
    )
    def test_real_certificate_formats_are_accepted(self, certificate):
        from app.modules.children.schemas import ChildUpdate

        assert ChildUpdate(birth_certificate_number=certificate).birth_certificate_number == certificate

    @pytest.mark.parametrize(
        "certificate",
        [
            "12345678",       # seriyasiz
            "AB12345",        # raqam kam
            "AB123456789",    # raqam ko'p
            "ab123456",       # kichik harf
            "ABCDE123456",    # seriya uzun
            "",
        ],
    )
    def test_invalid_certificates_are_still_rejected(self, certificate):
        from pydantic import ValidationError

        from app.modules.children.schemas import ChildUpdate

        with pytest.raises(ValidationError):
            ChildUpdate(birth_certificate_number=certificate)
