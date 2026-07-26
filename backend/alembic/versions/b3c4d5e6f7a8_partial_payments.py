"""partial payments: payment amount and invoice paid_amount

Revision ID: b3c4d5e6f7a8
Revises: a7b8c9d0e1f2
Create Date: 2026-07-26

Shu paytgacha har bir to'lov invoysning to'liq summasini yopadi deb hisoblangan —
Payment jadvalida summa ustuni umuman yo'q edi. Bo'lib to'lash uchun ikkita narsa
kerak:

- payments.amount    — o'sha to'lovda haqiqatan to'langan summa
- invoices.paid_amount — invoys bo'yicha to'langan qism yig'indisi

Qoldiq = invoices.amount - invoices.paid_amount.
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = 'b3c4d5e6f7a8'
down_revision: Union[str, None] = 'a7b8c9d0e1f2'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column("payments", sa.Column("amount", sa.Numeric(12, 2), nullable=True))
    op.add_column(
        "invoices",
        sa.Column("paid_amount", sa.Numeric(12, 2), nullable=False, server_default="0"),
    )

    # Mavjud to'lovlar invoysni to'liq yopgan deb qayd etilgan edi — summalari
    # o'sha invoysning summasiga teng.
    op.execute(
        """
        UPDATE payments AS p
        SET amount = i.amount
        FROM invoices AS i
        WHERE i.id = p.invoice_id AND p.amount IS NULL
        """
    )

    # To'langan invoyslarning to'langan qismi to'liq summaga teng. Qolganlarida 0
    # bo'lib qoladi (server_default).
    op.execute("UPDATE invoices SET paid_amount = amount WHERE status = 'paid'")

    op.alter_column("payments", "amount", nullable=False)


def downgrade() -> None:
    op.drop_column("invoices", "paid_amount")
    op.drop_column("payments", "amount")
