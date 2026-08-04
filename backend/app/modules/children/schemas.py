import uuid
from datetime import date, datetime
from typing import Literal

from pydantic import BaseModel, Field

# Tug'ilganlik guvohnomasi: seriya + raqam, bo'shliqsiz saqlanadi va ekranda
# bo'shliq bilan ko'rsatiladi ("T 45689115"). Haqiqiy bog'chaning 113 ta yozuvi
# bo'yicha uchraydigan seriyalar:
#
#   T          72 ta   — hozirgi seriya, raqami 8 xonali
#   III-SR     29 ta
#   I-SR        9 ta
#   V-AK        1 ta
#   VII-ИК      1 ta   — eski seriya, KIRILL harflari
#   II-HK       1 ta
#
# DIQQAT: boshqa tizimlar (masalan bbit) buni `TN№45689115` yoki
# `III-SRN№0016842` ko'rinishida chiqaradi. U yerdagi `N№` — "raqam" belgisi,
# seriyaning bir qismi EMAS. Ya'ni `TN№45689115` ning seriyasi `TN` emas, `T`.
# Import qilishda shuni hisobga olish kerak, aks holda har bir seriyaga
# ortiqcha harf yopishib qoladi.
#
# Ilgari bu yerda `^[A-Z]{1,3}(-[A-Z]{1,3})?\d{6,7}$` turardi va u shu 113 tadan
# 73 tasini rad etardi: `T` seriyasining raqami 8 xonali (qoida 6-7 kutardi),
# eski seriyalarda esa kirill harflari ishlatiladi. Ya'ni bog'cha admini bunday
# bolani ilova orqali na qo'sha olardi, na tahrirlay olardi. Buni hech kim
# sezmagan, chunki hali hech kim haqiqiy ro'yxat bilan urinib ko'rmagan edi.
#
# `№` ixtiyoriy: frontend uni saqlashdan oldin olib tashlaydi, lekin to'g'ridan-
# to'g'ri API'ga yuborilgan qiymat shu belgi tufayli rad etilmasligi kerak.
BIRTH_CERTIFICATE_PATTERN = r"^[A-ZА-ЯЁ]{1,4}(-[A-ZА-ЯЁ]{1,4})?№?\d{6,8}$"


class GroupCreate(BaseModel):
    name: str = Field(min_length=1, max_length=255)
    age_range: str | None = None


class GroupUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=255)
    age_range: str | None = None
    # None yuborilsa tarbiyachi guruhdan yechiladi.
    teacher_id: uuid.UUID | None = None


class GroupOut(BaseModel):
    id: uuid.UUID
    name: str
    age_range: str | None
    teacher_id: uuid.UUID | None
    # Guruhlar sahifasi uchun — ro'yxat endpoint'i to'ldiradi.
    teacher_name: str | None = None
    children_count: int = 0

    model_config = {"from_attributes": True}


class ChildCreate(BaseModel):
    first_name: str = Field(min_length=1, max_length=100)
    last_name: str = Field(min_length=1, max_length=100)
    middle_name: str = Field(min_length=1, max_length=100)
    birth_date: date
    birth_certificate_number: str = Field(pattern=BIRTH_CERTIFICATE_PATTERN)
    pinfl: str = Field(min_length=14, max_length=14)
    group_id: uuid.UUID


class ChildOut(BaseModel):
    id: uuid.UUID
    group_id: uuid.UUID | None
    first_name: str
    last_name: str
    middle_name: str | None
    birth_date: date | None
    birth_certificate_number: str | None
    pinfl: str | None
    is_active: bool
    # Ro'yxatni "qachon kiritilgan" bo'yicha filtrlash uchun kerak.
    created_at: datetime

    model_config = {"from_attributes": True}


class ChildUpdate(BaseModel):
    first_name: str | None = Field(default=None, min_length=1, max_length=100)
    last_name: str | None = Field(default=None, min_length=1, max_length=100)
    # Bola qo'shilganda otasining ismi majburiy va kartochkada ko'rsatiladi,
    # lekin bu yerda bo'lmagani uchun uni tahrirlab bo'lmasdi.
    middle_name: str | None = Field(default=None, min_length=1, max_length=100)
    birth_date: date | None = None
    birth_certificate_number: str | None = Field(default=None, pattern=BIRTH_CERTIFICATE_PATTERN)
    pinfl: str | None = Field(default=None, min_length=14, max_length=14)
    group_id: uuid.UUID | None = None
    is_active: bool | None = None


class LinkParentRequest(BaseModel):
    parent_pinfl: str = Field(min_length=14, max_length=14)
    # Bo'sh qoldirilsa munosabat ko'rsatilmaydi; "father" bo'lsa bolaga bitta ota
    # cheklovi tekshiriladi.
    relation: Literal["father", "mother"] | None = None


class ParentRelationUpdate(BaseModel):
    # Bo'sh qoldirilsa munosabat olib tashlanadi (kim ekani noma'lum bo'lib qoladi).
    relation: Literal["father", "mother"] | None = None


class ChildParentOut(BaseModel):
    id: uuid.UUID
    first_name: str | None
    last_name: str | None
    phone: str | None
    relation: str | None

    model_config = {"from_attributes": True}


class ChildDetailOut(BaseModel):
    id: uuid.UUID
    group_id: uuid.UUID | None
    group_name: str | None
    first_name: str
    last_name: str
    middle_name: str | None
    birth_date: date | None
    birth_certificate_number: str | None
    pinfl: str | None
    is_active: bool
    parents: list[ChildParentOut]
