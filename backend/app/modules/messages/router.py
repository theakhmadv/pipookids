import uuid

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Query, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.core.database import get_db
from app.core.deps import get_current_claims, require_roles
from app.core.roles import Role
from app.modules.messages.schemas import MessageCreate, MessageOut
from app.modules.messages.service import MessageError, get_messages_for_claims, send_message

router = APIRouter(tags=["messages"])


def _require_tenant(tenant_id: str | None) -> uuid.UUID:
    if tenant_id is None:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Tenant aniqlanmadi")
    return uuid.UUID(tenant_id)


@router.post(
    "/messages",
    summary="Xabar yuborish",
    response_model=MessageOut,
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(require_roles(Role.TENANT_ADMIN, Role.TEACHER))],
)
async def create_message_route(
    payload: MessageCreate,
    background_tasks: BackgroundTasks,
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
            background_tasks=background_tasks,
        )
    except MessageError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc


@router.get(
    "/messages",
    summary="Xabarlar tarixi",
    response_model=list[MessageOut],
    dependencies=[Depends(require_roles(Role.TENANT_ADMIN, Role.TEACHER, Role.PARENT))],
)
async def list_messages_route(
    limit: int = Query(200, ge=1, le=500),
    offset: int = Query(0, ge=0),
    claims: dict = Depends(get_current_claims),
    db: AsyncSession = Depends(get_db),
) -> list[MessageOut]:
    return await get_messages_for_claims(
        db,
        tenant_id=_require_tenant(claims.get("tenant_id")),
        role=claims["role"],
        user_id=uuid.UUID(claims["sub"]),
        limit=limit,
        offset=offset,
    )


@router.get("/telegram/bot-username", summary="Telegram bot foydalanuvchi nomi")
async def telegram_bot_username_route() -> dict[str, str]:
    return {"username": settings.telegram_bot_username.lstrip("@")}
