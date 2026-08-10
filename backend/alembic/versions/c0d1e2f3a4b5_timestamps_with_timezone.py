"""Vaqt ustunlari mintaqa bilan saqlansin

Ilova hamma vaqtni besh soat orqada ko'rsatardi: 14:55 da 09:55.

Sabab ikki tomonda edi. Postgres UTC'da yuradi va `now()` mintaqasiz ustunga
yozilganda UTC soati saqlanardi. Keyin API uni `"2026-08-10T09:55:00"` deb —
mintaqasiz — yuborardi, brauzer esa mintaqasiz qiymatni MAHALLIY vaqt deb
o'qiydi va o'girmasdan chiqaraverardi.

Saqlangan qiymatlarning o'zi to'g'ri, faqat qaysi mintaqada ekani yozilmagan.
Shuning uchun `AT TIME ZONE 'UTC'` — bu qayta hisoblash emas, mavjud soatga
"bu UTC edi" degan belgini qo'yish. Bundan keyin API `+00:00` bilan yuboradi
va brauzer o'zi Toshkent vaqtiga o'giradi.

Revision ID: c0d1e2f3a4b5
Revises: b9c0d1e2f3a4
"""

import sqlalchemy as sa
from alembic import op

revision = "c0d1e2f3a4b5"
down_revision = "b9c0d1e2f3a4"
branch_labels = None
depends_on = None

# (jadval, ustun) — bazadagi BARCHA `timestamp` ustunlari. Bittasi tushib
# qolsa, ilovaning bir joyi besh soat orqada qolaverardi.
COLUMNS = [
    ("attendance", "created_at"),
    ("audit_logs", "created_at"),
    ("children", "created_at"),
    ("health_checks", "created_at"),
    ("invoice_reminders", "sent_at"),
    ("invoices", "created_at"),
    ("messages", "sent_at"),
    ("nodavlat_visits", "fetched_at"),
    ("payments", "created_at"),
    ("tenants", "created_at"),
    ("users", "created_at"),
]


def upgrade() -> None:
    for table, column in COLUMNS:
        op.alter_column(
            table,
            column,
            type_=sa.DateTime(timezone=True),
            existing_type=sa.DateTime(),
            postgresql_using=f"{column} AT TIME ZONE 'UTC'",
        )


def downgrade() -> None:
    for table, column in COLUMNS:
        op.alter_column(
            table,
            column,
            type_=sa.DateTime(),
            existing_type=sa.DateTime(timezone=True),
            postgresql_using=f"{column} AT TIME ZONE 'UTC'",
        )
