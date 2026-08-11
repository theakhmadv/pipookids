import uuid
from calendar import monthrange
from datetime import datetime, time, timezone

from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.roles import Role
from app.core.security import hash_password
from app.modules.audit.repository import create_audit_log
from app.modules.tenants.models import Tenant
from app.modules.tenants.repository import (
    STAFF_ROLES,
    count_all_children,
    count_all_users_by_role,
    count_children_by_tenant,
    count_children_for_tenant,
    count_staff_by_tenant,
    count_tenants_by_status,
    count_users_for_tenant,
    create_tenant,
    delete_tenant_cascade,
    delete_tenant_row,
    get_tenant,
    list_tenants,
    set_tenant_status,
    sum_platform_revenue,
    update_tenant,
)
from app.modules.tenants.schemas import (
    PlatformSummaryOut,
    TenantAdminCreateRequest,
    TenantAdminOut,
    TenantAdminUpdateRequest,
    TenantCreateRequest,
    TenantDetailOut,
    TenantSummaryOut,
    TenantUpdateRequest,
)
from app.modules.users.models import User
from app.modules.users.repository import create_user, get_by_email, get_by_id, list_by_tenant, update_user
from app.modules.users.repository import delete_user as delete_user_row

ALLOWED_TENANT_STATUSES = {"active", "suspended"}


class TenantAccessError(Exception):
    pass


class TenantAdminCreateError(Exception):
    pass


class TenantUpdateError(Exception):
    pass


async def create_tenant_org(db: AsyncSession, payload: TenantCreateRequest) -> Tenant:
    tenant = await create_tenant(
        db,
        name=payload.name,
        inn=payload.inn,
        license_number=payload.license_number,
        address=payload.address,
        phone=payload.phone,
        plan=payload.plan,
    )
    await db.commit()
    return tenant


async def get_all_tenants_summary(db: AsyncSession) -> list[TenantSummaryOut]:
    tenants = await list_tenants(db)
    children_counts = await count_children_by_tenant(db)
    staff_counts = await count_staff_by_tenant(db)
    return [
        TenantSummaryOut(
            id=t.id,
            name=t.name,
            plan=t.plan,
            status=t.status,
            subscription_status=t.subscription_status,
            inn=t.inn,
            license_number=t.license_number,
            address=t.address,
            phone=t.phone,
            created_at=t.created_at,
            children_count=children_counts.get(t.id, 0),
            staff_count=staff_counts.get(t.id, 0),
        )
        for t in tenants
    ]


async def get_tenant_detail(
    db: AsyncSession, *, tenant_id: uuid.UUID, role: str, user_tenant_id: uuid.UUID | None
) -> TenantDetailOut:
    if role != Role.SUPER_ADMIN.value and tenant_id != user_tenant_id:
        raise TenantAccessError("Bu bog'cha ma'lumotlariga ruxsatingiz yo'q")

    tenant = await get_tenant(db, tenant_id=tenant_id)
    if tenant is None:
        raise TenantAccessError("Bog'cha topilmadi")

    admins = await list_by_tenant(db, tenant_id=tenant_id, role=Role.TENANT_ADMIN.value)
    children_count = await count_children_for_tenant(db, tenant_id=tenant_id)
    staff_count = await count_users_for_tenant(db, tenant_id=tenant_id, roles=STAFF_ROLES)
    parents_count = await count_users_for_tenant(db, tenant_id=tenant_id, roles=(Role.PARENT.value,))

    # Adminning pochtasi — uning kirish nomi, ya'ni parol tanlashga urinadigan
    # odam uchun yarim ish. Bu yo'lni ochiq qoldirishning hojati yo'q edi:
    # so'rovni bog'chaning HAR QANDAY foydalanuvchisi yubora oladi, ota-ona
    # ham. Nomi qoladi — kimga murojaat qilishni bilish uchun shuning o'zi
    # yetadi.
    admin_view = [TenantAdminOut.model_validate(a) for a in admins]
    if role not in (Role.SUPER_ADMIN.value, Role.TENANT_ADMIN.value):
        admin_view = [a.model_copy(update={"email": None}) for a in admin_view]

    return TenantDetailOut(
        id=tenant.id,
        name=tenant.name,
        plan=tenant.plan,
        status=tenant.status,
        subscription_status=tenant.subscription_status,
        inn=tenant.inn,
        license_number=tenant.license_number,
        address=tenant.address,
        phone=tenant.phone,
        created_at=tenant.created_at,
        admins=admin_view,
        children_count=children_count,
        staff_count=staff_count,
        parents_count=parents_count,
    )


async def add_tenant_admin(db: AsyncSession, *, tenant_id: uuid.UUID, payload: TenantAdminCreateRequest) -> User:
    tenant = await get_tenant(db, tenant_id=tenant_id)
    if tenant is None:
        raise TenantAccessError("Bog'cha topilmadi")

    if await get_by_email(db, payload.email) is not None:
        raise TenantAdminCreateError("Bu email allaqachon ro'yxatdan o'tgan")

    admin = await create_user(
        db,
        tenant_id=tenant_id,
        role=Role.TENANT_ADMIN.value,
        first_name=payload.first_name,
        last_name=payload.last_name,
        email=payload.email,
        phone=payload.phone,
        password_hash=hash_password(payload.password),
    )
    await db.commit()
    return admin


async def update_tenant_status(
    db: AsyncSession, *, tenant_id: uuid.UUID, status: str, actor_user_id: uuid.UUID
) -> Tenant:
    if status not in ALLOWED_TENANT_STATUSES:
        raise TenantUpdateError("Holat noto'g'ri")

    tenant = await get_tenant(db, tenant_id=tenant_id)
    if tenant is None:
        raise TenantAccessError("Bog'cha topilmadi")

    await set_tenant_status(db, tenant=tenant, status=status)
    await create_audit_log(
        db,
        tenant_id=tenant_id,
        actor_user_id=actor_user_id,
        action="tenant.update_status",
        entity_type="tenant",
        entity_id=tenant_id,
        details={"status": status},
    )
    await db.commit()
    return tenant


async def update_tenant_info(
    db: AsyncSession, *, tenant_id: uuid.UUID, payload: TenantUpdateRequest, actor_user_id: uuid.UUID
) -> Tenant:
    tenant = await get_tenant(db, tenant_id=tenant_id)
    if tenant is None:
        raise TenantAccessError("Bog'cha topilmadi")

    fields = payload.model_dump(exclude_unset=True)
    if not fields:
        return tenant

    await update_tenant(db, tenant=tenant, **fields)
    await create_audit_log(
        db,
        tenant_id=tenant_id,
        actor_user_id=actor_user_id,
        action="tenant.update_info",
        entity_type="tenant",
        entity_id=tenant_id,
        details=fields,
    )
    await db.commit()
    return tenant


async def delete_tenant(db: AsyncSession, *, tenant_id: uuid.UUID) -> None:
    tenant = await get_tenant(db, tenant_id=tenant_id)
    if tenant is None:
        raise TenantAccessError("Bog'cha topilmadi")

    await delete_tenant_cascade(db, tenant_id=tenant_id)
    await delete_tenant_row(db, tenant=tenant)
    await db.commit()


async def _get_tenant_admin(db: AsyncSession, *, tenant_id: uuid.UUID, admin_id: uuid.UUID) -> User:
    admin = await get_by_id(db, admin_id)
    if admin is None or admin.tenant_id != tenant_id or admin.role != Role.TENANT_ADMIN.value:
        raise TenantAccessError("Admin topilmadi")
    return admin


async def update_tenant_admin(
    db: AsyncSession,
    *,
    tenant_id: uuid.UUID,
    admin_id: uuid.UUID,
    payload: TenantAdminUpdateRequest,
    actor_user_id: uuid.UUID,
) -> User:
    admin = await _get_tenant_admin(db, tenant_id=tenant_id, admin_id=admin_id)

    fields = payload.model_dump(exclude_unset=True)
    if "email" in fields and fields["email"] != admin.email:
        existing = await get_by_email(db, fields["email"])
        if existing is not None and existing.id != admin.id:
            raise TenantAdminCreateError("Bu email allaqachon ro'yxatdan o'tgan")

    if fields:
        await update_user(db, user=admin, **fields)
        await create_audit_log(
            db,
            tenant_id=tenant_id,
            actor_user_id=actor_user_id,
            action="tenant.update_admin",
            entity_type="user",
            entity_id=admin_id,
            details=fields,
        )
        await db.commit()
    return admin


async def remove_tenant_admin(
    db: AsyncSession, *, tenant_id: uuid.UUID, admin_id: uuid.UUID, actor_user_id: uuid.UUID
) -> None:
    admin = await _get_tenant_admin(db, tenant_id=tenant_id, admin_id=admin_id)
    try:
        await create_audit_log(
            db,
            tenant_id=tenant_id,
            actor_user_id=actor_user_id,
            action="tenant.remove_admin",
            entity_type="user",
            entity_id=admin_id,
            details={"first_name": admin.first_name, "last_name": admin.last_name},
        )
        await delete_user_row(db, user=admin)
        await db.commit()
    except IntegrityError as exc:
        await db.rollback()
        raise TenantUpdateError(
            "Bu adminni o'chirib bo'lmaydi, chunki unga tegishli yozuvlar mavjud (masalan, yuborilgan xabarlar)"
        ) from exc


def _current_month_ms_range() -> tuple[int, int, str]:
    now = datetime.now(timezone.utc)
    start = datetime.combine(now.date().replace(day=1), time.min, tzinfo=timezone.utc)
    last_day = monthrange(now.year, now.month)[1]
    end = datetime.combine(now.date().replace(day=last_day), time.max, tzinfo=timezone.utc)
    return int(start.timestamp() * 1000), int(end.timestamp() * 1000), f"{now.year:04d}-{now.month:02d}"


async def get_platform_summary(db: AsyncSession) -> PlatformSummaryOut:
    status_counts = await count_tenants_by_status(db)
    total_children = await count_all_children(db)
    total_staff = await count_all_users_by_role(db, roles=STAFF_ROLES)
    total_parents = await count_all_users_by_role(db, roles=(Role.PARENT.value,))
    ms_from, ms_to, month = _current_month_ms_range()
    monthly_revenue = await sum_platform_revenue(db, ms_from=ms_from, ms_to=ms_to)

    active_tenants = status_counts.get("active", 0)
    suspended_tenants = status_counts.get("suspended", 0)
    total_tenants = sum(status_counts.values())

    return PlatformSummaryOut(
        total_tenants=total_tenants,
        active_tenants=active_tenants,
        suspended_tenants=suspended_tenants,
        total_children=total_children,
        total_staff=total_staff,
        total_parents=total_parents,
        month=month,
        monthly_revenue=str(monthly_revenue),
    )
