"""Bog'cha yozuvini va uning birinchi adminini yaratish uchun CLI skript.

`deploy/new-customer.sh` shu skriptni chaqiradi. Ilgari u yerda
`create_superadmin` ishlatilardi va mijozga `tenant_id` siz **super-admin**
hisobi topshirilardi. Bunday hisob kundalik ishning hech biriga kira olmaydi:
guruh, bola, xodim, invoys, davomat, xabar — hammasi 403. Ya'ni avtomatik
o'rnatishdan keyin bog'chada ishlaydigan hisob umuman qolmasdi, hujjat esa
"admin kirsin, guruh yaratsin" deb yozardi.

Endi mijoz `tenant_admin` oladi — bog'chaning butun ishi shu rol ostida.

Parol **stdin orqali** o'qiladi, `--password` argumenti bilan emas: argument
serverning jarayonlar ro'yxatida (`ps aux`) ko'rinib qolardi.

Ishga tushirish:
    printf '%s\\n' 'Parol123' | docker compose exec -T backend \\
        python -m app.create_tenant_admin \\
            --tenant-name "Quyoshcha" --email admin@quyoshcha.uz \\
            --first-name Admin --last-name Quyoshcha
"""

import argparse
import asyncio
import sys
from dataclasses import dataclass

from sqlalchemy.ext.asyncio import AsyncSession

from app import models_registry  # noqa: F401
from app.core.database import async_session_maker
from app.core.roles import Role
from app.core.security import hash_password
from app.modules.tenants.models import Tenant
from app.modules.tenants.repository import create_tenant, list_tenants
from app.modules.users.models import User
from app.modules.users.repository import create_user, get_by_email


@dataclass
class BootstrapResult:
    """Nima yaratilgani — o'rnatish qayta ishga tushirilganda skript nimaga
    tegmaganini aniq aytishi uchun."""

    tenant: Tenant
    admin: User
    tenant_created: bool
    admin_created: bool


async def bootstrap_tenant_admin(
    db: AsyncSession,
    *,
    tenant_name: str,
    email: str,
    password: str,
    first_name: str,
    last_name: str,
    inn: str | None = None,
    license_number: str | None = None,
    address: str | None = None,
    phone: str | None = None,
) -> BootstrapResult:
    """Bog'cha va uning adminini yaratadi. Qayta chaqirilsa dublikat yasamaydi.

    O'rnatish skripti tarmoq uzilishi yoki SSL xatosi tufayli qayta ishga
    tushirilishi mumkin — shuning uchun mavjud bog'cha nom bo'yicha, mavjud
    admin esa email bo'yicha topilib, qaytadan ishlatiladi.
    """
    existing_tenants = await list_tenants(db)
    tenant = next((t for t in existing_tenants if t.name == tenant_name), None)
    tenant_created = tenant is None
    if tenant is None:
        tenant = await create_tenant(
            db,
            name=tenant_name,
            inn=inn or None,
            license_number=license_number or None,
            address=address or None,
            phone=phone or None,
        )

    admin = await get_by_email(db, email)
    admin_created = admin is None
    if admin is None:
        admin = await create_user(
            db,
            tenant_id=tenant.id,
            role=Role.TENANT_ADMIN.value,
            first_name=first_name,
            last_name=last_name,
            email=email,
            password_hash=hash_password(password),
        )

    await db.commit()
    return BootstrapResult(
        tenant=tenant, admin=admin, tenant_created=tenant_created, admin_created=admin_created
    )


def _read_password() -> str:
    password = sys.stdin.readline().strip()
    if not password:
        raise SystemExit("Xato: parol stdin orqali berilmadi")
    return password


async def _run(args: argparse.Namespace, password: str) -> None:
    async with async_session_maker() as db:
        result = await bootstrap_tenant_admin(
            db,
            tenant_name=args.tenant_name,
            email=args.email,
            password=password,
            first_name=args.first_name,
            last_name=args.last_name,
            inn=args.inn,
            license_number=args.license_number,
            address=args.address,
            phone=args.phone,
        )

    print(
        f"Bog'cha: {result.tenant.name} "
        f"({'yaratildi' if result.tenant_created else 'allaqachon mavjud edi'})"
    )
    if result.admin_created:
        print(f"Admin yaratildi: {result.admin.email} (rol: tenant_admin)")
    elif result.admin.tenant_id != result.tenant.id:
        # Bu email boshqa bog'chaga yoki super-adminga tegishli. Jimgina
        # "hammasi joyida" deb o'tib ketilsa, mijozga ishlamaydigan hisob
        # topshirilardi — aynan shu xatoni tuzatyapmiz.
        print(
            f"⚠️  {result.admin.email} allaqachon mavjud, lekin bu bog'chaga tegishli emas "
            f"(rol: {result.admin.role}). Boshqa email tanlang yoki hisobni qo'lda tuzating."
        )
    else:
        print(f"Admin allaqachon mavjud edi: {result.admin.email} — parol o'zgartirilmadi")


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Bog'cha va uning birinchi adminini yaratish (parol stdin orqali)"
    )
    parser.add_argument("--tenant-name", required=True)
    parser.add_argument("--email", required=True)
    parser.add_argument("--first-name", default="")
    parser.add_argument("--last-name", default="")
    parser.add_argument("--inn", default=None)
    parser.add_argument("--license-number", default=None)
    parser.add_argument("--address", default=None)
    parser.add_argument("--phone", default=None)
    args = parser.parse_args()

    asyncio.run(_run(args, _read_password()))


if __name__ == "__main__":
    main()
