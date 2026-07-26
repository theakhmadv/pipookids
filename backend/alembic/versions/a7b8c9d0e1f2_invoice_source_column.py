"""invoice source column; unique constraint only for bulk-generated invoices

Revision ID: a7b8c9d0e1f2
Revises: f1a2b3c4d5e6
Create Date: 2026-07-26

Oldingi migratsiya bitta bolaga bitta davr uchun bitta invoys cheklovini qo'ygan
edi. Bu oylik generatsiyani ikki marta ishga tushirishdan himoya qiladi, lekin
haqiqiy ish jarayonini ham to'sib qo'ydi: bir oy ichida bolaga bir nechta invoys
kerak bo'ladi (oylik to'lov, ovqat, ekskursiya, qo'shimcha mashg'ulot).

Endi invoys manbasi saqlanadi va cheklov faqat generatsiya orqali yaratilganlarga
tegishli:

- source='bulk'   — oylik generatsiya. Bir davrga bitta, dublikat to'siladi.
- source='manual' — admin qo'lda yaratgan. Cheklov yo'q, xohlagancha bo'lishi mumkin.
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = 'a7b8c9d0e1f2'
down_revision: Union[str, None] = 'f1a2b3c4d5e6'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column(
        "invoices",
        sa.Column("source", sa.String(20), nullable=False, server_default="manual"),
    )

    # Mavjud invoyslarning manbasini aniq bilib bo'lmaydi. "manual" deb qoldiriladi —
    # bu ular uchun cheklov qo'llanmasligini bildiradi, ya'ni migratsiya hech qanday
    # mavjud ma'lumot ustidan xato qaror qabul qilmaydi.

    op.drop_index("uq_invoice_tenant_child_period_active", table_name="invoices")
    op.create_index(
        "uq_invoice_bulk_tenant_child_period",
        "invoices",
        ["tenant_id", "child_id", "period"],
        unique=True,
        postgresql_where=sa.text("source = 'bulk' AND status <> 'cancelled'"),
    )


def downgrade() -> None:
    op.drop_index("uq_invoice_bulk_tenant_child_period", table_name="invoices")
    op.create_index(
        "uq_invoice_tenant_child_period_active",
        "invoices",
        ["tenant_id", "child_id", "period"],
        unique=True,
        postgresql_where=sa.text("status <> 'cancelled'"),
    )
    op.drop_column("invoices", "source")
