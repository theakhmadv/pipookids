"""Birinchi super-admin hisobini yaratish uchun CLI skript.

Ishga tushirish: docker compose exec backend python -m app.create_superadmin \
    --email admin@pipookids.uz --password kuchli-parol --first-name Ism --last-name Familiya
"""

import argparse
import asyncio

from app import models_registry  # noqa: F401
from app.core.database import async_session_maker
from app.core.roles import Role
from app.core.security import hash_password
from app.modules.users.repository import create_user, get_by_email


async def create_superadmin(*, email: str, password: str, first_name: str, last_name: str) -> None:
    async with async_session_maker() as db:
        if await get_by_email(db, email) is not None:
            print(f"Xato: {email} allaqachon ro'yxatdan o'tgan")
            return

        await create_user(
            db,
            tenant_id=None,
            role=Role.SUPER_ADMIN.value,
            first_name=first_name,
            last_name=last_name,
            email=email,
            password_hash=hash_password(password),
        )
        await db.commit()
        print(f"Super-admin yaratildi: {email}")


def main() -> None:
    parser = argparse.ArgumentParser(description="Super-admin hisobini yaratish")
    parser.add_argument("--email", required=True)
    parser.add_argument("--password", required=True)
    parser.add_argument("--first-name", default="")
    parser.add_argument("--last-name", default="")
    args = parser.parse_args()

    asyncio.run(
        create_superadmin(
            email=args.email, password=args.password, first_name=args.first_name, last_name=args.last_name
        )
    )


if __name__ == "__main__":
    main()
