import uuid

from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.roles import Role
from app.modules.attendance.repository import delete_attendance_for_child
from app.modules.audit.repository import create_audit_log
from app.modules.children.models import Child, Group
from app.modules.children.repository import (
    clear_group_teachers,
    count_children_by_group,
    count_children_in_group,
    create_child,
    create_group,
    delete_child,
    delete_group,
    delete_parent_links_for_child,
    get_child,
    get_child_by_pinfl,
    get_group,
    get_group_for_teacher,
    get_parent_link,
    has_father_link,
    is_parent_of_child,
    link_parent,
    list_children,
    list_children_for_parent,
    list_groups,
    list_parents_for_child,
    list_teachers_by_group,
    set_group_teachers,
    set_parent_relation,
    update_child,
    update_group,
)
from app.modules.children.schemas import (
    ChildCreate,
    ChildDetailOut,
    ChildParentOut,
    ChildUpdate,
    GroupCreate,
    GroupOut,
    GroupUpdate,
)
from app.modules.health.repository import delete_health_checks_for_child
from app.modules.users.models import User
from app.modules.users.repository import get_by_id, get_parent_by_pinfl_in_tenant


class ChildrenError(Exception):
    pass


def _full_name(user: User) -> str | None:
    return f"{user.first_name or ''} {user.last_name or ''}".strip() or None


def _group_out(group: Group, *, teachers: list[User], children_count: int) -> GroupOut:
    named = [(t.id, _full_name(t)) for t in teachers]
    return GroupOut(
        id=group.id,
        name=group.name,
        age_range=group.age_range,
        teacher_ids=[teacher_id for teacher_id, _ in named],
        teacher_names=[name for _, name in named if name],
        children_count=children_count,
    )


async def add_group(db: AsyncSession, *, tenant_id: uuid.UUID, payload: GroupCreate) -> GroupOut:
    group = await create_group(db, tenant_id=tenant_id, name=payload.name, age_range=payload.age_range)
    await db.commit()
    return _group_out(group, teachers=[], children_count=0)


async def get_groups(db: AsyncSession, *, tenant_id: uuid.UUID) -> list[GroupOut]:
    """Guruhlar ro'yxati — har biriga bolalar soni va tarbiyachilar biriktirilgan.

    Sonlar va ismlar ikkita qo'shimcha so'rovda olinadi: har bir guruh uchun
    alohida so'rov yuborilsa, guruhlar ko'paygan sari so'rovlar ham ko'payaverardi.
    """
    groups = await list_groups(db, tenant_id=tenant_id)
    if not groups:
        return []

    counts = await count_children_by_group(db, tenant_id=tenant_id)
    teachers = await list_teachers_by_group(db, tenant_id=tenant_id)

    return [
        _group_out(g, teachers=teachers.get(g.id, []), children_count=counts.get(g.id, 0))
        for g in groups
    ]


async def update_group_detail(
    db: AsyncSession, *, tenant_id: uuid.UUID, group_id: uuid.UUID, payload: GroupUpdate, actor_user_id: uuid.UUID
) -> GroupOut:
    group = await get_group(db, tenant_id=tenant_id, group_id=group_id)
    if group is None:
        raise ChildrenError("Guruh topilmadi")

    updates = payload.model_dump(exclude_unset=True)
    teachers: list[User] = []

    if "teacher_ids" in updates:
        teacher_ids = list(dict.fromkeys(updates.pop("teacher_ids") or []))
        for teacher_id in teacher_ids:
            teacher = await get_by_id(db, teacher_id)
            if teacher is None or teacher.tenant_id != tenant_id or teacher.role != Role.TEACHER.value:
                raise ChildrenError("Tarbiyachi topilmadi")
            teachers.append(teacher)
        # Boshqa guruhda turgani shu yerga ko'chadi: tarbiyachida bitta guruh
        # bo'ladi va "mening guruhim" tekshiruvlari shunga tayanadi.
        await set_group_teachers(db, tenant_id=tenant_id, group_id=group.id, teacher_ids=teacher_ids)
    else:
        teachers = (await list_teachers_by_group(db, tenant_id=tenant_id)).get(group.id, [])

    if updates:
        await update_group(db, group=group, **updates)

    await create_audit_log(
        db,
        tenant_id=tenant_id,
        actor_user_id=actor_user_id,
        action="group.update",
        entity_type="group",
        entity_id=group.id,
        details={k: str(v) for k, v in payload.model_dump(exclude_unset=True).items()},
    )
    await db.commit()
    return _group_out(
        group,
        teachers=teachers,
        children_count=(await count_children_by_group(db, tenant_id=tenant_id)).get(group.id, 0),
    )


async def remove_group(
    db: AsyncSession, *, tenant_id: uuid.UUID, group_id: uuid.UUID, actor_user_id: uuid.UUID
) -> None:
    group = await get_group(db, tenant_id=tenant_id, group_id=group_id)
    if group is None:
        raise ChildrenError("Guruh topilmadi")

    # Bolasi bor guruhni o'chirish — bolalarni guruhsiz qoldirish degani, bu esa
    # davomat va tarbiyachi ko'rinishini jimgina buzadi. Avval bolalarni ko'chirish
    # kerakligini aytamiz.
    children_count = await count_children_in_group(db, group_id=group.id)
    if children_count > 0:
        raise ChildrenError(
            f"Bu guruhda {children_count} ta bola bor. Avval ularni boshqa guruhga o'tkazing."
        )

    group_name = group.name
    # Tarbiyachilar guruhga ishora qilib turadi — avval bo'shatiladi, aks holda
    # tashqi kalit o'chirishni to'sardi va admin sababini bilmasdi.
    await clear_group_teachers(db, group_id=group.id)
    await delete_group(db, group=group)
    await create_audit_log(
        db,
        tenant_id=tenant_id,
        actor_user_id=actor_user_id,
        action="group.delete",
        entity_type="group",
        entity_id=group_id,
        details={"name": group_name},
    )
    await db.commit()


async def add_child(
    db: AsyncSession, *, tenant_id: uuid.UUID, payload: ChildCreate, actor_user_id: uuid.UUID
) -> Child:
    if payload.group_id is not None:
        group = await get_group(db, tenant_id=tenant_id, group_id=payload.group_id)
        if group is None:
            raise ChildrenError("Guruh topilmadi")

    # 150 bolani qo'lda kiritishda bir bolani ikki marta qo'shib yuborish oson.
    # Bazadagi unique indeks buni to'sadi, lekin oldindan tekshirsak admin
    # tushunarli xabar oladi va kimni allaqachon kiritganini biladi.
    if payload.pinfl:
        existing = await get_child_by_pinfl(db, tenant_id=tenant_id, pinfl=payload.pinfl)
        if existing is not None:
            raise ChildrenError(
                f"Bu PINFIL bilan bola allaqachon kiritilgan: "
                f"{existing.first_name} {existing.last_name}"
            )

    child = await create_child(
        db,
        tenant_id=tenant_id,
        first_name=payload.first_name,
        last_name=payload.last_name,
        middle_name=payload.middle_name,
        birth_date=payload.birth_date,
        birth_certificate_number=payload.birth_certificate_number,
        pinfl=payload.pinfl,
        group_id=payload.group_id,
    )
    await create_audit_log(
        db,
        tenant_id=tenant_id,
        actor_user_id=actor_user_id,
        action="child.create",
        entity_type="child",
        entity_id=child.id,
        details={"first_name": child.first_name, "last_name": child.last_name},
    )
    try:
        await db.commit()
    except IntegrityError as exc:
        # Ikki admin bir vaqtda kiritsa — indeks oxirgi himoya sifatida ishlaydi.
        await db.rollback()
        raise ChildrenError("Bu PINFIL bilan bola allaqachon kiritilgan") from exc

    return child


async def get_children_for_claims(
    db: AsyncSession,
    *,
    tenant_id: uuid.UUID,
    role: str,
    user_id: uuid.UUID,
    group_id: uuid.UUID | None,
    is_active: bool | None = None,
    limit: int | None = None,
    offset: int = 0,
) -> list[Child]:
    if role == Role.PARENT.value:
        return await list_children_for_parent(db, tenant_id=tenant_id, parent_id=user_id, limit=limit, offset=offset)
    if role == Role.TEACHER.value:
        group = await get_group_for_teacher(db, tenant_id=tenant_id, teacher_id=user_id)
        if group is None:
            return []
        return await list_children(
            db, tenant_id=tenant_id, group_id=group.id, is_active=is_active, limit=limit, offset=offset
        )
    return await list_children(
        db, tenant_id=tenant_id, group_id=group_id, is_active=is_active, limit=limit, offset=offset
    )


async def get_child_detail(
    db: AsyncSession, *, tenant_id: uuid.UUID, child_id: uuid.UUID, role: str, user_id: uuid.UUID
) -> ChildDetailOut:
    child = await get_child(db, tenant_id=tenant_id, child_id=child_id)
    if child is None:
        raise ChildrenError("Bola topilmadi")

    if role == Role.PARENT.value and not await is_parent_of_child(db, parent_id=user_id, child_id=child_id):
        raise ChildrenError("Bu bola sizga tegishli emas")

    if role == Role.TEACHER.value:
        teacher_group = await get_group_for_teacher(db, tenant_id=tenant_id, teacher_id=user_id)
        if teacher_group is None or child.group_id != teacher_group.id:
            raise ChildrenError("Bu bola sizga tegishli emas")

    group_name = None
    if child.group_id is not None:
        group = await get_group(db, tenant_id=tenant_id, group_id=child.group_id)
        group_name = group.name if group is not None else None

    parents = await list_parents_for_child(db, child_id=child_id)

    return ChildDetailOut(
        id=child.id,
        group_id=child.group_id,
        group_name=group_name,
        first_name=child.first_name,
        last_name=child.last_name,
        middle_name=child.middle_name,
        birth_date=child.birth_date,
        birth_certificate_number=child.birth_certificate_number,
        pinfl=child.pinfl,
        is_active=child.is_active,
        parents=[
            ChildParentOut(id=p.id, first_name=p.first_name, last_name=p.last_name, phone=p.phone, relation=relation)
            for p, relation in parents
        ],
    )


async def update_child_detail(
    db: AsyncSession, *, tenant_id: uuid.UUID, child_id: uuid.UUID, payload: ChildUpdate, actor_user_id: uuid.UUID
) -> ChildDetailOut:
    child = await get_child(db, tenant_id=tenant_id, child_id=child_id)
    if child is None:
        raise ChildrenError("Bola topilmadi")

    updates = payload.model_dump(exclude_unset=True)
    if updates.get("group_id") is not None:
        group = await get_group(db, tenant_id=tenant_id, group_id=updates["group_id"])
        if group is None:
            raise ChildrenError("Guruh topilmadi")

    if updates.get("pinfl") and updates["pinfl"] != child.pinfl:
        existing = await get_child_by_pinfl(db, tenant_id=tenant_id, pinfl=updates["pinfl"])
        if existing is not None:
            raise ChildrenError(
                f"Bu PINFIL bilan bola allaqachon kiritilgan: "
                f"{existing.first_name} {existing.last_name}"
            )

    await update_child(db, child=child, **updates)
    await create_audit_log(
        db,
        tenant_id=tenant_id,
        actor_user_id=actor_user_id,
        action="child.update",
        entity_type="child",
        entity_id=child.id,
        details={k: str(v) for k, v in updates.items()},
    )
    await db.commit()
    return await get_child_detail(
        db, tenant_id=tenant_id, child_id=child_id, role=Role.TENANT_ADMIN.value, user_id=child_id
    )


async def remove_child(
    db: AsyncSession, *, tenant_id: uuid.UUID, child_id: uuid.UUID, actor_user_id: uuid.UUID
) -> None:
    child = await get_child(db, tenant_id=tenant_id, child_id=child_id)
    if child is None:
        raise ChildrenError("Bola topilmadi")

    child_name = {"first_name": child.first_name, "last_name": child.last_name}

    await delete_parent_links_for_child(db, child_id=child_id)
    await delete_attendance_for_child(db, child_id=child_id)
    await delete_health_checks_for_child(db, child_id=child_id)

    try:
        await delete_child(db, child=child)
        await create_audit_log(
            db,
            tenant_id=tenant_id,
            actor_user_id=actor_user_id,
            action="child.delete",
            entity_type="child",
            entity_id=child_id,
            details=child_name,
        )
        await db.commit()
    except IntegrityError as exc:
        await db.rollback()
        raise ChildrenError(
            "Bu bolani o'chirib bo'lmaydi, chunki unga tegishli invoyslar mavjud"
        ) from exc


async def add_parent_link(
    db: AsyncSession,
    *,
    tenant_id: uuid.UUID,
    child_id: uuid.UUID,
    parent_pinfl: str,
    relation: str | None = None,
) -> None:
    child = await get_child(db, tenant_id=tenant_id, child_id=child_id)
    if child is None:
        raise ChildrenError("Bola topilmadi")

    parent = await get_parent_by_pinfl_in_tenant(db, tenant_id=tenant_id, pinfl=parent_pinfl)
    if parent is None:
        raise ChildrenError("Ushbu tenant ichida bunday ota-ona foydalanuvchisi topilmadi")

    # Takroriy bog'lash oldin ushlanmagan xato bilan 500 qaytarardi (parent_child
    # jadvalining birlamchi kaliti (parent_id, child_id)) — endi tushunarli xabar.
    if await is_parent_of_child(db, parent_id=parent.id, child_id=child.id):
        raise ChildrenError("Bu ota-ona allaqachon shu bolaga bog'langan")

    if relation == "father" and await has_father_link(db, child_id=child.id):
        raise ChildrenError("Bu farzandga allaqachon otasi biriktirilgan")

    try:
        await link_parent(db, parent_id=parent.id, child_id=child.id, relation=relation)
        await db.commit()
    except IntegrityError as exc:
        # Ikkita so'rov bir vaqtda kelgan holat.
        await db.rollback()
        raise ChildrenError("Bu ota-ona allaqachon shu bolaga bog'langan") from exc


async def update_parent_relation(
    db: AsyncSession,
    *,
    tenant_id: uuid.UUID,
    child_id: uuid.UUID,
    parent_id: uuid.UUID,
    relation: str | None,
) -> None:
    """Mavjud bog'lanishda otasi/onasi ekanini o'zgartiradi.

    Ilgari munosabat faqat bog'lash paytida o'rnatilardi va keyin uni tuzatib
    bo'lmasdi. Bu ayniqsa bbit'dan import qilingan ota-onalarda bilinadi:
    ularning ko'pchiligida munosabat PINFL yoki ismning qo'shimchasidan
    avtomatik aniqlangan, ya'ni xato bo'lishi mumkin.
    """
    child = await get_child(db, tenant_id=tenant_id, child_id=child_id)
    if child is None:
        raise ChildrenError("Bola topilmadi")

    link = await get_parent_link(db, parent_id=parent_id, child_id=child_id)
    if link is None:
        raise ChildrenError("Bu ota-ona shu bolaga bog'lanmagan")

    # Bir bolada ikkita ota bo'lmasligi kerak. O'zini otadan otaga o'zgartirish
    # (ya'ni hech narsa o'zgarmasa) bu tekshiruvga tushmasligi kerak.
    if relation == "father" and link.relation != "father" and await has_father_link(db, child_id=child_id):
        raise ChildrenError("Bu farzandga allaqachon otasi biriktirilgan")

    await set_parent_relation(db, link=link, relation=relation)
    await db.commit()
