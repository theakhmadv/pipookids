import uuid
from datetime import date
from decimal import Decimal

from pydantic import BaseModel


class AttendanceGroupBreakdown(BaseModel):
    group_id: uuid.UUID | None
    group_name: str
    present_count: int
    absent_count: int
    # Bola-kunlar soni: davomat olingan har bir kun uchun o'sha kuni ro'yxatda
    # turgan har bir bola. Foizning maxraji shu.
    #
    # Ilgari bu `total_marks` — qo'yilgan belgilar soni edi. Belgilanmagan bola
    # bazada iz qoldirmaydi, ya'ni maxraj kelganlarning o'ziga teng bo'lib
    # qolar va oy "100%" bilan yakunlanardi.
    total_days: int
    present_rate: float


class AttendanceReportOut(BaseModel):
    period: str
    groups: list[AttendanceGroupBreakdown]


class TodayGroupSummary(BaseModel):
    group_id: uuid.UUID | None
    group_name: str
    present_count: int
    absent_count: int
    payment_total: Decimal
    payment_count: int


class HealthGroupSummary(BaseModel):
    group_id: uuid.UUID | None
    group_name: str
    # Ikkala ustuni ham to'ldirilgan yozuvlar soni.
    checked: int
    skin_issues: int
    fever: int
    # Guruhdagi hozirgi faol bolalar soni. Bir kunlik hisobotda "nechtasi
    # qoldi" shundan chiqadi; uzunroq davrda u maxraj bo'la olmaydi (dam
    # olish kunlari va bayramlar hisobga olinmaydi), shuning uchun faqat
    # kontekst uchun beriladi.
    active_children: int


class HealthSummaryOut(BaseModel):
    period: str
    date_from: date
    date_to: date
    groups: list[HealthGroupSummary]
    total_checked: int
    total_skin_issues: int
    total_fever: int
    total_active_children: int
    # Oraliqda necha kun ko'rik o'tkazilgani. "150 ta ko'rik" o'zi hech narsa
    # aytmaydi — bu bir kunda ham, bir oyda ham bo'lishi mumkin.
    days_with_checks: int


class TodaySummaryOut(BaseModel):
    # Davrning birinchi kuni. Bir kunlik hisobotda date_from bilan bir xil —
    # eski "bugungi hisobot" javobi bilan mos qolishi uchun saqlanadi.
    date: date
    period: str
    date_from: date
    date_to: date
    groups: list[TodayGroupSummary]
    total_present: int
    total_absent: int
    total_payment: Decimal
