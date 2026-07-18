import uuid

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.core.database import get_db
from app.core.deps import get_current_claims, require_roles
from app.core.roles import Role
from app.modules.messages.schemas import MessageCreate, MessageOut, TelegramLinkOut
from app.modules.messages.service import MessageError, generate_telegram_link_code, get_messages_for_claims, send_message

router = APIRouter(tags=["messages"])


def _require_tenant(tenant_id: str | None) -> uuid.UUID:
    if tenant_id is None:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Tenant aniqlanmadi")
    return uuid.UUID(tenant_id)


@router.post(
    "/messages",
    response_model=MessageOut,
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(require_roles(Role.TENANT_ADMIN, Role.TEACHER))],
)
async def create_message_route(
    payload: MessageCreate,
    claims: dict = Depends(get_current_claims),
    db: AsyncSession = Depends(get_db),
) -> MessageOut:
    try:
        return await send_message(
            db,
            tenant_id=_require_tenant(claims.get("tenant_id")),
            sender_id=uuid.UUID(claims["sub"]),
            sender_role=claims["role"],
            payload=payload,
        )
    except MessageError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc


@router.get("/messages", response_model=list[MessageOut])
async def list_messages_route(
    claims: dict = Depends(get_current_claims),
    db: AsyncSession = Depends(get_db),
) -> list[MessageOut]:
    return await get_messages_for_claims(
        db,
        tenant_id=_require_tenant(claims.get("tenant_id")),
        role=claims["role"],
        user_id=uuid.UUID(claims["sub"]),
    )


@router.get(
    "/telegram/link-token",
    response_model=TelegramLinkOut,
    dependencies=[Depends(require_roles(Role.PARENT))],
)
async def telegram_link_token_route(claims: dict = Depends(get_current_claims)) -> TelegramLinkOut:
    if not settings.telegram_bot_username:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail="Telegram bot sozlanmagan"
        )
    code = await generate_telegram_link_code(user_id=uuid.UUID(claims["sub"]))
    bot_username = settings.telegram_bot_username.lstrip("@")
    deep_link = f"https://t.me/{bot_username}?start={code}"
    return TelegramLinkOut(deep_link=deep_link, expires_in_minutes=settings.telegram_link_token_expire_minutes)
