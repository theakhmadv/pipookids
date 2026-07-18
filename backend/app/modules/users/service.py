import secrets
import uuid

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.core.phone import normalize_phone
from app.core.redis import redis_client
from app.core.roles import Role
from app.core.security import create_access_token, create_refresh_token, decode_token, verify_password
from app.core.telegram import send_telegram_message
from app.modules.children.repository import get_child, get_group, link_parent, set_group_teacher
from app.modules.users.models import User
from app.modules.users.repository import create_user, get_by_email, get_by_id, get_by_phone
from app.modules.users.schemas import ParentCreateRequest, TeacherCreateRequest


class AuthError(Exception):
    pass


class UserCreateError(Exception):
    pass


async def create_teacher(db: AsyncSession, *, tenant_id: uuid.UUID, payload: TeacherCreateRequest) -> User:
    phone = normalize_phone(payload.phone)
    if await get_by_phone(db, phone) is not None:
        raise UserCreateError("Bu telefon raqami allaqachon ro'yxatdan o'tgan")

    if payload.group_id is not None:
        group = await get_group(db, tenant_id=tenant_id, group_id=payload.group_id)
        if group is None:
            raise UserCreateError("Guruh topilmadi")

    teacher = await create_user(
        db,
        tenant_id=tenant_id,
        role=Role.TEACHER.value,
        first_name=payload.first_name,
        last_name=payload.last_name,
        birth_date=payload.birth_date,
        pinfl=payload.pinfl,
        passport_series=payload.passport_series,
        phone=phone,
    )

    if payload.group_id is not None:
        await set_group_teacher(db, group=group, teacher_id=teacher.id)

    await db.commit()
    return teacher


async def create_parent(db: AsyncSession, *, tenant_id: uuid.UUID, payload: ParentCreateRequest) -> User:
    phone = normalize_phone(payload.phone)
    if await get_by_phone(db, phone) is not None:
        raise UserCreateError("Bu telefon raqami allaqachon ro'yxatdan o'tgan")

    if payload.child_id is not None:
        child = await get_child(db, tenant_id=tenant_id, child_id=payload.child_id)
        if child is None:
            raise UserCreateError("Bola topilmadi")

    parent = await create_user(
        db,
        tenant_id=tenant_id,
        role=Role.PARENT.value,
        first_name=payload.first_name,
        last_name=payload.last_name,
        birth_date=payload.birth_date,
        pinfl=payload.pinfl,
        passport_series=payload.passport_series,
        phone=phone,
    )

    if payload.child_id is not None:
        await link_parent(db, parent_id=parent.id, child_id=payload.child_id)

    await db.commit()
    return parent


async def authenticate(db: AsyncSession, email: str, password: str) -> User:
    user = await get_by_email(db, email)
    if user is None or user.password_hash is None or not verify_password(password, user.password_hash):
        raise AuthError("Email yoki parol noto'g'ri")
    return user


def _issue_tokens(user: User) -> dict:
    access_token = create_access_token(
        user_id=str(user.id),
        tenant_id=str(user.tenant_id) if user.tenant_id else None,
        role=user.role,
    )
    refresh_token = create_refresh_token(user_id=str(user.id))
    return {"access_token": access_token, "refresh_token": refresh_token}


async def login(db: AsyncSession, email: str, password: str) -> dict:
    user = await authenticate(db, email, password)
    return _issue_tokens(user)


async def refresh_access_token(db: AsyncSession, refresh_token: str) -> str:
    try:
        claims = decode_token(refresh_token)
    except Exception as exc:
        raise AuthError("Yaroqsiz yoki muddati o'tgan refresh token") from exc

    if claims.get("type") != "refresh":
        raise AuthError("Refresh token talab qilinadi")

    user = await get_by_id(db, uuid.UUID(claims["sub"]))
    if user is None:
        raise AuthError("Foydalanuvchi topilmadi")

    return _issue_tokens(user)["access_token"]


OTP_KEY_PREFIX = "otp:"


async def request_otp(db: AsyncSession, *, phone: str) -> None:
    normalized = normalize_phone(phone)
    user = await get_by_phone(db, normalized)
    if user is None or user.role not in {Role.TEACHER.value, Role.PARENT.value}:
        raise AuthError("Bu raqam ro'yxatdan o'tmagan")

    if user.telegram_chat_id is None:
        raise AuthError(
            "Telegram hisobingiz ulanmagan. Avval botga o'ting, /start bosing va telefon raqamingizni yuboring."
        )

    code = f"{secrets.randbelow(1_000_000):06d}"
    await redis_client.set(f"{OTP_KEY_PREFIX}{normalized}", code, ex=settings.otp_expire_minutes * 60)

    sent = await send_telegram_message(user.telegram_chat_id, f"PipooKids tasdiqlash kodi: {code}")
    if not sent:
        raise AuthError("Kodni Telegram orqali yuborib bo'lmadi. Botni bloklamaganingizga ishonch hosil qiling.")


async def verify_otp(db: AsyncSession, *, phone: str, code: str) -> dict:
    normalized = normalize_phone(phone)
    key = f"{OTP_KEY_PREFIX}{normalized}"
    stored_code = await redis_client.get(key)
    if stored_code is None or stored_code != code:
        raise AuthError("Kod noto'g'ri yoki muddati o'tgan")

    await redis_client.delete(key)

    user = await get_by_phone(db, normalized)
    if user is None:
        raise AuthError("Bu raqam ro'yxatdan o'tmagan")

    return _issue_tokens(user)
