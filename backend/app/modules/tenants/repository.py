import uuid
from collections.abc import Sequence
from decimal import Decimal

from sqlalchemy import delete, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.roles import Role

# "Xodim" deganda bog'chada ishlaydigan hamma tushuniladi.
#
# Ilgari bu yerda faqat tarbiyachi sanalardi va hamshira roli qo'shilgach,
# u hech qayerda ko'rinmay qoldi: 5 tarbiyachi va 1 hamshirasi bor bog'cha
# ro'yxatda ham, o'z kartochkasida ham "5 xodim" deb turardi.
STAFF_ROLES = (Role.TEACHER.value, Role.NURSE.value)
from app.modules.attendance.models import Attendance
from app.modules.audit.models import AuditLog
from app.modules.children.models import Child, Group, ParentChild
from app.modules.invoices.models import Invoice, InvoiceReminder, Payment
from app.modules.messages.models import Message
from app.modules.tenants.models import Tenant
from app.modules.users.models import User


async def create_tenant(
    db: AsyncSession,
    *,
    name: str,
    inn: str | None = None,
    license_number: str | None = None,
    address: str | None = None,
    phone: str | None = None,
    plan: str = "trial",
) -> Tenant:
    tenant = Tenant(
        name=name,
        inn=inn,
        license_number=license_number,
        address=address,
        phone=phone,
        plan=plan,
    )
    db.add(tenant)
    await db.flush()
    return tenant


async def get_tenant(db: AsyncSession, *, tenant_id: uuid.UUID) -> Tenant | None:
    result = await db.execute(select(Tenant).where(Tenant.id == tenant_id))
    return result.scalar_one_or_none()


async def list_tenants(db: AsyncSession) -> list[Tenant]:
    result = await db.execute(select(Tenant).order_by(Tenant.name))
    return list(result.scalars().all())


async def set_tenant_status(db: AsyncSession, *, tenant: Tenant, status: str) -> Tenant:
    tenant.status = status
    await db.flush()
    return tenant


async def update_tenant(db: AsyncSession, *, tenant: Tenant, **fields) -> Tenant:
    for key, value in fields.items():
        setattr(tenant, key, value)
    await db.flush()
    return tenant


async def count_children_by_tenant(db: AsyncSession) -> dict[uuid.UUID, int]:
    result = await db.execute(select(Child.tenant_id, func.count(Child.id)).group_by(Child.tenant_id))
    return {row[0]: row[1] for row in result.all()}


async def count_staff_by_tenant(db: AsyncSession) -> dict[uuid.UUID, int]:
    result = await db.execute(
        select(User.tenant_id, func.count(User.id))
        .where(User.role.in_(STAFF_ROLES))
        .group_by(User.tenant_id)
    )
    return {row[0]: row[1] for row in result.all()}


async def count_children_for_tenant(db: AsyncSession, *, tenant_id: uuid.UUID) -> int:
    result = await db.execute(select(func.count(Child.id)).where(Child.tenant_id == tenant_id))
    return result.scalar_one()


async def count_users_for_tenant(db: AsyncSession, *, tenant_id: uuid.UUID, roles: Sequence[str]) -> int:
    result = await db.execute(
        select(func.count(User.id)).where(User.tenant_id == tenant_id, User.role.in_(roles))
    )
    return result.scalar_one()


async def count_tenants_by_status(db: AsyncSession) -> dict[str, int]:
    result = await db.execute(select(Tenant.status, func.count(Tenant.id)).group_by(Tenant.status))
    return {row[0]: row[1] for row in result.all()}


async def count_all_children(db: AsyncSession) -> int:
    result = await db.execute(select(func.count(Child.id)))
    return result.scalar_one()


async def count_all_users_by_role(db: AsyncSession, *, roles: Sequence[str]) -> int:
    result = await db.execute(select(func.count(User.id)).where(User.role.in_(roles)))
    return result.scalar_one()


async def sum_platform_revenue(db: AsyncSession, *, ms_from: int, ms_to: int) -> Decimal:
    result = await db.execute(
        # Haqiqatda tushgan pul — invoyslarning qiymati emas. Bo'lib to'langan
        # invoysdan faqat to'langan qismi hisobga kiradi.
        select(func.sum(Payment.amount)).where(
            Payment.status == "paid",
            Payment.perform_time_ms >= ms_from,
            Payment.perform_time_ms < ms_to,
        )
    )
    return result.scalar_one() or Decimal("0")


async def delete_tenant_cascade(db: AsyncSession, *, tenant_id: uuid.UUID) -> None:
    """Bog'chaga tegishli barcha yozuvlarni FK tartibida o'chiradi (tenant qatoridan tashqari)."""
    child_ids = select(Child.id).where(Child.tenant_id == tenant_id).scalar_subquery()
    invoice_ids = select(Invoice.id).where(Invoice.tenant_id == tenant_id).scalar_subquery()

    await db.execute(delete(InvoiceReminder).where(InvoiceReminder.invoice_id.in_(invoice_ids)))
    await db.execute(delete(Payment).where(Payment.invoice_id.in_(invoice_ids)))
    await db.execute(delete(Invoice).where(Invoice.tenant_id == tenant_id))
    await db.execute(delete(Attendance).where(Attendance.child_id.in_(child_ids)))
    await db.execute(delete(Message).where(Message.tenant_id == tenant_id))
    await db.execute(delete(ParentChild).where(ParentChild.child_id.in_(child_ids)))
    await db.execute(delete(Child).where(Child.tenant_id == tenant_id))
    await db.execute(delete(AuditLog).where(AuditLog.tenant_id == tenant_id))
    # Tarbiyachi guruhga ishora qiladi (`users.group_id`), shuning uchun
    # foydalanuvchilar guruhlardan OLDIN o'chadi. Ilgari bog'lanish teskari
    # tomonda edi va tartib ham teskari edi.
    await db.execute(delete(User).where(User.tenant_id == tenant_id))
    await db.execute(delete(Group).where(Group.tenant_id == tenant_id))
    await db.flush()


async def delete_tenant_row(db: AsyncSession, *, tenant: Tenant) -> None:
    await db.delete(tenant)
    await db.flush()
