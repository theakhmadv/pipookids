import uuid

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.security import create_access_token, create_refresh_token, decode_token, verify_password
from app.modules.users.models import User
from app.modules.users.repository import get_by_email, get_by_id


class AuthError(Exception):
    pass


async def authenticate(db: AsyncSession, email: str, password: str) -> User:
    user = await get_by_email(db, email)
    if user is None or not verify_password(password, user.password_hash):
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
