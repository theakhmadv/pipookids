import uuid
from datetime import date, datetime

from sqlalchemy import BigInteger, Boolean, Date, DateTime, ForeignKey, Index, String, UniqueConstraint
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column
from sqlalchemy.sql import func

from app.core.database import Base


class NodavlatVisit(Base):
    """Davlat tizimidagi davomatning nusxasi — bir bola, bir kun.

    Bu jadval bizning `attendance` jadvalimizga TEGMAYDI va uni almashtirmaydi.
    U faqat "davlat tizimi o'sha kuni nima deb turgan edi" degan savolga javob
    beradi. Ikkisi alohida saqlanadi, chunki ular alohida haqiqat: bizniki —
    tarbiyachi ko'rgani, ulariniki — skaner o'qigani.

    Nusxa saqlanadi, har safar qaytadan so'ralmaydi: hisobot ochilganda tashqi
    tizimga borish uni sekin va ishonchsiz qilardi, o'tgan kunlarni esa
    umuman ko'rib bo'lmasdi — u yerda ma'lumot vaqt o'tib o'zgarishi mumkin.
    """

    __tablename__ = "nodavlat_visits"
    __table_args__ = (
        # Bir bolaning bir kunda bitta yozuvi bo'ladi. Takroriy sinxronlash
        # yangi qator qo'shmasin — ustiga yozsin.
        UniqueConstraint(
            "tenant_id", "date", "external_child_id", name="uq_nodavlat_visit_child_date"
        ),
        # Solishtirish har doim "shu bog'cha, shu kun" kesimida boshlanadi.
        Index("ix_nodavlat_visits_tenant_date", "tenant_id", "date"),
    )

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    tenant_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("tenants.id"), nullable=False
    )
    date: Mapped[date] = mapped_column(Date, nullable=False)

    # Davlat tizimidagi raqamlar. Ular bizning UUID'larimizga aylantirilmaydi:
    # bu begona tizimning kalitlari va shu holicha saqlanishi kerak — aks holda
    # nomuvofiqlik chiqqanda uni o'sha yerda topib bo'lmasdi. Raqamlar katta
    # (o'n xonali), shuning uchun BigInteger.
    external_child_id: Mapped[int] = mapped_column(BigInteger, nullable=False)
    external_group_id: Mapped[int] = mapped_column(BigInteger, nullable=False)
    # Guruh nomi — hisobotda "davlat tizimida qaysi guruhda" degan savolga
    # javob. NULL bo'lishi mumkin: bu ustun paydo bo'lishidan oldin yozilgan
    # nusxalarda u yo'q va ularni qaytadan olishning ma'nosi yo'q.
    external_group_name: Mapped[str | None] = mapped_column(String(255), nullable=True)

    # Ikki tizimni ulaydigan yagona kalit. NULL bo'lishi mumkin: davlat
    # tizimida PINFL'siz bola uchrasa, uni solishtirib bo'lmaydi, lekin
    # yozuvni tashlab yuborish ham noto'g'ri — hisobotda ko'rinib tursin.
    pinfl: Mapped[str | None] = mapped_column(String(14), nullable=True, index=True)
    full_name: Mapped[str] = mapped_column(String(255), nullable=False)

    # "present" yoki "absent" — davlat tizimida faqat shu ikkisi bor.
    status: Mapped[str] = mapped_column(String(20), nullable=False)
    # Skanerdan o'tgan soat, masalan "10:16:13". Sana saqlanmaydi — u
    # yuqoridagi `date` ning o'zi.
    visit_time: Mapped[str | None] = mapped_column(String(8), nullable=True)

    # FaceID surati shubhali yoki rad etilgan. Bu davomatning o'zi emas,
    # uning ishonchliligi haqida: rad etilgan surat bilan bola tizimda
    # ko'rinmay qolishi mumkin.
    spoofing: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    spoofed: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)

    # Bola davlat tizimidan chiqarilgan sana. Chiqarilgan bola ro'yxatda
    # qolaveradi va har kuni "kelmagan" bo'lib turadi — bu ustunsiz u har
    # kuni soxta farq bo'lib chiqardi.
    dismissed_at: Mapped[date | None] = mapped_column(Date, nullable=True)

    fetched_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
