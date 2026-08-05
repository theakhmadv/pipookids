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


# --- Ixtiyoriy maydonlar -----------------------------------------------------


async def test_add_child_with_only_a_name(db, tenant, admin_user):
    """Bola bog'chaga hujjatlari to'liq bo'lmagan holda ham keladi.

    Ilgari guvohnoma, PINFL, tug'ilgan sana va guruh ham majburiy edi — admin
    yo kutishga, yo o'ylab topilgan raqam yozishga majbur bo'lardi.
    """
    child = await add_child(
        db,
        tenant_id=tenant.id,
        payload=ChildCreate(first_name="Ismi", last_name="Familyasi"),
        actor_user_id=admin_user.id,
    )

    assert child.first_name == "Ismi"
    assert child.middle_name is None
    assert child.birth_date is None
    assert child.birth_certificate_number is None
    assert child.pinfl is None
    assert child.group_id is None


async def test_two_children_without_a_pinfl_do_not_collide(db, tenant, admin_user):
    """`uq_child_tenant_pinfl` faqat PINFL bor yozuvlarga tegishli.

    Bo'sh PINFL `""` bo'lib ketsa ikkinchi bola indeksga urilardi.
    """
    first = await add_child(
        db, tenant_id=tenant.id, payload=ChildCreate(first_name="Bir", last_name="Bola"), actor_user_id=admin_user.id
    )
    second = await add_child(
        db, tenant_id=tenant.id, payload=ChildCreate(first_name="Ikki", last_name="Bola"), actor_user_id=admin_user.id
    )

    assert first.id != second.id
    assert first.pinfl is None and second.pinfl is None


# --- Guvohnoma raqami formati ------------------------------------------------


class TestBirthCertificatePattern:
    """Guvohnoma raqamida shakl qoidasi YO'Q — faqat uzunlik cheklovi.

    Qoida ikki marta hujjatning o'zidan torroq bo'lib chiqdi: birinchi
    ko'rinishi haqiqiy bog'chaning 113 ta yozuvidan 73 tasini rad etardi,
    kengaytirilgani esa formadagi 7 xonalik cheklov bilan qo'shilib eng ko'p
    uchraydigan `T` seriyasini kiritib bo'lmaydigan qilib qo'ydi. Quyidagilar
    o'sha haqiqiy ro'yxatdan olingan va hech qachon rad etilmasligi kerak.
    """

    @pytest.mark.parametrize(
        "certificate",
        [
            "T45689115",         # hozirgi seriya, raqami 8 xonali — 72 ta
            "III-SR0016862",     # 29 ta
            "I-SR0322247",       # 9 ta
            "V-AK795990",
            "VII-ИК723272",      # eski seriya, kirill harflari
            "II-HK503466",
            "T№45689115",        # `№` bilan yuborilsa ham rad etilmasin
            "T456891159",        # kelajakda raqam yana uzayishi mumkin
            "ab123456",          # kichik harf
        ],
    )
    def test_real_certificate_formats_are_accepted(self, certificate):
        from app.modules.children.schemas import ChildUpdate

        assert ChildUpdate(birth_certificate_number=certificate).birth_certificate_number == certificate

    def test_certificate_longer_than_the_column_is_rejected(self):
        """Yagona qolgan cheklov — ustun eni (`String(50)`).

        Bu tekshiruv bo'lmasa qiymat bazaga borib, u yerda tushunarsiz xato
        bilan qulardi.
        """
        from pydantic import ValidationError

        from app.modules.children.schemas import ChildUpdate

        with pytest.raises(ValidationError):
            ChildUpdate(birth_certificate_number="T" * 51)


# --- Tahrirlab bo'lmaydigan maydonlar --------------------------------------


class TestEditableFields:
    """Ilova ko'rsatadigan va saqlaydigan har bir maydon tahrirlanishi kerak.

    `middle_name` yaratishda majburiy, kartochkada ko'rsatilardi, lekin
    tahrirlash sxemasida yo'q edi — ya'ni xato kiritilgan otasining ismi
    abadiy qolib ketardi.
    """

    async def test_child_middle_name_can_be_changed(self, db, tenant, group, admin_user):
        child = await add_child(
            db, tenant_id=tenant.id, payload=_child_payload(group_id=group.id, suffix="8"),
            actor_user_id=admin_user.id,
        )
        assert child.middle_name == "Sharif"

        updated = await update_child_detail(
            db, tenant_id=tenant.id, child_id=child.id,
            payload=ChildUpdate(middle_name="ABDUFATTOX O`G`LI"),
            actor_user_id=admin_user.id,
        )

        assert updated.middle_name == "ABDUFATTOX O`G`LI"

    async def test_parent_middle_name_can_be_changed(self, db, tenant, parent_user):
        from app.modules.users.schemas import UserUpdate
        from app.modules.users.service import update_user_detail

        updated = await update_user_detail(
            db, tenant_id=tenant.id, user_id=parent_user.id,
            payload=UserUpdate(middle_name="TO`LQIN QIZI"),
            actor_user_id=parent_user.id,
        )

        assert updated.middle_name == "TO`LQIN QIZI"


class TestParentRelation:
    """Otasi/onasi ekani bog'langandan keyin ham tuzatilishi kerak.

    bbit importida munosabat PINFL yoki ismning qo'shimchasidan avtomatik
    aniqlangan — xato bo'lsa uni ilovadan tuzatib bo'lmasdi.

    `parent_user` fikstura ota-onani bolaga "mother" sifatida bog'lab beradi.
    """

    async def test_relation_can_be_corrected(self, db, tenant, child, parent_user):
        from app.modules.children.repository import get_parent_link
        from app.modules.children.service import update_parent_relation

        await update_parent_relation(
            db, tenant_id=tenant.id, child_id=child.id,
            parent_id=parent_user.id, relation="father",
        )

        link = await get_parent_link(db, parent_id=parent_user.id, child_id=child.id)
        assert link.relation == "father"

    async def test_relation_can_be_cleared(self, db, tenant, child, parent_user):
        from app.modules.children.repository import get_parent_link
        from app.modules.children.service import update_parent_relation

        await update_parent_relation(
            db, tenant_id=tenant.id, child_id=child.id,
            parent_id=parent_user.id, relation=None,
        )

        link = await get_parent_link(db, parent_id=parent_user.id, child_id=child.id)
        assert link.relation is None

    async def test_second_father_is_rejected(self, db, tenant, child, parent_user):
        from app.modules.children.repository import link_parent
        from app.modules.children.service import update_parent_relation

        ota = await make_user(
            db, tenant_id=tenant.id, role="parent", phone="998901000555", pinfl="7" * 14
        )
        await link_parent(db, parent_id=ota.id, child_id=child.id, relation="father")
        await db.commit()

        with pytest.raises(ChildrenError, match="allaqachon otasi"):
            await update_parent_relation(
                db, tenant_id=tenant.id, child_id=child.id,
                parent_id=parent_user.id, relation="father",
            )

    async def test_keeping_the_same_father_is_allowed(self, db, tenant, child, parent_user):
        """Otani yana ota deb belgilash "ikkinchi ota" cheklovi ostiga tushmasin."""
        from app.modules.children.repository import get_parent_link
        from app.modules.children.service import update_parent_relation

        for _ in range(2):
            await update_parent_relation(
                db, tenant_id=tenant.id, child_id=child.id,
                parent_id=parent_user.id, relation="father",
            )

        link = await get_parent_link(db, parent_id=parent_user.id, child_id=child.id)
        assert link.relation == "father"

    async def test_unlinked_parent_is_rejected(self, db, tenant, child):
        from app.modules.children.service import update_parent_relation

        begona = await make_user(
            db, tenant_id=tenant.id, role="parent", phone="998901000666", pinfl="3" * 14
        )

        with pytest.raises(ChildrenError, match="bog'lanmagan"):
            await update_parent_relation(
                db, tenant_id=tenant.id, child_id=child.id,
                parent_id=begona.id, relation="father",
            )
