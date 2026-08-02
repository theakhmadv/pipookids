import uuid

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.deps import get_current_tenant_id, require_roles
from app.core.roles import Role
from app.modules.audit.schemas import AuditLogOut
from app.modules.audit.service import get_audit_logs_for_tenant

router = APIRouter(prefix="/audit-logs", tags=["audit"])


def _require_tenant(tenant_id: str | None) -> uuid.UUID:
    if tenant_id is None:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Tenant aniqlanmadi")
    return uuid.UUID(tenant_id)


@router.get(
    "",
    summary="O'zgarishlar tarixi",
    response_model=list[AuditLogOut],
    dependencies=[Depends(require_roles(Role.TENANT_ADMIN))],
)
async def list_audit_logs_route(
    limit: int = Query(100, ge=1, le=500),
    offset: int = Query(0, ge=0),
    tenant_id: str | None = Depends(get_current_tenant_id),
    db: AsyncSession = Depends(get_db),
) -> list[AuditLogOut]:
    return await get_audit_logs_for_tenant(db, tenant_id=_require_tenant(tenant_id), limit=limit, offset=offset)
