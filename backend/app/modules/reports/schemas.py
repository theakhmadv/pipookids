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
    absent_count: int
    payment_total: Decimal
    payment_count: int
    # Guruhdagi hozirgi faol bolalar soni.
    #
    # Foizning maxraji emas — u qo'yilgan belgilar soni. Bu son boshqa
    # savolga javob beradi: "nechtasi umuman belgilanmagan". Busiz 23 bolali
    # guruhda 10 tasi belgilangan kun "100% keldi" bo'lib ko'rinardi va
    # qolgan 13 tasi jimgina yo'qolardi.
    active_children: int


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
    # Ko'rilayotgan doiradagi faol bolalar soni (tarbiyachida — o'z guruhi).
    #
    # Bir kunlik hisobotda "belgilanmagan" shundan chiqadi:
    # `total_children - (total_present + total_absent)`. Uzunroq davrda u
    # maxraj bo'la olmaydi — dam olish kunlari va bayramlar hisobga
    # olinmaydi — shuning uchun faqat kontekst uchun beriladi.
    total_children: int
