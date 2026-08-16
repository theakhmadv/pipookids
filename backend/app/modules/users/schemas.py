import uuid
from datetime import date, datetime
from typing import Literal

from pydantic import BaseModel, EmailStr, Field

# `+` ixtiyoriy, chunki BAZADA U YO'Q.
#
# `normalize_phone` saqlashdan oldin raqam bo'lmagan hamma narsani olib
# tashlaydi, ya'ni ustunda `998901234567` yotadi. API esa o'sha qiymatni
# qaytarib bergani holda faqat `+998901234567` ni qabul qilardi — ya'ni o'zi
# bergan narsani o'zi rad etardi.
#
# Buning oqibati ko'rinib turgan joyda edi: ota-onani tahrirlashda faqat ismi
# o'zgartirilsa, telefon maydoni tegilmagani uchun bazadan kelgan ko'rinishda
# qaytib ketardi va saqlash "Telefon raqami: formati noto'g'ri" bilan qulardi.
# Raqamni qo'lda qayta terish yordam berardi, chunki shunda forma `+998` li
# ko'rinishni yasardi. Xodimni tahrirlashda ham xuddi shu tuzoq bor edi.
#
# Bu yerdagi qoidalarni ishlatadigan har bir joy qiymatni baribir
# `normalize_phone` dan o'tkazadi, shuning uchun ikkala ko'rinishni ham qabul
# qilish xavfsiz.
PHONE_PATTERN = r"^\+?998\d{9}$"
PASSPORT_PATTERN = r"^[A-Z]{2}\d{7}$"


# Telefon orqali kiradigan xodimning umumiy ma'lumotlari. Telefon majburiy —
# u xodimning yagona kirish yo'li (Telegramga keladigan kod shu raqamga
# bog'lanadi), ya'ni raqamsiz yaratilgan xodim tizimga umuman kira olmaydi.
class StaffCreateRequest(BaseModel):
    first_name: str = Field(min_length=1, max_length=100)
    last_name: str = Field(min_length=1, max_length=100)
    birth_date: date | None = None
    passport_series: str | None = Field(default=None, pattern=PASSPORT_PATTERN)
    pinfl: str | None = Field(default=None, min_length=14, max_length=14)
    phone: str = Field(pattern=PHONE_PATTERN)


class TeacherCreateRequest(StaffCreateRequest):
    group_id: uuid.UUID | None = None


# Hamshirada guruh yo'q va bu ataylab: u butun bog'chaning bolalarini ertalab
# ko'rikdan o'tkazadi, ya'ni bitta guruhga biriktirish uning ishini
# cheklab qo'yardi.
class NurseCreateRequest(StaffCreateRequest):
    pass


# Bu yerda hech narsa majburiy emas. Ota-ona ma'lumotlari bog'chaga bir yo'la
# emas, bo'lak-bo'lak keladi: bugun ismi ma'lum, pasporti keyin, telefoni esa
# ba'zan umuman berilmaydi. Ilgari hammasi majburiy edi va admin qo'shishni
# keyinga qoldirar yoki maydonlarni o'ylab topilgan qiymat bilan to'ldirardi.
#
# Ikkitasining oqibatini bilib turish kerak:
#   telefon  — ota-ona tizimga aynan shu raqam orqali kiradi (OTP) va Telegram
#              xabarlari ham shunga bog'lanadi. Telefonsiz yaratilgan ota-ona
#              kira olmaydi va eslatma olmaydi, toki raqami tahrirlashdan
#              qo'shilmaguncha.
#   child_id — bo'sh qoldirilsa ota-ona hech bir bolaga bog'lanmagan holda
#              yaratiladi. Keyinroq biriktirish PINFL orqali ishlaydi, ya'ni
#              PINFLsiz ota-onani keyin bolaga bog'lab bo'lmaydi — bunday
#              yozuvni tahrirlashdan PINFL qo'shib qutqarish mumkin.
class ParentCreateRequest(BaseModel):
    first_name: str | None = Field(default=None, min_length=1, max_length=100)
    last_name: str | None = Field(default=None, min_length=1, max_length=100)
    middle_name: str | None = Field(default=None, min_length=1, max_length=100)
    birth_date: date | None = None
    phone: str | None = Field(default=None, pattern=PHONE_PATTERN)
    passport_series: str | None = Field(default=None, pattern=PASSPORT_PATTERN)
    pinfl: str | None = Field(default=None, min_length=14, max_length=14)
    child_id: uuid.UUID | None = None
    relation: Literal["father", "mother"] | None = None


class UserUpdate(BaseModel):
    first_name: str | None = Field(default=None, min_length=1, max_length=100)
    last_name: str | None = Field(default=None, min_length=1, max_length=100)
    # Ota-ona yaratilganda otasining ismi so'raladi va ekranda ko'rsatiladi,
    # lekin bu yerda bo'lmagani uchun uni keyin tuzatib bo'lmasdi — xato bilan
    # kiritilgan ism abadiy qolib ketardi.
    middle_name: str | None = Field(default=None, min_length=1, max_length=100)
    birth_date: date | None = None
    passport_series: str | None = Field(default=None, pattern=PASSPORT_PATTERN)
    pinfl: str | None = Field(default=None, min_length=14, max_length=14)
    phone: str | None = Field(default=None, pattern=PHONE_PATTERN)
    email: EmailStr | None = None
    group_id: uuid.UUID | None = None
    is_active: bool | None = None


class LoginRequest(BaseModel):
    email: EmailStr
    password: str


class PasswordResetRequest(BaseModel):
    email: EmailStr


class PasswordResetConfirm(BaseModel):
    token: str = Field(min_length=1)
    new_password: str = Field(min_length=8, max_length=128)


class RefreshRequest(BaseModel):
    # Brauzer bu maydonni yubormaydi — refresh token cookie'da keladi. Faqat
    # brauzersiz mijozlar (skriptlar, sinovlar) uchun qoldirilgan.
    refresh_token: str


class TokenResponse(BaseModel):
    """Kirish muvaffaqiyatli tugagandagi javob.

    Refresh token bu yerda ATAYLAB yo'q. U `httpOnly` cookie'da qaytadi va
    JavaScript uni ko'ra olmaydi — himoya aynan shunda. Ilgari o'sha token
    cookie bilan bir qatorda javob tanasida ham qaytardi, ya'ni sahifaga
    kirgan begona skript uni bemalol o'qib olardi va cookie'ning butun
    ma'nosi yo'qolardi.

    Brauzersiz mijozlar (skriptlar, sinov vositalari) tokenni `Set-Cookie`
    sarlavhasidan oladi — `/auth/refresh` uni tanada ham qabul qilaveradi.
    """

    access_token: str
    token_type: str = "bearer"


class LoginResponse(BaseModel):
    status: str  # "ok" | "verification_required"
    access_token: str | None = None
    token_type: str = "bearer"
    # Kod yaratildi va Redis'da turibdi, lekin pochtaga yetkazib bo'lmadi.
    # Kirish jarayoni to'xtamaydi — frontend buni ko'rib, foydalanuvchiga
    # kodni kutmaslik kerakligini aytadi.
    code_delivered: bool = True


class LoginVerifyRequest(BaseModel):
    email: EmailStr
    code: str = Field(min_length=6, max_length=6)


class AccessTokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"


class TelegramWebAppAuthRequest(BaseModel):
    init_data: str = Field(min_length=1)


class OtpRequestRequest(BaseModel):
    phone: str = Field(pattern=PHONE_PATTERN)


class OtpVerifyRequest(BaseModel):
    phone: str = Field(pattern=PHONE_PATTERN)
    code: str = Field(min_length=4, max_length=8)


class UserOut(BaseModel):
    id: uuid.UUID
    tenant_id: uuid.UUID | None
    role: str
    first_name: str | None
    last_name: str | None
    middle_name: str | None
    birth_date: date | None = None
    pinfl: str | None
    passport_series: str | None = None
    email: str | None
    phone: str | None
    is_active: bool
    created_at: datetime | None = None
    # Ro'yxatni guruh bo'yicha filtrlash uchun. Tarbiyachida ko'pi bilan bitta,
    # ota-onada esa farzandlari nechta guruhda bo'lsa shuncha bo'lishi mumkin.
    # Ro'yxat endpoint'i to'ldiradi; boshqa joylarda bo'sh qoladi.
    group_names: list[str] = []

    model_config = {"from_attributes": True}


class UserChildOut(BaseModel):
    id: uuid.UUID
    first_name: str
    last_name: str

    model_config = {"from_attributes": True}


class UserDetailOut(BaseModel):
    id: uuid.UUID
    tenant_id: uuid.UUID | None
    role: str
    first_name: str | None
    last_name: str | None
    middle_name: str | None
    birth_date: date | None
    pinfl: str | None
    passport_series: str | None
    email: str | None
    phone: str | None
    is_active: bool
    group_id: uuid.UUID | None = None
    group_name: str | None = None
    children: list[UserChildOut] = []
