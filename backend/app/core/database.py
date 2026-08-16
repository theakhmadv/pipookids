from collections.abc import AsyncGenerator

from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
from sqlalchemy.orm import DeclarativeBase

from app.core.config import settings

engine = create_async_engine(
    settings.database_url,
    echo=False,
    # Postgres qayta ishga tushganda yoki ulanish uzoq vaqt bo'sh turib uzilganda,
    # pool'dagi o'lik ulanish foydalanuvchiga 500 xato ko'rinishida yetib boradi.
    # pool_pre_ping har bir ulanishni berishdan oldin tekshiradi va o'liklarini
    # jimgina almashtiradi.
    pool_pre_ping=True,
    # Ulanishlar yarim soatdan ortiq yashamasin — oradagi NAT/firewall'lar uzoq
    # turgan TCP ulanishlarni ogohlantirmasdan uzib qo'yadi.
    pool_recycle=1800,
)
async_session_maker = async_sessionmaker(engine, expire_on_commit=False)


class Base(DeclarativeBase):
    pass


async def get_db() -> AsyncGenerator[AsyncSession, None]:
    async with async_session_maker() as session:
        yield session
