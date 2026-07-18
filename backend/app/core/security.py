from datetime import datetime, timedelta, timezone
from typing import Any

import bcrypt
import jwt

from app.core.config import settings


def hash_password(password: str) -> str:
    return bcrypt.hashpw(password.encode(), bcrypt.gensalt()).decode()


def verify_password(password: str, password_hash: str) -> bool:
    return bcrypt.checkpw(password.encode(), password_hash.encode())


def _create_token(claims: dict[str, Any], expires_delta: timedelta, token_type: str) -> str:
    payload = {
        **claims,
        "type": token_type,
        "exp": datetime.now(timezone.utc) + expires_delta,
        "iat": datetime.now(timezone.utc),
    }
    return jwt.encode(payload, settings.jwt_secret_key, algorithm=settings.jwt_algorithm)


def create_access_token(*, user_id: str, tenant_id: str | None, role: str) -> str:
    claims = {"sub": user_id, "tenant_id": tenant_id, "role": role}
    expires_delta = timedelta(minutes=settings.access_token_expire_minutes)
    return _create_token(claims, expires_delta, "access")


def create_refresh_token(*, user_id: str) -> str:
    expires_delta = timedelta(days=settings.refresh_token_expire_days)
    return _create_token({"sub": user_id}, expires_delta, "refresh")


def create_telegram_link_token(*, user_id: str) -> str:
    expires_delta = timedelta(minutes=settings.telegram_link_token_expire_minutes)
    return _create_token({"sub": user_id}, expires_delta, "telegram_link")


def decode_token(token: str) -> dict[str, Any]:
    return jwt.decode(token, settings.jwt_secret_key, algorithms=[settings.jwt_algorithm])
