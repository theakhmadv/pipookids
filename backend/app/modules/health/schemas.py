import uuid
from datetime import date
from decimal import Decimal
from typing import Literal

from pydantic import BaseModel, Field, model_validator

SkinStatus = Literal["clean", "issue"]
TemperatureStatus = Literal["normal", "high"]

# Shu qiymatdan boshlab harorat "yuqori" deb belgilanadi. Bog'chaning qoidasi,
# tibbiy qonun emas — o'zgartirilsa ESKI yozuvlar qayta hisoblanmaydi, chunki
# holat kiritilgan paytda hisoblanib, ustunga yozib qo'yiladi.
FEVER_THRESHOLD = Decimal("37.0")

# Termometr ko'rsatishi mumkin bo'lgan oraliq. Chegaraning asosiy vazifasi —
# tergandagi xato: `36.6` o'rniga `366` yozish telefonda juda oson va bunday
# qiymat jimgina "yuqori harorat" bo'lib o'tib ketardi.
MIN_TEMPERATURE = Decimal("34.0")
MAX_TEMPERATURE = Decimal("42.0")


def temperature_status_for(value: Decimal) -> TemperatureStatus:
    """Raqamdan holatni hisoblaydi.

    Holat mijozdan qabul qilinmaydi: ikkalasi ham yuborilsa, ular vaqt o'tib
    bir-biriga zid bo'lib qolardi — `38.2` yozuvi "normal" deb belgilangan
    holda saqlanishi mumkin edi.
    """
    return "high" if value >= FEVER_THRESHOLD else "normal"


class _MarkFields(BaseModel):
    skin_status: SkinStatus | None = None
    comment: str | None = Field(default=None, max_length=1000)


class HealthCheckMarkRequest(_MarkFields):
    """Bitta bolaning bitta kundagi ko'rigi.

    Ikkala maydon ham ixtiyoriy, chunki hamshira ustunlarni alohida to'ldiradi:
    avval butun ro'yxatning terisi, keyin har biriga harorat. Lekin ikkalasi
    ham bo'sh bo'lsa so'rovda ma'no qolmaydi — u yozuvni "tekshirildi" deb
    belgilab qo'yardi-yu, nima tekshirilganini aytmasdi.
    """

    child_id: uuid.UUID
    date: date
    # Termometrning o'zi ko'rsatgan son. Holat shundan hisoblanadi.
    temperature: Decimal | None = Field(
        default=None, ge=MIN_TEMPERATURE, le=MAX_TEMPERATURE, decimal_places=1
    )

    @model_validator(mode="after")
    def _at_least_one_field(self):
        if self.skin_status is None and self.temperature is None:
            raise ValueError("Teri holati yoki tana harorati ko'rsatilishi kerak")
        return self


# Butun bog'chani bir yo'la belgilash — `AttendanceBulkMarkRequest` bilan bir xil
# sabab: 150 ta bolani bittalab bosish telefonda 150 ta so'rov demakdir.
#
# Bu yerda ATAYLAB harorat yo'q. Harorat — o'lchangan son, uni butun ro'yxatga
# bir xil qilib qo'yish o'lchanmagan qiymatni yozib qo'yish bo'lardi. Teri esa
# kategoriya, ya'ni "hammasining terisi toza" haqiqiy va tekshirib ko'riladigan
# gap.
#
# `max_length` bog'chadagi bolalar sonidan ancha keng, lekin cheksiz emas:
# so'rov tasodifan butun bazani qamrab olmasligi kerak.
class HealthCheckBulkMarkRequest(_MarkFields):
    child_ids: list[uuid.UUID] = Field(min_length=1, max_length=500)
    date: date
    skin_status: SkinStatus


class HealthCheckClearRequest(BaseModel):
    """Bir bolaning bir kunlik ko'rigini bekor qilish.

    Hamshira ro'yxatni tez to'ldiradi va adashib kelmagan bolaga teri yoki
    harorat qo'yib yuborishi mumkin. Bu yozuvni to'g'rilashning iloji yo'q
    edi: `mark` yuborilmagan ustunga tegmaydi, ya'ni `null` yuborib
    tozalab bo'lmasdi — aynan shuning uchun alohida amal kerak.
    """

    child_id: uuid.UUID
    date: date
    comment: str | None = Field(default=None, max_length=1000)


class HealthCheckOut(BaseModel):
    id: uuid.UUID
    child_id: uuid.UUID
    date: date
    skin_status: str | None
    temperature: Decimal | None
    # `temperature` dan hisoblangan. Eski yozuvlarda raqamsiz ham bo'lishi
    # mumkin — ular bu ustun paydo bo'lishidan oldin kiritilgan.
    temperature_status: str | None
    comment: str | None
    marked_by: uuid.UUID

    model_config = {"from_attributes": True}


class PresentChildrenOut(BaseModel):
    date: date
    # O'sha kuni kelgan deb belgilangan bolalar. "Kech qoldi" ham shu yerda:
    # bola bog'chada, demak ertalabki ko'rikdan o'tishi kerak.
    child_ids: list[uuid.UUID]
    # O'sha kuni umuman nechta bolaga davomat qo'yilgani — holatidan qat'i
    # nazar. Nol bo'lsa davomat hali BELGILANMAGAN, va bu "hech kim kelmadi"
    # dan butunlay boshqa narsa. Ikkalasini ajratmasak, tarbiyachi davomatni
    # qo'yishga ulgurmagan ertalab hamshira bo'sh ro'yxatni ko'rib, ishlay
    # olmay qolardi.
    marked_total: int
