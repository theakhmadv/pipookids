import pytest

from app.modules.audit.repository import list_audit_logs
from app.modules.users.repository import get_by_email, get_by_id, list_by_tenant
from app.modules.users.schemas import ParentCreateRequest, TeacherCreateRequest, UserUpdate
from app.modules.users.service import (
    UserCreateError,
    UserDetailError,
    create_parent,
    create_teacher,
    remove_user,
    update_user_detail,
)


async def test_create_teacher_creates_audit_log(db, tenant, admin_user):
    teacher = await create_teacher(
        db,
        tenant_id=tenant.id,
        payload=TeacherCreateRequest(first_name="Ism", last_name="Familya", phone="+998901112233"),
        actor_user_id=admin_user.id,
    )
    assert teacher.role == "teacher"

    logs = await list_audit_logs(db, tenant_id=tenant.id)
    assert any(log.action == "user.create_teacher" and log.entity_id == teacher.id for log in logs)


async def test_create_teacher_duplicate_phone_fails(db, tenant, admin_user):
    payload = TeacherCreateRequest(first_name="Ism", last_name="Familya", phone="+998901112244")
    await create_teacher(db, tenant_id=tenant.id, payload=payload, actor_user_id=admin_user.id)

    with pytest.raises(UserCreateError):
        await create_teacher(db, tenant_id=tenant.id, payload=payload, actor_user_id=admin_user.id)


async def test_create_parent_links_to_child_and_logs(db, tenant, child, admin_user):
    parent = await create_parent(
        db,
        tenant_id=tenant.id,
        payload=ParentCreateRequest(
            first_name="Ota",
            last_name="Ismi",
            middle_name="Sharif",
            birth_date="1990-01-01",
            phone="+998901112255",
            passport_series="AB1234567",
            pinfl="2" * 14,
            child_id=child.id,
            relation="father",
        ),
        actor_user_id=admin_user.id,
    )
    assert parent.role == "parent"

    logs = await list_audit_logs(db, tenant_id=tenant.id)
    assert any(log.action == "user.create_parent" and log.entity_id == parent.id for log in logs)


async def test_create_second_father_fails(db, tenant, child, admin_user):
    payload_kwargs = dict(
        first_name="Ota",
        last_name="Ismi",
        middle_name="Sharif",
        birth_date="1990-01-01",
        passport_series="AB1234567",
        child_id=child.id,
        relation="father",
    )
    await create_parent(
        db,
        tenant_id=tenant.id,
        payload=ParentCreateRequest(phone="+998901112266", pinfl="3" * 14, **payload_kwargs),
        actor_user_id=admin_user.id,
    )

    with pytest.raises(UserCreateError):
        await create_parent(
            db,
            tenant_id=tenant.id,
            payload=ParentCreateRequest(phone="+998901112277", pinfl="4" * 14, **payload_kwargs),
            actor_user_id=admin_user.id,
        )


# --- Ixtiyoriy maydonlar -----------------------------------------------------


async def test_create_parent_with_nothing_filled_in(db, tenant, admin_user):
    """Ota-ona ma'lumotlari bo'lak-bo'lak keladi — bittasi ham majburiy emas.

    Ilgari hammasi majburiy edi va admin qo'shishni keyinga qoldirar yoki
    maydonlarni o'ylab topilgan qiymat bilan to'ldirardi.
    """
    parent = await create_parent(
        db,
        tenant_id=tenant.id,
        payload=ParentCreateRequest(),
        actor_user_id=admin_user.id,
    )

    assert parent.role == "parent"
    assert parent.phone is None
    assert parent.first_name is None
    assert parent.pinfl is None


async def test_two_parents_without_a_phone_do_not_collide(db, tenant, admin_user):
    """`phone` ustuni `UNIQUE`, lekin Postgres'da NULL'lar to'qnashmaydi.

    Bo'sh telefon `""` bo'lib ketsa ikkinchi ota-ona indeksga urilardi —
    shuning uchun bu yerda aynan `None` saqlanayotgani tekshiriladi.
    """
    first = await create_parent(
        db, tenant_id=tenant.id, payload=ParentCreateRequest(first_name="Birinchi"), actor_user_id=admin_user.id
    )
    second = await create_parent(
        db, tenant_id=tenant.id, payload=ParentCreateRequest(first_name="Ikkinchi"), actor_user_id=admin_user.id
    )

    assert first.id != second.id
    assert first.phone is None and second.phone is None


async def test_create_parent_without_a_child_leaves_it_unlinked(db, tenant, child, admin_user):
    """Farzand tanlanmasa ota-ona bog'lanmagan holda yaratiladi.

    Bolaning ota-onalar ro'yxati bo'sh qolishi kerak — aks holda tanlanmagan
    farzandga jimgina bog'lanib ketgan bo'lardi.
    """
    from app.modules.children.repository import list_parents_for_child

    await create_parent(
        db,
        tenant_id=tenant.id,
        payload=ParentCreateRequest(first_name="Bog'lanmagan", phone="+998901112288"),
        actor_user_id=admin_user.id,
    )

    assert await list_parents_for_child(db, child_id=child.id) == []


async def test_list_by_tenant_respects_limit(db, tenant, admin_user, teacher_user, parent_user):
    users = await list_by_tenant(db, tenant_id=tenant.id, limit=1)
    assert len(users) == 1

    all_users = await list_by_tenant(db, tenant_id=tenant.id)
    assert len(all_users) >= 3


async def test_update_user_detail_creates_audit_log(db, tenant, admin_user, teacher_user):
    await update_user_detail(
        db,
        tenant_id=tenant.id,
        user_id=teacher_user.id,
        payload=UserUpdate(first_name="Yangilangan"),
        actor_user_id=admin_user.id,
    )

    updated = await get_by_id(db, teacher_user.id)
    assert updated.first_name == "Yangilangan"

    logs = await list_audit_logs(db, tenant_id=tenant.id)
    assert any(log.action == "user.update" and log.entity_id == teacher_user.id for log in logs)


async def test_remove_user_creates_audit_log_and_deletes(db, tenant, admin_user, teacher_user):
    await remove_user(db, tenant_id=tenant.id, user_id=teacher_user.id, actor_user_id=admin_user.id)

    assert await get_by_id(db, teacher_user.id) is None

    logs = await list_audit_logs(db, tenant_id=tenant.id)
    assert any(log.action == "user.delete" and log.entity_id == teacher_user.id for log in logs)


async def test_remove_user_not_found_raises(db, tenant, admin_user):
    import uuid

    with pytest.raises(UserDetailError):
        await remove_user(db, tenant_id=tenant.id, user_id=uuid.uuid4(), actor_user_id=admin_user.id)


# --- Telefon formati ---------------------------------------------------------


class TestPhoneRoundTrip:
    """API o'zi bergan telefon ko'rinishini qaytarib ola bilishi kerak.

    `normalize_phone` saqlashdan oldin `+` ni olib tashlaydi, ya'ni ustunda
    `998901234567` yotadi va `UserOut` da ham shu qaytadi. Qoida esa faqat
    `+998901234567` ni qabul qilardi: ota-onani tahrirlashda faqat ismi
    o'zgartirilsa, tegilmagan telefon bazadan kelgan ko'rinishda qaytib ketardi
    va saqlash "formati noto'g'ri" bilan qulardi.
    """

    @pytest.mark.parametrize("phone", ["+998901234567", "998901234567"])
    def test_both_shapes_are_accepted(self, phone):
        assert UserUpdate(phone=phone).phone == phone

    @pytest.mark.parametrize(
        "phone",
        [
            "901234567",       # kod yo'q
            "+99890123456",    # raqam kam
            "+9989012345678",  # raqam ko'p
            "+998abcdefghi",
            "",
        ],
    )
    def test_broken_numbers_are_still_rejected(self, phone):
        from pydantic import ValidationError

        with pytest.raises(ValidationError):
            UserUpdate(phone=phone)

    def test_a_name_only_edit_survives_a_stored_number(self):
        """Aynan xabar qilingan holat: bazadan kelgan raqam bilan ismni saqlash."""
        payload = UserUpdate(first_name="Yangi", last_name="Ism", phone="998901234567")
        assert payload.first_name == "Yangi"
        assert payload.phone == "998901234567"
