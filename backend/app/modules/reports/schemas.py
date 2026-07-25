import uuid
from datetime import date
from decimal import Decimal

from pydantic import BaseModel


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


class TodayGroupSummary(BaseModel):
    group_id: uuid.UUID | None
    group_name: str
    present_count: int
    payment_total: Decimal
    payment_count: int


class TodaySummaryOut(BaseModel):
    date: date
    groups: list[TodayGroupSummary]
    total_present: int
    total_payment: Decimal
