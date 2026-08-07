import uuid

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.deps import get_current_claims, get_current_tenant_id, require_roles
from app.core.roles import Role
from app.modules.children.schemas import (
    ChildCreate,
    ChildDetailOut,
    ChildOut,
    ChildUpdate,
    GroupCreate,
    GroupOut,
    GroupUpdate,
    LinkParentRequest,
    ParentRelationUpdate,
)
from app.modules.children.service import (
    ChildrenError,
    add_child,
    add_group,
    add_parent_link,
    get_child_detail,
    get_children_for_claims,
    get_groups,
    remove_child,
    remove_group,
    update_parent_relation,
    update_child_detail,
    update_group_detail,
)

router = APIRouter(tags=["children"])


def _require_tenant(tenant_id: str | None) -> uuid.UUID:
    if tenant_id is None:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Tenant aniqlanmadi")
    return uuid.UUID(tenant_id)


@router.post(
    "/groups",
    summary="Guruh yaratish",
    response_model=GroupOut,
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(require_roles(Role.TENANT_ADMIN))],
)
async def create_group_route(
    payload: GroupCreate,
    tenant_id: str | None = Depends(get_current_tenant_id),
    db: AsyncSession = Depends(get_db),
) -> GroupOut:
    return await add_group(db, tenant_id=_require_tenant(tenant_id), payload=payload)


@router.get(
    "/groups",
    summary="Guruhlar ro'yxati",
    response_model=list[GroupOut],
    dependencies=[Depends(require_roles(Role.TENANT_ADMIN, Role.TEACHER, Role.NURSE, Role.PARENT))],
)
async def list_groups_route(
    tenant_id: str | None = Depends(get_current_tenant_id),
    db: AsyncSession = Depends(get_db),
) -> list[GroupOut]:
    return await get_groups(db, tenant_id=_require_tenant(tenant_id))


@router.patch(
    "/groups/{group_id}",
    summary="Guruhni tahrirlash",
    response_model=GroupOut,
    dependencies=[Depends(require_roles(Role.TENANT_ADMIN))],
)
async def update_group_route(
    group_id: uuid.UUID,
    payload: GroupUpdate,
    claims: dict = Depends(get_current_claims),
    db: AsyncSession = Depends(get_db),
) -> GroupOut:
    try:
        return await update_group_detail(
            db,
            tenant_id=_require_tenant(claims.get("tenant_id")),
            group_id=group_id,
            payload=payload,
            actor_user_id=uuid.UUID(claims["sub"]),
        )
    except ChildrenError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc


@router.delete(
    "/groups/{group_id}",
    summary="Guruhni o'chirish",
    status_code=status.HTTP_204_NO_CONTENT,
    dependencies=[Depends(require_roles(Role.TENANT_ADMIN))],
)
async def delete_group_route(
    group_id: uuid.UUID,
    claims: dict = Depends(get_current_claims),
    db: AsyncSession = Depends(get_db),
) -> None:
    try:
        await remove_group(
            db,
            tenant_id=_require_tenant(claims.get("tenant_id")),
            group_id=group_id,
            actor_user_id=uuid.UUID(claims["sub"]),
        )
    except ChildrenError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc


@router.post(
    "/children",
    summary="Bola qo'shish",
    response_model=ChildOut,
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(require_roles(Role.TENANT_ADMIN))],
)
async def create_child_route(
    payload: ChildCreate,
    claims: dict = Depends(get_current_claims),
    db: AsyncSession = Depends(get_db),
) -> ChildOut:
    try:
        return await add_child(
            db,
            tenant_id=_require_tenant(claims.get("tenant_id")),
            payload=payload,
            actor_user_id=uuid.UUID(claims["sub"]),
        )
    except ChildrenError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc


@router.get("/children", summary="Bolalar ro'yxati", response_model=list[ChildOut])
async def list_children_route(
    group_id: uuid.UUID | None = None,
    is_active: bool | None = None,
    limit: int = Query(200, ge=1, le=500),
    offset: int = Query(0, ge=0),
    claims: dict = Depends(get_current_claims),
    db: AsyncSession = Depends(get_db),
) -> list[ChildOut]:
    tenant_id = _require_tenant(claims.get("tenant_id"))
    return await get_children_for_claims(
        db,
        tenant_id=tenant_id,
        role=claims["role"],
        user_id=uuid.UUID(claims["sub"]),
        group_id=group_id,
        is_active=is_active,
        limit=limit,
        offset=offset,
    )


@router.get("/children/{child_id}", summary="Bola ma'lumotlari", response_model=ChildDetailOut)
async def get_child_route(
    child_id: uuid.UUID,
    claims: dict = Depends(get_current_claims),
    db: AsyncSession = Depends(get_db),
) -> ChildDetailOut:
    try:
        return await get_child_detail(
            db,
            tenant_id=_require_tenant(claims.get("tenant_id")),
            child_id=child_id,
            role=claims["role"],
            user_id=uuid.UUID(claims["sub"]),
        )
    except ChildrenError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc


@router.patch(
    "/children/{child_id}",
    summary="Bolani tahrirlash",
    response_model=ChildDetailOut,
    dependencies=[Depends(require_roles(Role.TENANT_ADMIN))],
)
async def update_child_route(
    child_id: uuid.UUID,
    payload: ChildUpdate,
    claims: dict = Depends(get_current_claims),
    db: AsyncSession = Depends(get_db),
) -> ChildDetailOut:
    try:
        return await update_child_detail(
            db,
            tenant_id=_require_tenant(claims.get("tenant_id")),
            child_id=child_id,
            payload=payload,
            actor_user_id=uuid.UUID(claims["sub"]),
        )
    except ChildrenError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc


@router.delete(
    "/children/{child_id}",
    summary="Bolani o'chirish",
    status_code=status.HTTP_204_NO_CONTENT,
    dependencies=[Depends(require_roles(Role.TENANT_ADMIN))],
)
async def delete_child_route(
    child_id: uuid.UUID,
    claims: dict = Depends(get_current_claims),
    db: AsyncSession = Depends(get_db),
) -> None:
    try:
        await remove_child(
            db,
            tenant_id=_require_tenant(claims.get("tenant_id")),
            child_id=child_id,
            actor_user_id=uuid.UUID(claims["sub"]),
        )
    except ChildrenError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc


@router.post(
    "/children/{child_id}/parents",
    summary="Bolaga ota-ona biriktirish",
    status_code=status.HTTP_204_NO_CONTENT,
    dependencies=[Depends(require_roles(Role.TENANT_ADMIN))],
)
async def link_parent_route(
    child_id: uuid.UUID,
    payload: LinkParentRequest,
    tenant_id: str | None = Depends(get_current_tenant_id),
    db: AsyncSession = Depends(get_db),
) -> None:
    try:
        await add_parent_link(
            db,
            tenant_id=_require_tenant(tenant_id),
            child_id=child_id,
            parent_pinfl=payload.parent_pinfl,
            relation=payload.relation,
        )
    except ChildrenError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc


@router.patch(
    "/children/{child_id}/parents/{parent_id}",
    summary="Ota-ona munosabatini o'zgartirish (otasi/onasi)",
    status_code=status.HTTP_204_NO_CONTENT,
    dependencies=[Depends(require_roles(Role.TENANT_ADMIN))],
)
async def update_parent_relation_route(
    child_id: uuid.UUID,
    parent_id: uuid.UUID,
    payload: ParentRelationUpdate,
    tenant_id: str | None = Depends(get_current_tenant_id),
    db: AsyncSession = Depends(get_db),
) -> None:
    try:
        await update_parent_relation(
            db,
            tenant_id=_require_tenant(tenant_id),
            child_id=child_id,
            parent_id=parent_id,
            relation=payload.relation,
        )
    except ChildrenError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc
