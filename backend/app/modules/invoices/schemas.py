import uuid
from datetime import date, datetime
from decimal import Decimal
from typing import Literal

from pydantic import BaseModel, Field


class InvoiceCreate(BaseModel):
    child_id: uuid.UUID
    period: str = Field(pattern=r"^\d{4}-\d{2}$")
    amount: Decimal = Field(gt=0)
    comment: str | None = None


class InvoiceBulkGenerateRequest(BaseModel):
    period: str = Field(pattern=r"^\d{4}-\d{2}$")
    amount: Decimal = Field(gt=0)
    group_id: uuid.UUID | None = None
    comment: str | None = None


class InvoiceCancelRequest(BaseModel):
    comment: str = Field(min_length=1)


class InvoiceUpdateAmountRequest(BaseModel):
    amount: Decimal = Field(gt=0)


class RecordManualPaymentRequest(BaseModel):
    method: Literal["cash", "bank_transfer"]
    note: str | None = None
    paid_date: date | None = None
    # Ko'rsatilmasa — qolgan qarzning hammasi to'langan deb hisoblanadi.
    amount: Decimal | None = Field(default=None, gt=0)


class RejectPaymentRequest(BaseModel):
    comment: str = Field(min_length=1)


class InvoiceOut(BaseModel):
    id: uuid.UUID
    child_id: uuid.UUID
    period: str
    amount: Decimal
    # Tasdiqlangan to'lovlar yig'indisi; qoldiq = amount - paid_amount
    paid_amount: Decimal
    # Tarbiyachi qayd etgan, lekin admin hali tasdiqlamagan summa.
    #
    # Bu pul hali hisobga olinmagan (`paid_amount` ga kirmaydi), lekin u
    # aniq bir son: 412 000 lik hisobga 206 000 lik kvitansiya kelgan bo'lsa,
    # tasdiqlanishini kutayotgani 206 000, butun hisob emas.
    pending_amount: Decimal = Decimal("0")
    status: str
    # "bulk" — oylik generatsiya, "manual" — qo'lda qo'shilgan qo'shimcha xarajat
    source: str
    comment: str | None
    cancel_comment: str | None
    created_at: datetime

    model_config = {"from_attributes": True}

    @property
    def remaining_amount(self) -> Decimal:
        return self.amount - self.paid_amount


class PaymentOut(BaseModel):
    id: uuid.UUID
    invoice_id: uuid.UUID
    # Aynan shu to'lovda to'langan summa
    amount: Decimal
    gateway: str
    external_id: str | None
    status: str
    note: str | None = None
    review_comment: str | None = None
    recorded_by_name: str | None = None
    created_at: datetime

    model_config = {"from_attributes": True}


class InvoiceBulkGenerateOut(BaseModel):
    created: list[InvoiceOut]
    # Shu davr uchun invoysi allaqachon mavjud bo'lgani uchun o'tkazib yuborilgan bolalar
    skipped: int


class InvoiceDetailOut(InvoiceOut):
    child_first_name: str
    child_last_name: str
    paid_at: datetime | None = None
    payments: list[PaymentOut] = []


class CheckoutOut(BaseModel):
    checkout_url: str
