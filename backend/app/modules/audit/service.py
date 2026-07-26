import uuid

from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.audit.repository import list_audit_logs
from app.modules.audit.schemas import AuditLogOut
from app.modules.users.repository import list_by_ids


async def get_audit_logs_for_tenant(
    db: AsyncSession, *, tenant_id: uuid.UUID, limit: int = 100, offset: int = 0
) -> list[AuditLogOut]:
    logs = await list_audit_logs(db, tenant_id=tenant_id, limit=limit, offset=offset)

    # Ismlarni bitta so'rovda olamiz. Ilgari har bir qator uchun alohida so'rov
    # ketardi — 500 ta yozuvli sahifa 500 ta so'rovga aylanardi.
    actor_ids = {log.actor_user_id for log in logs if log.actor_user_id is not None}
    actors = await list_by_ids(db, user_ids=list(actor_ids)) if actor_ids else []
    names_by_id = {
        actor.id: (f"{actor.first_name or ''} {actor.last_name or ''}".strip() or None)
        for actor in actors
    }

    results: list[AuditLogOut] = []
    for log in logs:
        actor_name = names_by_id.get(log.actor_user_id) if log.actor_user_id else None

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
