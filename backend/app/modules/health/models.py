import uuid
from datetime import date, datetime
from decimal import Decimal

from sqlalchemy import Date, DateTime, ForeignKey, Numeric, String, Text, UniqueConstraint
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column
from sqlalchemy.sql import func

from app.core.database import Base


class HealthCheck(Base):
    """Hamshiraning ertalabki ko'rigi — bir bola, bir kun, bir yozuv.

    Ikkala ustun ham NULL bo'lishi mumkin va bu ataylab: hamshira ro'yxatni
    yuqoridan pastga qarab bosib chiqadi va terisini belgilagan bola harorati
    hali o'lchanmagan bo'lishi mumkin. NULL — "hali tekshirilmagan", ya'ni
    "hammasi joyida" dan farq qiladigan holat; aks holda tekshirilmagan bola
    sog'lom bola bilan bir xil ko'rinardi.
    """

    __tablename__ = "health_checks"
    __table_args__ = (UniqueConstraint("child_id", "date", name="uq_health_check_child_date"),)

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    child_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("children.id"), nullable=False, index=True
    )
    date: Mapped[date] = mapped_column(Date, nullable=False, index=True)
    # "clean" | "issue"
    skin_status: Mapped[str | None] = mapped_column(String(20), nullable=True)
    # Termometr ko'rsatgan son, masalan 36.6. Bir kasrli: termometrlar
    # shundan aniqroq ko'rsatmaydi va 37.25 kabi qiymat soxta aniqlik berardi.
    temperature: Mapped[Decimal | None] = mapped_column(Numeric(4, 1), nullable=True)
    # "normal" | "high" — `temperature` dan hisoblanadi, mijozdan qabul
    # qilinmaydi. Alohida ustunda turadi, chunki chegara keyin o'zgarsa ham
    # yozuv o'sha kungi qarorni saqlab qolishi kerak.
    temperature_status: Mapped[str | None] = mapped_column(String(20), nullable=True)
    comment: Mapped[str | None] = mapped_column(Text, nullable=True)
    marked_by: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("users.id"), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
