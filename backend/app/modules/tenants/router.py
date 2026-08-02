import uuid

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.deps import get_current_claims, require_roles
from app.core.roles import Role
from app.modules.tenants.schemas import (
    TenantAdminCreateRequest,
    TenantAdminUpdateRequest,
    TenantCreateRequest,
    TenantDetailOut,
    TenantOut,
    TenantStatusUpdateRequest,
    TenantSummaryOut,
    TenantUpdateRequest,
)
from app.modules.tenants.service import (
    TenantAccessError,
    TenantAdminCreateError,
    TenantUpdateError,
    add_tenant_admin,
    create_tenant_org,
    delete_tenant,
    get_all_tenants_summary,
    get_tenant_detail,
    remove_tenant_admin,
    update_tenant_admin,
    update_tenant_info,
    update_tenant_status,
)
from app.modules.users.schemas import UserOut

router = APIRouter(prefix="/tenants", tags=["tenants"])


@router.post(
    "",
    summary="Bog'cha yaratish",
    response_model=TenantOut,
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(require_roles(Role.SUPER_ADMIN))],
)
async def create_tenant_route(payload: TenantCreateRequest, db: AsyncSession = Depends(get_db)) -> TenantOut:
    return await create_tenant_org(db, payload)


@router.get(
    "",
    summary="Bog'chalar ro'yxati",
    response_model=list[TenantSummaryOut],
    dependencies=[Depends(require_roles(Role.SUPER_ADMIN))],
)
async def list_tenants_route(db: AsyncSession = Depends(get_db)) -> list[TenantSummaryOut]:
    return await get_all_tenants_summary(db)


@router.get("/{tenant_id}", summary="Bog'cha ma'lumotlari", response_model=TenantDetailOut)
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


@router.patch(
    "/{tenant_id}",
    summary="Bog'chani tahrirlash",
    response_model=TenantOut,
    dependencies=[Depends(require_roles(Role.SUPER_ADMIN))],
)
async def update_tenant_route(
    tenant_id: uuid.UUID,
    payload: TenantUpdateRequest,
    claims: dict = Depends(get_current_claims),
    db: AsyncSession = Depends(get_db),
) -> TenantOut:
    try:
        return await update_tenant_info(
            db, tenant_id=tenant_id, payload=payload, actor_user_id=uuid.UUID(claims["sub"])
        )
    except TenantAccessError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc


@router.patch(
    "/{tenant_id}/status",
    summary="Bog'cha holatini o'zgartirish",
    response_model=TenantOut,
    dependencies=[Depends(require_roles(Role.SUPER_ADMIN))],
)
async def update_tenant_status_route(
    tenant_id: uuid.UUID,
    payload: TenantStatusUpdateRequest,
    claims: dict = Depends(get_current_claims),
    db: AsyncSession = Depends(get_db),
) -> TenantOut:
    try:
        return await update_tenant_status(
            db, tenant_id=tenant_id, status=payload.status, actor_user_id=uuid.UUID(claims["sub"])
        )
    except TenantAccessError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc
    except TenantUpdateError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc


@router.delete(
    "/{tenant_id}",
    summary="Bog'chani o'chirish",
    status_code=status.HTTP_204_NO_CONTENT,
    dependencies=[Depends(require_roles(Role.SUPER_ADMIN))],
)
async def delete_tenant_route(
    tenant_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
) -> None:
    try:
        await delete_tenant(db, tenant_id=tenant_id)
    except TenantAccessError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc


@router.post(
    "/{tenant_id}/admins",
    summary="Bog'chaga admin qo'shish",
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


@router.patch(
    "/{tenant_id}/admins/{admin_id}",
    summary="Bog'cha adminini tahrirlash",
    response_model=UserOut,
    dependencies=[Depends(require_roles(Role.SUPER_ADMIN))],
)
async def update_tenant_admin_route(
    tenant_id: uuid.UUID,
    admin_id: uuid.UUID,
    payload: TenantAdminUpdateRequest,
    claims: dict = Depends(get_current_claims),
    db: AsyncSession = Depends(get_db),
) -> UserOut:
    try:
        return await update_tenant_admin(
            db,
            tenant_id=tenant_id,
            admin_id=admin_id,
            payload=payload,
            actor_user_id=uuid.UUID(claims["sub"]),
        )
    except TenantAccessError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc
    except TenantAdminCreateError as exc:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(exc)) from exc


@router.delete(
    "/{tenant_id}/admins/{admin_id}",
    summary="Bog'cha adminini o'chirish",
    status_code=status.HTTP_204_NO_CONTENT,
    dependencies=[Depends(require_roles(Role.SUPER_ADMIN))],
)
async def remove_tenant_admin_route(
    tenant_id: uuid.UUID,
    admin_id: uuid.UUID,
    claims: dict = Depends(get_current_claims),
    db: AsyncSession = Depends(get_db),
) -> None:
    try:
        await remove_tenant_admin(
            db, tenant_id=tenant_id, admin_id=admin_id, actor_user_id=uuid.UUID(claims["sub"])
        )
    except TenantAccessError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc
    except TenantUpdateError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc
