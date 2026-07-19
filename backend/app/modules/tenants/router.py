import uuid

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.deps import get_current_claims, require_roles
from app.core.roles import Role
from app.modules.tenants.schemas import (
    TenantAdminCreateRequest,
    TenantCreateRequest,
    TenantDetailOut,
    TenantOut,
)
from app.modules.tenants.service import (
    TenantAccessError,
    TenantAdminCreateError,
    add_tenant_admin,
    create_tenant_org,
    get_all_tenants,
    get_tenant_detail,
)
from app.modules.users.schemas import UserOut

router = APIRouter(prefix="/tenants", tags=["tenants"])


@router.post(
    "",
    response_model=TenantOut,
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(require_roles(Role.SUPER_ADMIN))],
)
async def create_tenant_route(payload: TenantCreateRequest, db: AsyncSession = Depends(get_db)) -> TenantOut:
    return await create_tenant_org(db, payload)


@router.get(
    "",
    response_model=list[TenantOut],
    dependencies=[Depends(require_roles(Role.SUPER_ADMIN))],
)
async def list_tenants_route(db: AsyncSession = Depends(get_db)) -> list[TenantOut]:
    return await get_all_tenants(db)


@router.get("/{tenant_id}", response_model=TenantDetailOut)
async def get_tenant_route(
    tenant_id: uuid.UUID,
    claims: dict = Depends(get_current_claims),
    db: AsyncSession = Depends(get_db),
) -> TenantDetailOut:
    user_tenant_id = claims.get("tenant_id")
    try:
        return await get_tenant_detail(
            db,
            tenant_id=tenant_id,
            role=claims["role"],
            user_tenant_id=uuid.UUID(user_tenant_id) if user_tenant_id else None,
        )
    except TenantAccessError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc


@router.post(
    "/{tenant_id}/admins",
    response_model=UserOut,
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(require_roles(Role.SUPER_ADMIN))],
)
async def create_tenant_admin_route(
    tenant_id: uuid.UUID, payload: TenantAdminCreateRequest, db: AsyncSession = Depends(get_db)
) -> UserOut:
    try:
        return await add_tenant_admin(db, tenant_id=tenant_id, payload=payload)
    except TenantAccessError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc
    except TenantAdminCreateError as exc:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(exc)) from exc
