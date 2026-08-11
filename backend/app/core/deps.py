from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from app.core.revocation import is_revoked
from app.core.roles import Role
from app.core.security import decode_token

bearer_scheme = HTTPBearer()


async def get_current_claims(
    credentials: HTTPAuthorizationCredentials = Depends(bearer_scheme),
) -> dict:
    try:
        claims = decode_token(credentials.credentials)
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Yaroqsiz yoki muddati o'tgan token",
        ) from exc

    if claims.get("type") != "access":
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Access token talab qilinadi",
        )

    # Sessiya bekor qilinganmi — chiqish, parol almashtirish yoki xodimni
    # bo'shatish. Imzoning to'g'riligi bu savolga javob bermaydi: token 30
    # daqiqa yashaydi va busiz bo'shatilgan tarbiyachi o'sha vaqt ichida
    # davomatni o'zgartira olardi.
    if await is_revoked(claims["sub"], claims.get("iat")):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Sessiya tugatilgan. Qaytadan kiring.",
        )

    return claims


def get_current_tenant_id(claims: dict = Depends(get_current_claims)) -> str | None:
    """Har bir so'rovda tenant_id JWT'dan olinadi. Super-admin uchun None
    qaytishi mumkin — bu holda chaqiruvchi kod barcha tenantlarni ko'ra oladi.
    """
    return claims.get("tenant_id")


def require_roles(*allowed_roles: Role):
    def dependency(claims: dict = Depends(get_current_claims)) -> dict:
        if claims.get("role") not in {role.value for role in allowed_roles}:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Bu amal uchun ruxsat yo'q",
            )
        return claims

    return dependency
