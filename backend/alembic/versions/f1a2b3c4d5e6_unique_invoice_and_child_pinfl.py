"""unique invoice per child+period, unique child pinfl per tenant

Revision ID: f1a2b3c4d5e6
Revises: ac4ea7b4f7a8
Create Date: 2026-07-26

Bitta bolaga bitta davr uchun faqat bitta faol invoys bo'lishi kerak. Shu paytgacha
buni hech narsa to'smagan edi — oylik generatsiyani ikki marta ishga tushirish har bir
bolaga ikkinchi invoys yaratib, ota-onaga ikkita to'lov talabi yuborardi.

Bekor qilingan invoyslar cheklovdan tashqarida qoladi, shunda xato invoysni bekor
qilib, o'sha davr uchun yangisini chiqarish imkoni saqlanadi.
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = 'f1a2b3c4d5e6'
down_revision: Union[str, None] = 'ac4ea7b4f7a8'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    connection = op.get_bind()

    # Mavjud dublikatlar indeks yaratilishiga to'sqinlik qiladi. Faqat hali to'lanmagan
    # ("pending") ortiqcha nusxalar bekor qilinadi — eng eskisi saqlanib qoladi.
    # To'langan yoki tasdiqlanish kutayotgan invoyslarga tegilmaydi: agar bitta davr
    # uchun ikkita shunday invoys bo'lsa, bu inson aralashuvini talab qiladi va quyidagi
    # indeks yaratilishi xato bilan to'xtaydi — bu ataylab shunday.
    connection.execute(
        sa.text(
            """
            UPDATE invoices AS dup
            SET status = 'cancelled',
                cancel_comment = COALESCE(
                    dup.cancel_comment,
                    'Avtomatik bekor qilindi: shu bola va davr uchun takroriy invoys'
                )
            WHERE dup.status = 'pending'
              AND EXISTS (
                  SELECT 1
                  FROM invoices AS keeper
                  WHERE keeper.tenant_id = dup.tenant_id
                    AND keeper.child_id = dup.child_id
                    AND keeper.period = dup.period
                    AND keeper.status <> 'cancelled'
                    AND (keeper.created_at, keeper.id) < (dup.created_at, dup.id)
              )
            """
        )
    )

    op.create_index(
        "uq_invoice_tenant_child_period_active",
        "invoices",
        ["tenant_id", "child_id", "period"],
        unique=True,
        postgresql_where=sa.text("status <> 'cancelled'"),
    )

    # Bir xil PINFL bilan ikkita bola kiritilishi — 150 bolani qo'lda kiritishda
    # oson yuz beradigan xato. NULL qiymatlar cheklovdan tashqarida.
    op.create_index(
        "uq_child_tenant_pinfl",
        "children",
        ["tenant_id", "pinfl"],
        unique=True,
        postgresql_where=sa.text("pinfl IS NOT NULL"),
    )


def downgrade() -> None:
    op.drop_index("uq_child_tenant_pinfl", table_name="children")
    op.drop_index("uq_invoice_tenant_child_period_active", table_name="invoices")
