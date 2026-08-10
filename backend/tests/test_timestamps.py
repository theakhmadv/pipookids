"""Vaqt ustunlari mintaqa bilan saqlanishi kerak.

Bu xato jimgina yashaydi. Ilova hamma joyda besh soat orqada ko'rsatardi —
14:55 da 09:55 — va hech qayerda xato chiqmasdi: sonlar to'g'ri ko'rinardi,
faqat noto'g'ri edi.

Sabab ikki tomonda: Postgres UTC'da yuradi va `now()` mintaqasiz ustunga
UTC soatini yozadi, keyin API uni mintaqasiz yuboradi, brauzer esa
mintaqasiz qiymatni MAHALLIY vaqt deb o'qib, o'girmaydi.

Yangi jadval qo'shgan odam `mapped_column(server_default=func.now())` deb
yozsa, xato o'sha zahoti qaytadi va uni faqat ekranga qarab sezish mumkin
bo'lardi. Shuning uchun tekshiruv sxemaning o'zidan olinadi.
"""

from datetime import timezone

from sqlalchemy import text

from app.modules.tenants.models import Tenant


async def test_every_timestamp_column_keeps_its_timezone(db):
    result = await db.execute(
        text(
            """
            SELECT table_name, column_name, data_type
            FROM information_schema.columns
            WHERE table_schema = 'public' AND data_type LIKE 'timestamp%'
            ORDER BY table_name, column_name
            """
        )
    )
    naive = [
        f"{row.table_name}.{row.column_name}"
        for row in result
        if row.data_type != "timestamp with time zone"
    ]

    assert not naive, "Mintaqasiz vaqt ustunlari: " + ", ".join(naive)


async def test_saved_timestamp_comes_back_with_a_timezone(db):
    # Sxema to'g'ri bo'lsa ham, model ustunni mintaqasiz deb e'lon qilsa
    # SQLAlchemy qiymatni `tzinfo=None` bilan qaytarardi va API uni
    # mintaqasiz yuboraverardi.
    tenant = Tenant(name="Vaqt sinovi")
    db.add(tenant)
    await db.commit()
    await db.refresh(tenant)

    assert tenant.created_at.tzinfo is not None
    assert tenant.created_at.utcoffset() == timezone.utc.utcoffset(None)
