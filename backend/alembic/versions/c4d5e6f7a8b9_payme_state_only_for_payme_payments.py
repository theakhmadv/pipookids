"""payme_state faqat Payme to'lovlariga tegishli bo'lsin

Revision ID: c4d5e6f7a8b9
Revises: b3c4d5e6f7a8
Create Date: 2026-07-27

`payments.payme_state` ustuni Payme protokolining tranzaksiya holati uchun
(1=yaratildi, 2=bajarildi, -1/-2=bekor qilindi). Lekin modelda uning standart
qiymati 1 edi va u naqd/bank to'lovlariga ham yozilardi — ya'ni har bir qo'lda
qayd etilgan to'lov bazada "Payme tranzaksiyasi kutilmoqda" bo'lib ko'rinardi.

Oqibati ikki joyda sezilardi:

- Payme CreateTransaction "bu invoys uchun boshqa tranzaksiya kutilmoqda" deb
  rad etardi — ya'ni bir marta naqd qisman to'lov kiritilgan invoysning
  qoldig'ini ota-ona onlayn to'lay olmasdi;
- rad etilgan naqd to'lovi bo'lgan invoysni admin bekor qila olmasdi.

Endi ustun NULL bo'la oladi va u faqat Payme tranzaksiyasi yaratilganda
to'ldiriladi. Mavjud Payme bo'lmagan qatorlar NULL ga o'tkaziladi.
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = 'c4d5e6f7a8b9'
down_revision: Union[str, None] = 'b3c4d5e6f7a8'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.alter_column("payments", "payme_state", existing_type=sa.Integer(), nullable=True)
    op.execute("UPDATE payments SET payme_state = NULL WHERE gateway <> 'payme'")


def downgrade() -> None:
    op.execute("UPDATE payments SET payme_state = 1 WHERE payme_state IS NULL")
    op.alter_column("payments", "payme_state", existing_type=sa.Integer(), nullable=False)
