"""Tarbiyachi-guruh bog'lanishi tarbiyachining o'ziga ko'chirilsin

Guruhda bitta `teacher_id` ustuni bor edi, ya'ni guruhga faqat bitta tarbiyachi
sig'ardi. Bog'chada esa bir guruhga ikkitasi ham, uchtasi ham biriktiriladi:
ikki smena, yordamchi tarbiyachi, o'rinbosar.

Bog'lanish endi tarbiyachida — `users.group_id`. Guruh xohlagancha tarbiyachi
oladi, teskarisi esa ustunning o'zi bilan cheklanadi: bitta tarbiyachi bitta
guruhda. Ilovadagi "mening guruhim" tekshiruvlari shunga tayanadi va ularning
javobi bitta bo'lib qoladi.

Revision ID: d2e3f4a5b6c7
Revises: c0d1e2f3a4b5
"""

import sqlalchemy as sa
from alembic import op

revision = "d2e3f4a5b6c7"
down_revision = "c0d1e2f3a4b5"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("users", sa.Column("group_id", sa.UUID(), nullable=True))
    op.create_foreign_key("fk_users_group_id", "users", "groups", ["group_id"], ["id"])
    op.create_index("ix_users_group_id", "users", ["group_id"])

    # Mavjud biriktirishlar ko'chiriladi. Bu qadamsiz har bir tarbiyachi
    # guruhsiz qolar va davomat sahifasi ularga bo'sh ro'yxat ko'rsatardi.
    op.execute("UPDATE users SET group_id = groups.id FROM groups WHERE groups.teacher_id = users.id")

    # Ustun bilan birga uning indeksi va tashqi kaliti ham tushadi.
    op.drop_column("groups", "teacher_id")


def downgrade() -> None:
    op.add_column("groups", sa.Column("teacher_id", sa.UUID(), nullable=True))
    op.create_foreign_key("fk_groups_teacher_id", "groups", "users", ["teacher_id"], ["id"])
    op.create_index("ix_groups_teacher_id", "groups", ["teacher_id"])

    # Guruhda bitta joy bor: bir nechta tarbiyachili guruhdan faqat bittasi
    # qaytadi va qolgani biriktirilmagan bo'lib qoladi. Buni yashirib
    # bo'lmaydi — eski sxemada ularni saqlaydigan joy yo'q.
    op.execute(
        """
        UPDATE groups SET teacher_id = chosen.id
        FROM (
            SELECT DISTINCT ON (group_id) group_id, id
            FROM users
            WHERE group_id IS NOT NULL AND role = 'teacher'
            ORDER BY group_id, created_at
        ) AS chosen
        WHERE chosen.group_id = groups.id
        """
    )

    op.drop_index("ix_users_group_id", table_name="users")
    op.drop_constraint("fk_users_group_id", "users", type_="foreignkey")
    op.drop_column("users", "group_id")
