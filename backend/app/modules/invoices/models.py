import uuid
from datetime import datetime

from sqlalchemy import BigInteger, ForeignKey, Numeric, String, Text
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column
from sqlalchemy.sql import func

from app.core.database import Base


class Invoice(Base):
    __tablename__ = "invoices"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    tenant_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("tenants.id"), nullable=False, index=True
    )
    child_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("children.id"), nullable=False)
    period: Mapped[str] = mapped_column(String(20), nullable=False)
    amount: Mapped[float] = mapped_column(Numeric(12, 2), nullable=False)
    status: Mapped[str] = mapped_column(String(50), default="pending")
    comment: Mapped[str | None] = mapped_column(Text, nullable=True)
    cancel_comment: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(server_default=func.now())


class Payment(Base):
    __tablename__ = "payments"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    invoice_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("invoices.id"), nullable=False, index=True
    )
    gateway: Mapped[str] = mapped_column(String(50), default="payme")
    external_id: Mapped[str | None] = mapped_column(String(255), nullable=True)
    status: Mapped[str] = mapped_column(String(50), default="pending")
    # Payme transaction id — CreateTransaction'ni idempotent qilish uchun
    idempotency_key: Mapped[str] = mapped_column(String(255), unique=True, nullable=False)

    # Payme JSON-RPC protokoli talab qiladigan maydonlar (barchasi epoch millisekund)
    payme_state: Mapped[int] = mapped_column(default=1)  # 1=yaratildi, 2=bajarildi, -1/-2=bekor qilindi
    payme_time: Mapped[int | None] = mapped_column(BigInteger, nullable=True)  # mijoz yuborgan "time"
    create_time_ms: Mapped[int | None] = mapped_column(BigInteger, nullable=True)
    perform_time_ms: Mapped[int | None] = mapped_column(BigInteger, nullable=True)
    cancel_time_ms: Mapped[int | None] = mapped_column(BigInteger, nullable=True)
    cancel_reason: Mapped[int | None] = mapped_column(nullable=True)

    # Qo'lda (naqd/bank) qayd etilgan to'lovlar uchun — kim kiritgani, izohi va admin javobi
    recorded_by: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), ForeignKey("users.id"), nullable=True)
    note: Mapped[str | None] = mapped_column(Text, nullable=True)
    review_comment: Mapped[str | None] = mapped_column(Text, nullable=True)

    created_at: Mapped[datetime] = mapped_column(server_default=func.now())
