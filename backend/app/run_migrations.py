"""Konteyner ishga tushganda migratsiyalarni avtomatik qo'llash uchun skript.

Bir nechta konteyner (backend, bot) bir vaqtda ishga tushganda bir-birining
ustidan yugurmasligi uchun Postgres advisory lock ishlatiladi.
"""

import time

from alembic import command
from alembic.config import Config
from sqlalchemy import create_engine, text
from sqlalchemy.exc import OperationalError

from app.core.config import settings

ADVISORY_LOCK_ID = 727271
CONNECT_RETRIES = 30
CONNECT_RETRY_DELAY_SECONDS = 2


def _wait_for_database(engine) -> None:
    for attempt in range(1, CONNECT_RETRIES + 1):
        try:
            with engine.connect():
                return
        except OperationalError:
            if attempt == CONNECT_RETRIES:
                raise
            time.sleep(CONNECT_RETRY_DELAY_SECONDS)


def main() -> None:
    engine = create_engine(settings.sync_database_url)
    _wait_for_database(engine)

    with engine.connect() as conn:
        conn.execute(text("SELECT pg_advisory_lock(:lock_id)"), {"lock_id": ADVISORY_LOCK_ID})
        try:
            cfg = Config("alembic.ini")
            command.upgrade(cfg, "head")
        finally:
            conn.execute(text("SELECT pg_advisory_unlock(:lock_id)"), {"lock_id": ADVISORY_LOCK_ID})

    engine.dispose()


if __name__ == "__main__":
    main()
