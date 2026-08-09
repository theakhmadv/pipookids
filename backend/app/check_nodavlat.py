"""Davlat tizimi bilan bog'lanishni tekshirish uchun CLI skript.

Bazaga hech narsa yozmaydi va davlat tizimiga ham hech narsa yozmaydi —
faqat kiradi, bir kunlik davomatni o'qiydi va nima kelganini ko'rsatadi.
Sozlamani birinchi marta to'ldirgandan keyin shuni ishga tushiring: login,
`mtt` raqami va javob shakli joyidami — hammasi shu yerda ko'rinadi.

Login va parol `backend/.env` dan olinadi (NODAVLAT_USERNAME,
NODAVLAT_PASSWORD) — buyruq qatoriga yozilmaydi, aks holda ular serverning
jarayonlar ro'yxatida (`ps aux`) ko'rinib qolardi.

Ishga tushirish:
    docker compose exec backend python -m app.check_nodavlat --date 2026-08-07

`NODAVLAT_PASSWORD` bo'sh bo'lsa parol **stdin** dan o'qiladi. Bu ataylab:
sozlamani birinchi marta tekshirayotganda parolni diskka yozmasdan sinab
ko'rish mumkin bo'lsin — ishlashiga ishonch hosil qilgandan keyin `.env` ga
yoziladi.

    printf '%s\\n' 'parol' | docker compose exec -T backend \\
        python -m app.check_nodavlat --date 2026-08-07
"""

import argparse
import asyncio
import sys
from collections import Counter
from datetime import date, datetime

from app.core.config import settings
from app.modules.nodavlat.client import PRESENT, NodavlatError, fetch_day


def _mask(pinfl: str | None, *, show: bool) -> str:
    if not pinfl:
        return "— PINFL yo'q —"
    return pinfl if show else f"{'*' * 10}{pinfl[-4:]}"


async def main() -> int:
    parser = argparse.ArgumentParser(description="Davlat tizimidan davomatni sinov uchun o'qish")
    parser.add_argument(
        "--date",
        type=lambda value: datetime.strptime(value, "%Y-%m-%d").date(),
        default=date.today(),
        help="Qaysi kun (YYYY-MM-DD). Standart — bugun.",
    )
    parser.add_argument(
        "--show-pinfl",
        action="store_true",
        help="PINFL'ni to'liq ko'rsatish. Standart holatda oxirgi 4 raqamdan boshqasi yashiriladi.",
    )
    parser.add_argument("--limit", type=int, default=10, help="Nechta qator ko'rsatilsin")
    args = parser.parse_args()

    if not settings.nodavlat_password:
        # Parol faylda yo'q — stdin dan kutamiz. Terminal bo'sh turib qolmasligi
        # uchun nima kutilayotgani aytiladi.
        if sys.stdin.isatty():
            print("NODAVLAT_PASSWORD bo'sh. Parolni stdin orqali bering:")
            print("  printf '%s\\n' 'parol' | docker compose exec -T backend \\")
            print("      python -m app.check_nodavlat --date YYYY-MM-DD")
            return 1
        settings.nodavlat_password = sys.stdin.readline().strip()

    if not settings.nodavlat_enabled:
        print("Sozlanmagan: backend/.env da NODAVLAT_USERNAME, NODAVLAT_PASSWORD va")
        print("NODAVLAT_MTT_ID ni to'ldiring.")
        return 1

    print(f"Server:  {settings.nodavlat_api_url}")
    print(f"Hisob:   {settings.nodavlat_username}")
    print(f"MTT:     {settings.nodavlat_mtt_id}")
    print(f"Sana:    {args.date}")
    print()

    try:
        visits = await fetch_day(args.date)
    except NodavlatError as exc:
        print(f"XATO: {exc}")
        return 1

    if not visits:
        print("Javob bo'sh — bu kunda yozuv yo'q.")
        return 0

    by_status = Counter(visit.status for visit in visits)
    without_pinfl = sum(1 for visit in visits if not visit.pinfl)
    dismissed = sum(1 for visit in visits if visit.dismissed_at is not None)

    print(f"Jami:        {len(visits)} ta bola")
    print(f"Kelgan:      {by_status.get(PRESENT, 0)}")
    print(f"Kelmagan:    {len(visits) - by_status.get(PRESENT, 0)}")
    print(f"PINFL'siz:   {without_pinfl}")
    print(f"Chiqarilgan: {dismissed}")
    print()

    print(f"Birinchi {min(args.limit, len(visits))} qator:")
    for visit in visits[: args.limit]:
        # Ustunlar tekis tursin: ro'yxat ko'z bilan o'qiladi va qiyshiq
        # qatorlarda "kelgan"ni "kelmagan"dan ajratish qiyinlashadi.
        mark = ("keldi" if visit.status == PRESENT else "yo'q").ljust(5)
        time = (visit.visit_time or "—").ljust(8)
        print(f"  {mark}  {time}  {_mask(visit.pinfl, show=args.show_pinfl)}  {visit.full_name}")

    if without_pinfl:
        print()
        print(f"DIQQAT: {without_pinfl} ta yozuvda PINFL yo'q — ularni solishtirib bo'lmaydi.")

    return 0


if __name__ == "__main__":
    raise SystemExit(asyncio.run(main()))
