"""O'tgan kunlarning davomatini davlat tizimidan olib, bazaga yozadi.

Kunlik sinxronlash faqat bugungi kunni oladi va u har kecha ishlaydi — ya'ni
integratsiya yoqilgunga qadar bo'lgan kunlar bo'sh qoladi. Bu skript o'sha
bo'shliqni to'ldiradi: berilgan oraliqdagi har bir kunni birma-bir so'raydi.

Bir marta ishlatiladigan vosita. Kundalik ish uchun emas — davlat tizimiga
kun oralig'ida o'nlab so'rov yuboradi, shuning uchun kunlar orasida kutiladi.

Ishga tushirish:
    docker compose exec backend python -m app.backfill_nodavlat \\
        --from 2026-08-01 --to 2026-08-10

`NODAVLAT_PASSWORD` bo'sh bo'lsa parol stdin dan o'qiladi:

    printf '%s\\n' 'parol' | docker compose exec -T backend \\
        python -m app.backfill_nodavlat --from 2026-08-01 --to 2026-08-10
"""

import argparse
import asyncio
import sys
from datetime import date, datetime, timedelta

from app import models_registry  # noqa: F401  (barcha modellarni ro'yxatga oladi)
from app.core.config import settings
from app.core.database import async_session_maker
from app.modules.nodavlat.client import NodavlatError
from app.modules.nodavlat.service import sync_day
from app.modules.tenants.repository import list_tenants

# Kunlar orasidagi tanaffus. Bir kun uchun davlat tizimiga bir necha so'rov
# ketadi; o'n kunni ketma-ket, tanaffussiz so'rash o'sha serverga keraksiz
# to'lqin bo'lardi. Skript bir marta ishlaydi, shoshiladigan joyi yo'q.
_DELAY_BETWEEN_DAYS_SECONDS = 3


def _parse_day(value: str) -> date:
    return datetime.strptime(value, "%Y-%m-%d").date()


def _days(start: date, end: date) -> list[date]:
    return [start + timedelta(days=offset) for offset in range((end - start).days + 1)]


async def main() -> int:
    parser = argparse.ArgumentParser(
        description="O'tgan kunlarning davomatini davlat tizimidan olib bazaga yozadi"
    )
    parser.add_argument("--from", dest="start", type=_parse_day, required=True, help="YYYY-MM-DD")
    parser.add_argument(
        "--to",
        dest="end",
        type=_parse_day,
        default=date.today(),
        help="YYYY-MM-DD. Standart — bugun.",
    )
    args = parser.parse_args()

    if args.start > args.end:
        print("Xato: boshlanish sanasi tugash sanasidan keyin.")
        return 1

    if not settings.nodavlat_password and not sys.stdin.isatty():
        settings.nodavlat_password = sys.stdin.readline().strip()

    if not settings.nodavlat_enabled:
        print("Sozlanmagan: NODAVLAT_USERNAME, NODAVLAT_PASSWORD va NODAVLAT_MTT_ID kerak.")
        return 1

    async with async_session_maker() as db:
        tenants = await list_tenants(db)
        # Hisob `.env` da va u BITTA bog'chaga tegishli. Serverda bir nechta
        # bo'lsa, qaysi biriga yozishni tanlash — bir bog'chaning davomatini
        # boshqasining ustiga yozish xavfi.
        if len(tenants) != 1:
            print(f"Xato: serverda {len(tenants)} ta bog'cha bor, hisob esa bitta.")
            return 1
        tenant = tenants[0]

        days = _days(args.start, args.end)
        print(f"Bog'cha: {tenant.name}")
        print(f"Oraliq:  {args.start} … {args.end}  ({len(days)} kun)")
        print()

        failed: list[date] = []
        for index, day in enumerate(days):
            try:
                result = await sync_day(db, tenant_id=tenant.id, on_date=day)
            except NodavlatError as exc:
                # Bitta kun sinsa qolganlari davom etadi: oraliqning yarmini
                # olish, hech narsa olmaslikdan yaxshiroq. Singanlari oxirida
                # sanab beriladi.
                print(f"  {day}  XATO: {exc}")
                failed.append(day)
            else:
                print(f"  {day}  {result.fetched} ta yozuv")

            if index < len(days) - 1:
                await asyncio.sleep(_DELAY_BETWEEN_DAYS_SECONDS)

    print()
    if failed:
        print(f"{len(failed)} kun olinmadi: {', '.join(str(d) for d in failed)}")
        print("Shu kunlar uchun skriptni qaytadan ishga tushiring.")
        return 1

    print(f"Tayyor — {len(days)} kun bazaga yozildi.")
    return 0


if __name__ == "__main__":
    raise SystemExit(asyncio.run(main()))
