import uuid
from datetime import date, datetime

from sqlalchemy import Boolean, Date, DateTime, ForeignKey, String
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column
from sqlalchemy.sql import func

from app.core.database import Base


class User(Base):
    __tablename__ = "users"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    # super-admin uchun tenant_id NULL bo'lishi mumkin
    tenant_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("tenants.id"), nullable=True, index=True
    )
    role: Mapped[str] = mapped_column(String(50), nullable=False)

    first_name: Mapped[str | None] = mapped_column(String(100), nullable=True)
    last_name: Mapped[str | None] = mapped_column(String(100), nullable=True)
    middle_name: Mapped[str | None] = mapped_column(String(100), nullable=True)
    birth_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    pinfl: Mapped[str | None] = mapped_column(String(14), nullable=True)
    passport_series: Mapped[str | None] = mapped_column(String(20), nullable=True)

    # tenant_admin/super_admin uchun: email + parol orqali kirish
    email: Mapped[str | None] = mapped_column(String(255), unique=True, nullable=True)
    password_hash: Mapped[str | None] = mapped_column(String(255), nullable=True)

    # tarbiyachi/ota-ona uchun: telefon + Telegram OTP orqali kirish
    phone: Mapped[str | None] = mapped_column(String(50), unique=True, nullable=True)

    # bot orqali /start + kontakt yuborilganda bog'lanadi, OTP shu chatga yuboriladi
    telegram_chat_id: Mapped[str | None] = mapped_column(String(50), unique=True, nullable=True)

    # The teacher's group. Only teachers have one — for every other role it stays
    # NULL.
    #
    # The link used to live on the group as a single `teacher_id`, which is what
    # made a group hold exactly one teacher. It is on the teacher now, so a group
    # can have as many as it needs: a shift pair, a helper, a stand-in. The other
    # direction stays single by construction — one column, one group — and every
    # "my group" check in the app still has one answer to give.
    group_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("groups.id"), nullable=True, index=True
    )

    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True, server_default="true")

    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
