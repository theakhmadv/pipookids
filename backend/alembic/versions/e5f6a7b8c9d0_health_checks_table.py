"""Hamshiraning ertalabki ko'rigi uchun jadval

Bir bola, bir kun, bir yozuv — davomatdagi kabi. Ikkala holat ustuni ham
NULL bo'lishi mumkin: hamshira ro'yxatni ustunma-ustun to'ldiradi va NULL
"hali tekshirilmagan" degani.

Revision ID: e5f6a7b8c9d0
Revises: d1e2f3a4b5c6
"""

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects.postgresql import UUID

revision = "e5f6a7b8c9d0"
down_revision = "d1e2f3a4b5c6"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "health_checks",
        sa.Column("id", UUID(as_uuid=True), primary_key=True),
        sa.Column("child_id", UUID(as_uuid=True), sa.ForeignKey("children.id"), nullable=False),
        sa.Column("date", sa.Date(), nullable=False),
        sa.Column("skin_status", sa.String(length=20), nullable=True),
        sa.Column("temperature_status", sa.String(length=20), nullable=True),
        sa.Column("comment", sa.Text(), nullable=True),
        sa.Column("marked_by", UUID(as_uuid=True), sa.ForeignKey("users.id"), nullable=False),
        sa.Column("created_at", sa.DateTime(), server_default=sa.func.now(), nullable=False),
        sa.UniqueConstraint("child_id", "date", name="uq_health_check_child_date"),
    )
    op.create_index("ix_health_checks_child_id", "health_checks", ["child_id"])
    # Kunlik ro'yxat butun bog'cha bo'yicha sana bilan so'raladi — yuqoridagi
    # (child_id, date) cheklovi bunga yaramaydi, chunki child_id birinchi ustun.
    op.create_index("ix_health_checks_date", "health_checks", ["date"])


def downgrade() -> None:
    op.drop_index("ix_health_checks_date", table_name="health_checks")
    op.drop_index("ix_health_checks_child_id", table_name="health_checks")
    op.drop_table("health_checks")
