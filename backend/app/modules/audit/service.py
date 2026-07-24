import uuid

from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.audit.repository import list_audit_logs
from app.modules.audit.schemas import AuditLogOut
from app.modules.users.repository import get_by_id


async def get_audit_logs_for_tenant(
    db: AsyncSession, *, tenant_id: uuid.UUID, limit: int = 100, offset: int = 0
) -> list[AuditLogOut]:
    logs = await list_audit_logs(db, tenant_id=tenant_id, limit=limit, offset=offset)

    results: list[AuditLogOut] = []
    for log in logs:
        actor_name = None
        if log.actor_user_id is not None:
            actor = await get_by_id(db, log.actor_user_id)
            if actor is not None:
                actor_name = f"{actor.first_name or ''} {actor.last_name or ''}".strip() or None

        results.append(
            AuditLogOut(
                id=log.id,
                actor_user_id=log.actor_user_id,
                actor_name=actor_name,
                action=log.action,
                entity_type=log.entity_type,
                entity_id=log.entity_id,
                details=log.details,
                created_at=log.created_at,
            )
        )
    return results
