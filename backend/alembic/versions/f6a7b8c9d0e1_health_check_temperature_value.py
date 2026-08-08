"""Ko'rikda tana haroratining aniq soni

Ilgari faqat "normal / yuqori" saqlanardi va kechqurun "harorati nechchi edi"
degan savolga javob qolmasdi. Endi termometr ko'rsatgan son yoziladi, holat
esa o'shandan hisoblanadi.

Ustun NULL bo'la oladi: bu migratsiyadan OLDIN kiritilgan yozuvlarda son yo'q,
faqat holat bor. Ularni orqaga qarab to'ldirib bo'lmaydi — o'lchov qaytadan
o'tkazilmaydi va o'ylab topilgan raqam tibbiy yozuvni buzardi.

Revision ID: f6a7b8c9d0e1
Revises: e5f6a7b8c9d0
"""

import sqlalchemy as sa
from alembic import op

revision = "f6a7b8c9d0e1"
down_revision = "e5f6a7b8c9d0"
branch_labels = None
depends_on = None


def upgrade() -> None:
    # Numeric(4, 1) — 36.6 kabi qiymatlar uchun yetarli va float emas:
    # float'da 37.0 ba'zan 36.99999 bo'lib saqlanadi va chegara tekshiruvi
    # tasodifiy natija berardi.
    op.add_column("health_checks", sa.Column("temperature", sa.Numeric(4, 1), nullable=True))


def downgrade() -> None:
    op.drop_column("health_checks", "temperature")
