import uuid
from datetime import date

from sqlalchemy import select
from sqlalchemy import update as sa_update
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.roles import Role
from app.modules.users.models import User


async def get_by_email(db: AsyncSession, email: str) -> User | None:
    result = await db.execute(select(User).where(User.email == email))
    return result.scalar_one_or_none()


async def get_by_phone(db: AsyncSession, phone: str) -> User | None:
    result = await db.execute(select(User).where(User.phone == phone))
    return result.scalar_one_or_none()


async def get_parent_by_pinfl_in_tenant(db: AsyncSession, *, tenant_id: uuid.UUID, pinfl: str) -> User | None:
    """PINFL bo'yicha unique cheklov yo'q — bitta jismoniy shaxs turli bog'chalarda
    (yoki xatolik natijasida bitta bog'chada) bir necha marta ro'yxatdan o'tgan bo'lishi mumkin,
    shu sababli qidiruv tenant va rolga ham cheklanadi."""
    result = await db.execute(
        select(User).where(User.tenant_id == tenant_id, User.pinfl == pinfl, User.role == Role.PARENT.value)
    )
    return result.scalars().first()


async def get_by_telegram_chat_id(db: AsyncSession, chat_id: str) -> User | None:
    result = await db.execute(select(User).where(User.telegram_chat_id == chat_id))
    return result.scalar_one_or_none()


async def get_by_id(db: AsyncSession, user_id: uuid.UUID) -> User | None:
    result = await db.execute(select(User).where(User.id == user_id))
    return result.scalar_one_or_none()


async def list_by_ids(db: AsyncSession, *, user_ids: list[uuid.UUID]) -> list[User]:
    """Bir nechta foydalanuvchini bitta so'rovda oladi — ismlarni ro'yxatga
    qo'shishda har bir qator uchun alohida so'rov ketmasligi uchun."""
    if not user_ids:
        return []
    result = await db.execute(select(User).where(User.id.in_(user_ids)))
    return list(result.scalars().all())


async def create_user(
    db: AsyncSession,
    *,
    tenant_id: uuid.UUID | None,
    role: str,
    first_name: str | None = None,
    last_name: str | None = None,
    middle_name: str | None = None,
    birth_date: date | None = None,
    pinfl: str | None = None,
    passport_series: str | None = None,
    email: str | None = None,
    password_hash: str | None = None,
    phone: str | None = None,
) -> User:
    user = User(
        tenant_id=tenant_id,
        role=role,
        first_name=first_name,
        last_name=last_name,
        middle_name=middle_name,
        birth_date=birth_date,
        pinfl=pinfl,
        passport_series=passport_series,
        email=email,
        password_hash=password_hash,
        phone=phone,
    )
    db.add(user)
    await db.flush()
    return user


async def list_by_tenant(
    db: AsyncSession,
    *,
    tenant_id: uuid.UUID,
    role: str | None = None,
    is_active: bool | None = None,
    limit: int | None = None,
    offset: int = 0,
) -> list[User]:
    query = select(User).where(User.tenant_id == tenant_id)
    if role is not None:
        query = query.where(User.role == role)
    if is_active is not None:
        query = query.where(User.is_active == is_active)
    query = query.order_by(User.role, User.first_name).offset(offset)
    if limit is not None:
        query = query.limit(limit)
    result = await db.execute(query)
    return list(result.scalars().all())


async def update_user(db: AsyncSession, *, user: User, **fields) -> User:
    for key, value in fields.items():
        setattr(user, key, value)
    await db.flush()
    return user


async def delete_user(db: AsyncSession, *, user: User) -> None:
    await db.delete(user)
    await db.flush()


async def set_telegram_chat_id(db: AsyncSession, *, phone: str, chat_id: str) -> User | None:
    """Telegram hisobini raqam egasiga bog'laydi.

    Chat avval boshqa yozuvga bog'langan bo'lsa, o'sha yozuvdan uziladi. Ustun
    unique, ya'ni buni qilmasdan yozish xatoga olib borardi va odam botga
    umuman ulana olmasdi — o'zi hech narsa qila olmaydigan holatda.

    Bu kamdan-kam emas: bog'chada bir odam ham ota-ona, ham xodim bo'ladi (o'z
    bolasi shu yerda), ikkita raqam bilan ikkita yozuvda turadi va Telegram
    hisobi bitta. Telefon raqamini almashtirgan odam ham shu yo'lga tushadi.
    """
    user = await get_by_phone(db, phone)
    if user is None:
        return None

    await db.execute(
        sa_update(User)
        .where(User.telegram_chat_id == chat_id, User.id != user.id)
        .values(telegram_chat_id=None)
    )
    user.telegram_chat_id = chat_id
    await db.commit()
    return user


async def list_linked_parent_chat_ids(db: AsyncSession) -> list[str]:
    return await list_linked_chat_ids(db, roles=[Role.PARENT.value])


async def list_linked_chat_ids(db: AsyncSession, *, roles: list[str]) -> list[str]:
    result = await db.execute(
        select(User.telegram_chat_id).where(User.role.in_(roles), User.telegram_chat_id.is_not(None))
    )
    return [row[0] for row in result.all()]
