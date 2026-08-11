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
# Bu yerda ilgari qat'iy shablon turardi va u ikki marta noto'g'ri chiqdi:
# birinchi ko'rinishi 113 tadan 73 tasini rad etardi (`T` ning raqami 8 xonali,
# eski seriyalarda kirill), kengaytirilgani esa formadagi 7 xonalik cheklov
# bilan qo'shilib `T` seriyali bolani umuman qo'shib bo'lmaydigan qilib
# qo'ydi. Har safar qoida hujjatning o'zidan ko'ra torroq bo'lib chiqdi.
#
# Shuning uchun shablon olib tashlandi: bu yerda faqat uzunlik cheklovi qoldi
# (ustun `String(50)`). Guvohnomaning ko'rinishi vaqt o'tib o'zgaradi va uni
# to'g'ri kiritish — bog'cha adminining ishi, tizimning emas.
CERTIFICATE_MAX_LENGTH = 50


class GroupCreate(BaseModel):
    name: str = Field(min_length=1, max_length=255)
    age_range: str | None = None


class GroupUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=255)
    age_range: str | None = None
    # Guruhning tarbiyachilari — ro'yxat aynan shu holatga keltiriladi. Bo'sh
    # ro'yxat yuborilsa hammasi yechiladi; umuman yuborilmasa tegilmaydi.
    teacher_ids: list[uuid.UUID] | None = None


class GroupOut(BaseModel):
    id: uuid.UUID
    name: str
    age_range: str | None
    # Guruhda bir nechta tarbiyachi bo'lishi mumkin: ikki smena, yordamchi,
    # o'rinbosar. Ismlar guruhlar sahifasi uchun — ro'yxat endpoint'i to'ldiradi.
    teacher_ids: list[uuid.UUID] = []
    teacher_names: list[str] = []
    children_count: int = 0

    model_config = {"from_attributes": True}


# Ism va familyadan boshqasi ixtiyoriy. Bola bog'chaga hujjatlari to'liq
# bo'lmagan holda ham keladi — guvohnomasi qo'lida yo'q, PINFL keyin aniqlanadi,
# guruhi hali tanlanmagan. Ilgari hammasi majburiy edi va admin yo kutishga, yo
# o'ylab topilgan raqam yozishga majbur bo'lardi; ikkinchisi bazani soxta
# ma'lumot bilan to'ldirardi. Yetishmagani keyin tahrirlashdan to'ldiriladi.
#
# Ism va familya majburiy qoladi: ustunlar `NOT NULL` va ismsiz bola ro'yxatda,
# davomatda va hisob-fakturada bo'sh qator bo'lib ko'rinardi.
class ChildCreate(BaseModel):
    first_name: str = Field(min_length=1, max_length=100)
    last_name: str = Field(min_length=1, max_length=100)
    middle_name: str | None = Field(default=None, min_length=1, max_length=100)
    birth_date: date | None = None
    birth_certificate_number: str | None = Field(default=None, max_length=CERTIFICATE_MAX_LENGTH)
    pinfl: str | None = Field(default=None, min_length=14, max_length=14)
    group_id: uuid.UUID | None = None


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
    birth_certificate_number: str | None = Field(default=None, max_length=CERTIFICATE_MAX_LENGTH)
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
