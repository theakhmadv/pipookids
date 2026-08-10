"""Davlat tizimidagi guruh nomi

Farqlar ro'yxatida "u yerda qaysi guruhda, bizda qaysi guruhda" degan savol
tug'iladi va bolaning guruhi ikki tizimda boshqacha bo'lishi mumkin. Guruh
raqami saqlanardi, nomi esa yo'q edi.

Ustun NULL bo'lishi mumkin: bundan oldin olingan nusxalarda nom yo'q va
ularni faqat shu ustun uchun qaytadan so'rashning ma'nosi yo'q.

Revision ID: b9c0d1e2f3a4
Revises: a8b9c0d1e2f3
"""

import sqlalchemy as sa
from alembic import op

revision = "b9c0d1e2f3a4"
down_revision = "a8b9c0d1e2f3"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column(
        "nodavlat_visits",
        sa.Column("external_group_name", sa.String(length=255), nullable=True),
    )


def downgrade() -> None:
    op.drop_column("nodavlat_visits", "external_group_name")
