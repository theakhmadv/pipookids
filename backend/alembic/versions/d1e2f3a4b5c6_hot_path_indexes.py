"""Eng ko'p ishlatiladigan qidiruv yo'llariga indeks

Bu ustunlar bo'yicha har kuni qidiriladi, lekin indekssiz — ya'ni Postgres
butun jadvalni ko'zdan kechirib chiqadi. Bolalar soni kam bo'lganda bu
sezilmaydi, bir necha yuzdan keyin hisobotlar va bot javoblari sekinlashadi.

Indekslar CONCURRENTLY qo'yilmaydi: jadvallar kichik va migratsiya konteyner
ishga tushganda tranzaksiya ichida bajariladi (CONCURRENTLY tranzaksiyada
ishlamaydi). Katta jadvalda buni qayta ko'rib chiqish kerak bo'ladi.

Revision ID: d1e2f3a4b5c6
Revises: c4d5e6f7a8b9
"""

from alembic import op

revision = "d1e2f3a4b5c6"
down_revision = "c4d5e6f7a8b9"
branch_labels = None
depends_on = None


def upgrade() -> None:
    # Har bir /tolov, ota-onaning hisoblar ro'yxati va tarbiyachining
    # qarzdorlar ro'yxati shu ustun bo'yicha qidiradi. Mavjud
    # uq_invoice_bulk_tenant_child_period qisman indeks (faqat source='bulk'
    # va bekor qilinmaganlar) bu qidiruvlarga yaramaydi.
    op.create_index("ix_invoices_child_id", "invoices", ["child_id"])

    # parent_child ning birlamchi kaliti (parent_id, child_id). Faqat child_id
    # bo'yicha qidiruv — "shu bolaning ota-onalari kim" — undan foydalana
    # olmaydi, chunki child_id kalitning ikkinchi ustuni. Bu qidiruv esa har
    # bir invoys xabarnomasi va har kunlik eslatmada bajariladi.
    op.create_index("ix_parent_child_child_id", "parent_child", ["child_id"])

    # Guruh bo'yicha bolalar: davomat jadvali, oylik generatsiya, tarbiyachi
    # buyruqlari.
    op.create_index("ix_children_group_id", "children", ["group_id"])

    # "Bu tarbiyachining guruhi qaysi" — tarbiyachining har bir so'rovida.
    op.create_index("ix_groups_teacher_id", "groups", ["teacher_id"])

    # Hisobotlar sana oralig'i bo'yicha yig'adi. Mavjud uq_attendance_child_date
    # (child_id, date) faqat aniq bola ma'lum bo'lganda yordam beradi, butun
    # bog'cha bo'yicha oraliq qidiruvda emas.
    op.create_index("ix_attendance_date", "attendance", ["date"])


def downgrade() -> None:
    op.drop_index("ix_attendance_date", table_name="attendance")
    op.drop_index("ix_groups_teacher_id", table_name="groups")
    op.drop_index("ix_children_group_id", table_name="children")
    op.drop_index("ix_parent_child_child_id", table_name="parent_child")
    op.drop_index("ix_invoices_child_id", table_name="invoices")
