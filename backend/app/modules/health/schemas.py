import uuid
from datetime import date
from typing import Literal

from pydantic import BaseModel, Field, model_validator

SkinStatus = Literal["clean", "issue"]
TemperatureStatus = Literal["normal", "high"]


class _MarkFields(BaseModel):
    """Ikkala ustunga ham tegmaydigan so'rovni rad etadi.

    Ikkalasi ham ixtiyoriy, chunki hamshira odatda ustunlarni alohida bosadi:
    avval butun ro'yxatning terisi, keyin harorati. Lekin ikkalasi ham
    ko'rsatilmasa so'rovda hech qanday ma'no qolmaydi — u yozuvni "tekshirildi"
    deb belgilab qo'yardi-yu, nima tekshirilganini aytmasdi.
    """

    skin_status: SkinStatus | None = None
    temperature_status: TemperatureStatus | None = None
    comment: str | None = Field(default=None, max_length=1000)

    @model_validator(mode="after")
    def _at_least_one_status(self):
        if self.skin_status is None and self.temperature_status is None:
            raise ValueError("Teri yoki tana harorati holatidan kamida bittasi ko'rsatilishi kerak")
        return self


class HealthCheckMarkRequest(_MarkFields):
    child_id: uuid.UUID
    date: date


# Butun bog'chani bir yo'la belgilash uchun — `AttendanceBulkMarkRequest` bilan
# bir xil sabab: 150 ta bolani bittalab bosish telefonda 150 ta so'rov demakdir.
#
# `max_length` bog'chadagi bolalar sonidan ancha keng qo'yilgan, lekin cheksiz
# emas: so'rov tasodifan butun bazani qamrab olmasligi kerak.
class HealthCheckBulkMarkRequest(_MarkFields):
    child_ids: list[uuid.UUID] = Field(min_length=1, max_length=500)
    date: date


class HealthCheckOut(BaseModel):
    id: uuid.UUID
    child_id: uuid.UUID
    date: date
    skin_status: str | None
    temperature_status: str | None
    comment: str | None
    marked_by: uuid.UUID

    model_config = {"from_attributes": True}
