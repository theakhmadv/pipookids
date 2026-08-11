import uuid
from datetime import date

from sqlalchemy import delete as sa_delete
from sqlalchemy import func, select
from sqlalchemy import update as sa_update
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.roles import Role
from app.modules.children.models import Child, Group, ParentChild
from app.modules.users.models import User


async def create_group(db: AsyncSession, *, tenant_id: uuid.UUID, name: str, age_range: str | None) -> Group:
    group = Group(tenant_id=tenant_id, name=name, age_range=age_range)
    db.add(group)
    await db.flush()
    return group


async def get_group(db: AsyncSession, *, tenant_id: uuid.UUID, group_id: uuid.UUID) -> Group | None:
    result = await db.execute(
        select(Group).where(Group.id == group_id, Group.tenant_id == tenant_id)
    )
    return result.scalar_one_or_none()


async def list_groups(db: AsyncSession, *, tenant_id: uuid.UUID) -> list[Group]:
    result = await db.execute(select(Group).where(Group.tenant_id == tenant_id).order_by(Group.name))
    return list(result.scalars().all())


async def set_teacher_group(db: AsyncSession, *, teacher: User, group_id: uuid.UUID | None) -> User:
    teacher.group_id = group_id
    await db.flush()
    return teacher


async def set_group_teachers(
    db: AsyncSession, *, tenant_id: uuid.UUID, group_id: uuid.UUID, teacher_ids: list[uuid.UUID]
) -> None:
    """Guruh tarbiyachilarining ro'yxatini aynan berilganiga tenglashtiradi.

    Ro'yxatdan chiqarilgani guruhsiz qoladi, kiritilgani esa oldingi guruhidan
    ko'chib keladi — bitta tarbiyachi bir vaqtda bitta guruhda bo'ladi."""
    detach = sa_update(User).where(User.tenant_id == tenant_id, User.group_id == group_id)
    if teacher_ids:
        detach = detach.where(User.id.not_in(teacher_ids))
    await db.execute(detach.values(group_id=None))

    if teacher_ids:
        await db.execute(
            sa_update(User)
            .where(User.tenant_id == tenant_id, User.id.in_(teacher_ids))
            .values(group_id=group_id)
        )
    await db.flush()


async def clear_group_teachers(db: AsyncSession, *, group_id: uuid.UUID) -> None:
    """Guruhni o'chirishdan oldin — tarbiyachilar unga ishora qilib turolmaydi."""
    await db.execute(sa_update(User).where(User.group_id == group_id).values(group_id=None))
    await db.flush()


async def update_group(db: AsyncSession, *, group: Group, **fields) -> Group:
    for key, value in fields.items():
        setattr(group, key, value)
    await db.flush()
    return group


async def delete_group(db: AsyncSession, *, group: Group) -> None:
    await db.delete(group)
    await db.flush()


async def count_children_by_group(db: AsyncSession, *, tenant_id: uuid.UUID) -> dict[uuid.UUID, int]:
    """Guruh -> undagi faol bolalar soni. Guruhlar ro'yxati uchun bitta so'rovda
    olinadi; nofaol qilingan bolalar sanalmaydi, chunki ular bog'chaga qatnamaydi."""
    result = await db.execute(
        select(Child.group_id, func.count(Child.id))
        .where(Child.tenant_id == tenant_id, Child.group_id.is_not(None), Child.is_active.is_(True))
        .group_by(Child.group_id)
    )
    return {group_id: count for group_id, count in result.all()}


async def count_children_in_group(db: AsyncSession, *, group_id: uuid.UUID) -> int:
    """Faol/nofaol farqi yo'q — guruhni o'chirishga to'sqinlik qiladigan har qanday bola."""
    result = await db.execute(select(func.count(Child.id)).where(Child.group_id == group_id))
    return int(result.scalar_one())


async def get_group_for_teacher(db: AsyncSession, *, tenant_id: uuid.UUID, teacher_id: uuid.UUID) -> Group | None:
    """Tarbiyachining guruhi — "mening guruhim" degan har bir tekshiruv shu yerdan.

    Guruhda bir nechta tarbiyachi bo'lishi mumkin, lekin tarbiyachida bitta
    guruh: javob har doim bitta bo'ladi.

    Rol ham tekshiriladi. Guruh faqat tarbiyachiga biriktiriladi, ya'ni bu
    ortiqchadek — lekin ustunning o'zi buni bilmaydi va bir kun boshqa rolga
    qiymat tushib qolsa, u guruhning bolalarini ko'ra boshlardi."""
    result = await db.execute(
        select(Group)
        .join(User, User.group_id == Group.id)
        .where(Group.tenant_id == tenant_id, User.id == teacher_id, User.role == Role.TEACHER.value)
    )
    return result.scalar_one_or_none()


async def list_teachers_by_group(
    db: AsyncSession, *, tenant_id: uuid.UUID
) -> dict[uuid.UUID, list[User]]:
    """Guruh -> undagi tarbiyachilar. Guruhlar ro'yxati uchun bitta so'rovda
    olinadi, har bir guruh uchun alohida so'rov ketmasligi kerak."""
    result = await db.execute(
        select(User)
        .where(
            User.tenant_id == tenant_id,
            User.group_id.is_not(None),
            User.role == Role.TEACHER.value,
        )
        .order_by(User.first_name, User.last_name)
    )
    teachers: dict[uuid.UUID, list[User]] = {}
    for teacher in result.scalars().all():
        teachers.setdefault(teacher.group_id, []).append(teacher)
    return teachers


async def create_child(
    db: AsyncSession,
    *,
    tenant_id: uuid.UUID,
    first_name: str,
    last_name: str,
    middle_name: str | None = None,
    birth_date: date | None,
    birth_certificate_number: str | None,
    pinfl: str | None,
    group_id: uuid.UUID | None,
) -> Child:
    child = Child(
        tenant_id=tenant_id,
        first_name=first_name,
        last_name=last_name,
        middle_name=middle_name,
        birth_date=birth_date,
        birth_certificate_number=birth_certificate_number,
        pinfl=pinfl,
        group_id=group_id,
    )
    db.add(child)
    await db.flush()
    return child


async def get_child(db: AsyncSession, *, tenant_id: uuid.UUID, child_id: uuid.UUID) -> Child | None:
    result = await db.execute(
        select(Child).where(Child.id == child_id, Child.tenant_id == tenant_id)
    )
    return result.scalar_one_or_none()


async def get_child_by_pinfl(db: AsyncSession, *, tenant_id: uuid.UUID, pinfl: str) -> Child | None:
    """PINFIL bo'yicha bolani topadi — dublikat kiritishdan oldin tekshirish uchun."""
    result = await db.execute(
        select(Child).where(Child.tenant_id == tenant_id, Child.pinfl == pinfl)
    )
    return result.scalar_one_or_none()


async def list_children(
    db: AsyncSession,
    *,
    tenant_id: uuid.UUID,
    group_id: uuid.UUID | None = None,
    is_active: bool | None = None,
    limit: int | None = None,
    offset: int = 0,
) -> list[Child]:
    query = select(Child).where(Child.tenant_id == tenant_id)
    if group_id is not None:
        query = query.where(Child.group_id == group_id)
    if is_active is not None:
        query = query.where(Child.is_active == is_active)
    query = query.order_by(Child.first_name, Child.last_name).offset(offset)
    if limit is not None:
        query = query.limit(limit)
    result = await db.execute(query)
    return list(result.scalars().all())


async def list_children_for_parent(
    db: AsyncSession,
    *,
    tenant_id: uuid.UUID,
    parent_id: uuid.UUID,
    limit: int | None = None,
    offset: int = 0,
) -> list[Child]:
    query = (
        select(Child)
        .join(ParentChild, ParentChild.child_id == Child.id)
        .where(Child.tenant_id == tenant_id, ParentChild.parent_id == parent_id)
        .order_by(Child.first_name, Child.last_name)
        .offset(offset)
    )
    if limit is not None:
        query = query.limit(limit)
    result = await db.execute(query)
    return list(result.scalars().all())


async def link_parent(
    db: AsyncSession, *, parent_id: uuid.UUID, child_id: uuid.UUID, relation: str | None = None
) -> ParentChild:
    link = ParentChild(parent_id=parent_id, child_id=child_id, relation=relation)
    db.add(link)
    await db.flush()
    return link


async def get_parent_link(
    db: AsyncSession, *, parent_id: uuid.UUID, child_id: uuid.UUID
) -> ParentChild | None:
    result = await db.execute(
        select(ParentChild).where(ParentChild.parent_id == parent_id, ParentChild.child_id == child_id)
    )
    return result.scalar_one_or_none()


async def set_parent_relation(db: AsyncSession, *, link: ParentChild, relation: str | None) -> ParentChild:
    link.relation = relation
    await db.flush()
    return link


async def is_parent_of_child(db: AsyncSession, *, parent_id: uuid.UUID, child_id: uuid.UUID) -> bool:
    result = await db.execute(
        select(ParentChild).where(ParentChild.parent_id == parent_id, ParentChild.child_id == child_id)
    )
    return result.scalar_one_or_none() is not None


async def has_father_link(db: AsyncSession, *, child_id: uuid.UUID) -> bool:
    result = await db.execute(
        select(ParentChild).where(ParentChild.child_id == child_id, ParentChild.relation == "father")
    )
    return result.scalar_one_or_none() is not None


async def list_parents_for_child(db: AsyncSession, *, child_id: uuid.UUID) -> list[tuple[User, str | None]]:
    result = await db.execute(
        select(User, ParentChild.relation)
        .join(ParentChild, ParentChild.parent_id == User.id)
        .where(ParentChild.child_id == child_id)
        .order_by(User.first_name)
    )
    return [(row[0], row[1]) for row in result.all()]


async def update_child(db: AsyncSession, *, child: Child, **fields) -> Child:
    for key, value in fields.items():
        setattr(child, key, value)
    await db.flush()
    return child


async def delete_child(db: AsyncSession, *, child: Child) -> None:
    await db.delete(child)
    await db.flush()


async def delete_parent_links_for_child(db: AsyncSession, *, child_id: uuid.UUID) -> None:
    await db.execute(sa_delete(ParentChild).where(ParentChild.child_id == child_id))


async def delete_parent_links_for_parent(db: AsyncSession, *, parent_id: uuid.UUID) -> None:
    await db.execute(sa_delete(ParentChild).where(ParentChild.parent_id == parent_id))


async def group_names_by_teacher(db: AsyncSession, *, tenant_id: uuid.UUID) -> dict[uuid.UUID, list[str]]:
    """Tarbiyachi -> guruh nomlari. Ro'yxatni guruh bo'yicha filtrlash uchun bitta
    so'rovda olinadi, har bir qator uchun alohida so'rov ketmasligi kerak."""
    result = await db.execute(
        select(User.id, Group.name)
        .join(Group, Group.id == User.group_id)
        .where(User.tenant_id == tenant_id, User.role == Role.TEACHER.value)
    )
    names: dict[uuid.UUID, list[str]] = {}
    for teacher_id, name in result.all():
        names.setdefault(teacher_id, []).append(name)
    return names


async def group_names_by_parent(db: AsyncSession, *, tenant_id: uuid.UUID) -> dict[uuid.UUID, list[str]]:
    """Ota-ona -> farzandlari guruhlarining nomlari.

    Ota-onaning o'z guruhi yo'q, u farzandi orqali guruhga tegishli bo'ladi va
    farzandlari turli guruhlarda bo'lishi mumkin.
    """
    result = await db.execute(
        select(ParentChild.parent_id, Group.name)
        .join(Child, Child.id == ParentChild.child_id)
        .join(Group, Group.id == Child.group_id)
        .where(Child.tenant_id == tenant_id)
        .distinct()
    )
    names: dict[uuid.UUID, list[str]] = {}
    for parent_id, name in result.all():
        names.setdefault(parent_id, []).append(name)
    return names
