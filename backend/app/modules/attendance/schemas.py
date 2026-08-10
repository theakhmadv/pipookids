import uuid
from datetime import date

from pydantic import BaseModel, Field

from app.modules.attendance.statuses import ALL_STATUSES

AttendanceStatus = str

# Shakl ro'yxatdan quriladi — yangi holat qo'shilib, bu yerda unutilsa,
# u umuman belgilanmasdi.
_STATUS_PATTERN = f"^({'|'.join(ALL_STATUSES)})$"


class AttendanceMarkRequest(BaseModel):
    child_id: uuid.UUID
    date: date
    status: AttendanceStatus = Field(pattern=_STATUS_PATTERN)
    comment: str | None = Field(default=None, max_length=1000)


# Bir guruhni bir yo'la belgilash uchun.
#
# Bog'chada odatiy hol: deyarli hamma keladi, bir-ikkitasi kelmaydi. Tarbiyachi
# 23 ta bolani bittalab bosishi kerak edi — telefonda bu 23 ta alohida so'rov
# va har biri javob kutadi. Bitta so'rov bilan hammasi belgilanadi, tarbiyachi
# esa faqat kelmaganini qaytarib bosadi.
#
# `max_length` — bitta guruh uchun ataylab keng qo'yilgan chegara: so'rov
# tasodifan butun bog'chani qamrab olmasligi uchun.
class AttendanceBulkMarkRequest(BaseModel):
    child_ids: list[uuid.UUID] = Field(min_length=1, max_length=200)
    date: date
    status: AttendanceStatus = Field(pattern=_STATUS_PATTERN)
    comment: str | None = Field(default=None, max_length=1000)


class AttendanceOut(BaseModel):
    id: uuid.UUID
    child_id: uuid.UUID
    date: date
    status: str
    comment: str | None
    marked_by: uuid.UUID

    model_config = {"from_attributes": True}


class AttendanceSummaryItem(BaseModel):
    status: str
    count: int


class AttendanceSummaryOut(BaseModel):
    date: date
    items: list[AttendanceSummaryItem]
