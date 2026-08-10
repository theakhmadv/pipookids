import uuid
from datetime import datetime

from sqlalchemy import BigInteger, DateTime, ForeignKey, Index, Numeric, String, Text, UniqueConstraint, text
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column
from sqlalchemy.sql import func

from app.core.database import Base


class Invoice(Base):
    __tablename__ = "invoices"
    # Cheklov faqat oylik generatsiya orqali yaratilgan invoyslarga tegishli: bir
    # bolaga bir davr uchun bitta "bulk" invoys. Qo'lda yaratilganlar (ovqat,
    # ekskursiya, qo'shimcha mashg'ulot) cheklanmaydi — bir oyda bir nechta bo'lishi
    # normal holat. Bekor qilinganlar ham hisobga olinmaydi, shunda xato invoysni
    # bekor qilib, o'sha davr uchun qaytadan generatsiya qilish mumkin.
    __table_args__ = (
        Index(
            "uq_invoice_bulk_tenant_child_period",
            "tenant_id",
            "child_id",
            "period",
            unique=True,
            postgresql_where=text("source = 'bulk' AND status <> 'cancelled'"),
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    tenant_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("tenants.id"), nullable=False, index=True
    )
    child_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("children.id"), nullable=False, index=True
    )
    period: Mapped[str] = mapped_column(String(20), nullable=False)
    amount: Mapped[float] = mapped_column(Numeric(12, 2), nullable=False)
    # pending → partially_paid → paid; qo'lda to'lovda oraliqda pending_confirmation
    status: Mapped[str] = mapped_column(String(50), default="pending")
    # "bulk" — oylik generatsiya (bir davrga bitta), "manual" — admin qo'lda yaratgan
    source: Mapped[str] = mapped_column(String(20), nullable=False, default="manual", server_default="manual")
    # Tasdiqlangan to'lovlar yig'indisi. Qoldiq = amount - paid_amount.
    paid_amount: Mapped[float] = mapped_column(
        Numeric(12, 2), nullable=False, default=0, server_default="0"
    )
    comment: Mapped[str | None] = mapped_column(Text, nullable=True)
    cancel_comment: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class Payment(Base):
    __tablename__ = "payments"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    invoice_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("invoices.id"), nullable=False, index=True
    )
    # Aynan shu to'lovda to'langan summa — invoysning to'liq summasi emas, chunki
    # invoys bir necha qismga bo'lib to'lanishi mumkin.
    amount: Mapped[float] = mapped_column(Numeric(12, 2), nullable=False)
    gateway: Mapped[str] = mapped_column(String(50), default="payme")
    external_id: Mapped[str | None] = mapped_column(String(255), nullable=True)
    status: Mapped[str] = mapped_column(String(50), default="pending")
    # Payme transaction id — CreateTransaction'ni idempotent qilish uchun
    idempotency_key: Mapped[str] = mapped_column(String(255), unique=True, nullable=False)

    # Payme JSON-RPC protokoli talab qiladigan maydonlar (barchasi epoch millisekund)
    # payme_state faqat Payme tranzaksiyalarida to'ldiriladi (1=yaratildi, 2=bajarildi,
    # -1/-2=bekor qilindi). Naqd/bank to'lovlarida NULL bo'lib qoladi — aks holda ular
    # "kutilayotgan Payme tranzaksiyasi" deb hisoblanib, o'sha invoysni onlayn to'lash
    # ham, bekor qilish ham bloklanib qolardi.
    payme_state: Mapped[int | None] = mapped_column(nullable=True, default=None)
    payme_time: Mapped[int | None] = mapped_column(BigInteger, nullable=True)  # mijoz yuborgan "time"
    create_time_ms: Mapped[int | None] = mapped_column(BigInteger, nullable=True)
    perform_time_ms: Mapped[int | None] = mapped_column(BigInteger, nullable=True)
    cancel_time_ms: Mapped[int | None] = mapped_column(BigInteger, nullable=True)
    cancel_reason: Mapped[int | None] = mapped_column(nullable=True)

    # Qo'lda (naqd/bank) qayd etilgan to'lovlar uchun — kim kiritgani, izohi va admin javobi
    recorded_by: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), ForeignKey("users.id"), nullable=True)
    note: Mapped[str | None] = mapped_column(Text, nullable=True)
    review_comment: Mapped[str | None] = mapped_column(Text, nullable=True)

    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class InvoiceReminder(Base):
    """Har bir (invoys, ota-ona chat'i) juftligi uchun oxirgi yuborilgan eslatma xabarini
    kuzatib boradi — keyingi eslatma yuborilishidan oldin eskisi o'chiriladi."""

    __tablename__ = "invoice_reminders"
    __table_args__ = (UniqueConstraint("invoice_id", "chat_id", name="uq_invoice_reminder_invoice_chat"),)

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    invoice_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("invoices.id"), nullable=False, index=True
    )
    chat_id: Mapped[str] = mapped_column(String(64), nullable=False)
    message_id: Mapped[int] = mapped_column(BigInteger, nullable=False)
    sent_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())
