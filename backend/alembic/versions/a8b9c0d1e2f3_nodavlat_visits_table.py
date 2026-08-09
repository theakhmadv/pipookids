"""Davlat tizimidagi davomatning nusxasi uchun jadval

Bizning `attendance` jadvalimizga tegilmaydi — bu alohida, faqat o'qib
olingan nusxa. Ikkisi alohida turadi, chunki ular alohida haqiqat:
bizniki tarbiyachi ko'rgani, ulariniki skaner o'qigani.

Revision ID: a8b9c0d1e2f3
Revises: f6a7b8c9d0e1
"""

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects.postgresql import UUID

revision = "a8b9c0d1e2f3"
down_revision = "f6a7b8c9d0e1"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "nodavlat_visits",
        sa.Column("id", UUID(as_uuid=True), primary_key=True),
        sa.Column("tenant_id", UUID(as_uuid=True), sa.ForeignKey("tenants.id"), nullable=False),
        sa.Column("date", sa.Date(), nullable=False),
        # Davlat tizimidagi raqamlar o'n xonali — Integer sig'maydi.
        sa.Column("external_child_id", sa.BigInteger(), nullable=False),
        sa.Column("external_group_id", sa.BigInteger(), nullable=False),
        sa.Column("pinfl", sa.String(length=14), nullable=True),
        sa.Column("full_name", sa.String(length=255), nullable=False),
        sa.Column("status", sa.String(length=20), nullable=False),
        sa.Column("visit_time", sa.String(length=8), nullable=True),
        sa.Column("spoofing", sa.Boolean(), nullable=False, server_default="false"),
        sa.Column("spoofed", sa.Boolean(), nullable=False, server_default="false"),
        sa.Column("dismissed_at", sa.Date(), nullable=True),
        sa.Column("fetched_at", sa.DateTime(), server_default=sa.func.now(), nullable=False),
        sa.UniqueConstraint(
            "tenant_id", "date", "external_child_id", name="uq_nodavlat_visit_child_date"
        ),
    )
    # Solishtirish har doim "shu bog'cha, shu kun" dan boshlanadi. Yuqoridagi
    # cheklov bunga yaramaydi — u uchinchi ustunni ham talab qiladi.
    op.create_index("ix_nodavlat_visits_tenant_date", "nodavlat_visits", ["tenant_id", "date"])
    op.create_index("ix_nodavlat_visits_pinfl", "nodavlat_visits", ["pinfl"])


def downgrade() -> None:
    op.drop_index("ix_nodavlat_visits_pinfl", table_name="nodavlat_visits")
    op.drop_index("ix_nodavlat_visits_tenant_date", table_name="nodavlat_visits")
    op.drop_table("nodavlat_visits")
