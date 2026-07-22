import uuid
from decimal import Decimal

from pydantic import BaseModel


class FinanceStatusBreakdown(BaseModel):
    status: str
    count: int
    total_amount: Decimal


class FinanceReportOut(BaseModel):
    period: str
    breakdown: list[FinanceStatusBreakdown]
    total_invoiced: Decimal
    total_paid: Decimal
    total_pending: Decimal
    total_pending_confirmation: Decimal
    total_cancelled: Decimal


class AttendanceGroupBreakdown(BaseModel):
    group_id: uuid.UUID | None
    group_name: str
    present_count: int
    absent_count: int
    total_marks: int
    present_rate: float


class AttendanceReportOut(BaseModel):
    period: str
    groups: list[AttendanceGroupBreakdown]
