import uuid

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
