import uuid
from decimal import Decimal

import psycopg2
import pytest
import pytest_asyncio
from fastapi import BackgroundTasks
from psycopg2 import errors as pg_errors
from sqlalchemy import text as sa_text
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from app import models_registry  # noqa: F401  (barcha modellarni ro'yxatga oladi)
from app.core.database import Base
from app.core.dates import today
from app.core.redis import redis_client
from app.core.security import hash_password
from app.modules.children.models import Child, Group
from app.modules.tenants.models import Tenant
from app.modules.users.models import User

TEST_DB_NAME = "pipookids_test"
MAINTENANCE_DATABASE_URL = "postgresql://pipookids:pipookids@postgres:5432/pipookids"
TEST_DATABASE_URL = f"postgresql+asyncpg://pipookids:pipookids@postgres:5432/{TEST_DB_NAME}"


def _ensure_test_database_exists() -> None:
    conn = psycopg2.connect(MAINTENANCE_DATABASE_URL)
    conn.autocommit = True
    try:
        with conn.cursor() as cur:
            try:
                cur.execute(f"CREATE DATABASE {TEST_DB_NAME}")
            except pg_errors.DuplicateDatabase:
                pass
    finally:
        conn.close()


def _reset_schema() -> None:
    """Testlar sxemasini alembic migratsiyalari orqali quradi.

    Ilgari bu yerda Base.metadata.create_all() ishlatilardi — bu esa migratsiyalarni
    umuman test qilmasdan chetlab o'tardi: buzuq yoki tushib qolgan migratsiya CI'dan
    bemalol o'tib, faqat production'da ma'lum bo'lardi. Endi testlar aynan
    production'dagi sxema ustida ishlaydi.
    """
    from alembic import command
    from alembic.config import Config
    from sqlalchemy import create_engine

    sync_url = f"postgresql+psycopg2://pipookids:pipookids@postgres:5432/{TEST_DB_NAME}"

    sync_engine = create_engine(sync_url)
    Base.metadata.drop_all(sync_engine)
    with sync_engine.connect() as conn:
        conn.execute(sa_text("DROP TABLE IF EXISTS alembic_version"))
        conn.commit()
    sync_engine.dispose()

    cfg = Config("alembic.ini")
    cfg.set_main_option("sqlalchemy.url", sync_url)
    command.upgrade(cfg, "head")


# Modul import qilinganda bir marta bajariladi — sinxron, event loop'ga bog'liq emas.
_ensure_test_database_exists()
_reset_schema()


@pytest_asyncio.fixture(autouse=True)
async def _reset_redis_connection():
    # redis_client global singleton bo'lgani uchun, har bir test o'z event loop'ida
    # ishlashi uchun ulanish poolini majburan qayta ochamiz (aks holda "attached to a
    # different loop" xatosi chiqadi), va testlar orasida limit/OTP holati sizib
    # o'tmasligi uchun ma'lum bo'lgan barcha prefikslarni tozalaymiz.
    prefixes = [
        "attempts:", "lockout:", "requests:", "otp:", "login_otp:",
        "password_reset:", "message_send:", "auth:", "bot:",
    ]

    async def _sweep() -> None:
        for prefix in prefixes:
            keys = await redis_client.keys(f"{prefix}*")
            if keys:
                await redis_client.delete(*keys)

    await redis_client.connection_pool.disconnect()
    yield
    await _sweep()
    await redis_client.connection_pool.disconnect()


@pytest_asyncio.fixture
async def engine():
    test_engine = create_async_engine(TEST_DATABASE_URL)
    yield test_engine
    await test_engine.dispose()


@pytest_asyncio.fixture
async def db(engine):
    session_maker = async_sessionmaker(engine, expire_on_commit=False)
    async with session_maker() as session:
        yield session

    async with engine.begin() as conn:
        for table in reversed(Base.metadata.sorted_tables):
            await conn.execute(table.delete())


@pytest_asyncio.fixture
async def tenant(db):
    t = Tenant(name="Test bog'cha")
    db.add(t)
    await db.commit()
    return t


@pytest_asyncio.fixture
async def group(db, tenant):
    g = Group(tenant_id=tenant.id, name="Test guruh")
    db.add(g)
    await db.commit()
    return g


@pytest_asyncio.fixture
async def child(db, tenant, group):
    c = Child(tenant_id=tenant.id, group_id=group.id, first_name="Test", last_name="Bola")
    db.add(c)
    await db.commit()
    return c


async def make_user(db, *, tenant_id: uuid.UUID, role: str, **overrides) -> User:
    defaults = dict(
        tenant_id=tenant_id,
        role=role,
        first_name="Test",
        last_name=role.capitalize(),
    )
    defaults.update(overrides)
    user = User(**defaults)
    db.add(user)
    await db.commit()
    return user


@pytest_asyncio.fixture
async def admin_user(db, tenant):
    return await make_user(
        db,
        tenant_id=tenant.id,
        role="tenant_admin",
        email="admin@test.uz",
        password_hash=hash_password("Testpass123"),
    )


@pytest_asyncio.fixture
async def teacher_user(db, tenant, group):
    user = await make_user(db, tenant_id=tenant.id, role="teacher", phone=f"99890{uuid.uuid4().int % 10**7:07d}")
    user.group_id = group.id
    await db.commit()
    return user


@pytest_asyncio.fixture
async def nurse_user(db, tenant):
    # Guruhsiz — hamshira butun bog'chani ko'radi.
    return await make_user(db, tenant_id=tenant.id, role="nurse", phone=f"99893{uuid.uuid4().int % 10**7:07d}")


@pytest_asyncio.fixture
async def parent_user(db, tenant, child):
    from app.modules.children.repository import link_parent

    user = await make_user(db, tenant_id=tenant.id, role="parent", phone=f"99891{uuid.uuid4().int % 10**7:07d}")
    await link_parent(db, parent_id=user.id, child_id=child.id, relation="mother")
    await db.commit()
    return user


@pytest.fixture
def background_tasks() -> BackgroundTasks:
    return BackgroundTasks()


def amount(value: str) -> Decimal:
    return Decimal(value)


# Testlar ham ilova bilan bir xil kunni ko'rishi kerak — aks holda
# "faqat bugungi kun" qoidasi UTC yarim tunida testlarda buzilardi.
TODAY = today()
