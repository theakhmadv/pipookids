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
    # Davrning birinchi kuni. Bir kunlik hisobotda date_from bilan bir xil —
    # eski "bugungi hisobot" javobi bilan mos qolishi uchun saqlanadi.
    date: date
    period: str
    date_from: date
    date_to: date
    groups: list[TodayGroupSummary]
    total_present: int
    total_payment: Decimal
