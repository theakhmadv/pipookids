import uuid
from datetime import date

from pydantic import BaseModel, Field

AttendanceStatus = str


class AttendanceMarkRequest(BaseModel):
    child_id: uuid.UUID
    date: date
    status: AttendanceStatus = Field(pattern="^(present|absent|late|excused)$")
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
