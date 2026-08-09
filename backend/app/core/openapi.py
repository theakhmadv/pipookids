"""OpenAPI (Swagger) hujjatining matnli qismi.

FastAPI sxemani o'zi yig'adi, lekin uni o'qib tushunarli qiladigan narsa —
tavsiflar. Ular shu yerda, `main.py` da emas: matn uzun va u yerda ilova
sozlamalarini ko'mib tashlardi.
"""

from app.core.config import settings


def api_description() -> str:
    """Swagger sahifasining boshida turadigan matn.

    Eng ko'p savol tug'diradigan narsa — ikki xil kirish usuli va cookie'dagi
    refresh token, shuning uchun ular birinchi o'rinda.
    """
    return f"""
{settings.brand_name} bog'chasini boshqarish tizimining API'si.

## Kirish

Tizimda **ikki xil** kirish yo'li bor va ular turli rollarga tegishli.

**Admin (super-admin va bog'cha admini) — email + parol + kod:**

1. `POST /auth/login` — email va parol. Javob: `{{"status": "verification_required"}}`.
   Token darhol berilmaydi.
2. Pochtaga 6 xonali kod keladi (5 daqiqa amal qiladi).
3. `POST /auth/login/verify` — email va kod. Javob: access token.

**Tarbiyachi, hamshira va ota-ona — telefon + Telegram kodi:**

1. `POST /auth/otp/request` — telefon raqami. Kod Telegram botga yuboriladi.
2. `POST /auth/otp/verify` — telefon va kod. Javob: access token.

Bot ichidagi ilova esa `POST /auth/telegram-webapp` orqali Telegram imzosi
bilan kiradi — kod so'ralmaydi.

## Tokenlar

`access_token` — 30 daqiqa amal qiladi, har so'rovda `Authorization: Bearer …`
sarlavhasida yuboriladi. Yuqoridagi **Authorize** tugmasi orqali qo'ying.

`refresh_token` javob tanasida ham qaytadi, lekin brauzer uni **httpOnly
cookie**'dan oladi — JavaScript uni ko'rmaydi. `POST /auth/refresh` cookie
bilan ishlaydi; brauzersiz vositalar uchun tanada ham yuborsa bo'ladi.
Sessiya 1 kunda tugaydi.

## Rollar

| Rol | Nimani ko'radi |
|---|---|
| `super_admin` | Barcha bog'chalar (`/tenants`), platforma hisoboti |
| `tenant_admin` | O'z bog'chasining hammasi |
| `teacher` | Faqat o'z guruhi; davomatni **faqat bugungi kun** uchun belgilaydi, ko'rikni esa faqat o'qiydi |
| `nurse` | Bog'chadagi **barcha** bolalar; ertalabki ko'rikni **faqat bugungi kun** uchun belgilaydi |
| `parent` | Faqat o'z farzandlari |

Har bir so'rovda `tenant_id` tokendan olinadi — uni parametr sifatida
yuborib bo'lmaydi, ya'ni boshqa bog'chaning ma'lumotini so'rash imkoni yo'q.

## Xatolar

Xato javoblari `{{"detail": "..."}}` ko'rinishida keladi. Matn o'zbekcha va
to'g'ridan-to'g'ri foydalanuvchiga ko'rsatish uchun mo'ljallangan.

| Kod | Ma'nosi |
|---|---|
| 401 | Token yo'q, eskirgan yoki hisob faol emas |
| 403 | Roli yetarli emas |
| 409 | Takrorlanish (masalan, band telefon raqami) |
| 422 | Maydon formati noto'g'ri |
| 429 | Juda ko'p urinish — 15 daqiqa kutish kerak |
"""


# Teglar Swagger'da shu tartibda chiqadi. Tartib tasodifiy emas: avval kirish,
# keyin kundalik ish (bolalar → davomat → to'lovlar), oxirida boshqaruv va
# tashqi integratsiya.
OPENAPI_TAGS = [
    {
        "name": "auth",
        "description": "Kirish, chiqish, tokenni yangilash va parolni tiklash.",
    },
    {
        "name": "users",
        "description": "Tarbiyachilar va ota-onalar. Faqat bog'cha admini uchun.",
    },
    {
        "name": "children",
        "description": "Bolalar, guruhlar va ota-ona bog'lanishlari.",
    },
    {
        "name": "attendance",
        "description": (
            "Davomat. Tarbiyachi faqat bugungi kunni belgilaydi; admin istalgan "
            "kunni o'zgartira oladi, lekin izoh yozish majburiy."
        ),
    },
    {
        "name": "health",
        "description": (
            "Ertalabki tibbiy ko'rik: teri holati va tana haroratining aniq "
            "soni. `temperature_status` yuborilmaydi — u `temperature` dan "
            "hisoblanadi (37.0 va undan yuqorisi `high`). Hamshira faqat "
            "bugungi kunni belgilaydi; admin istalgan kunni tuzata oladi, "
            "lekin izoh yozish majburiy. Tarbiyachi o'z guruhining yozuvlarini "
            "o'qiy oladi, belgilay olmaydi."
        ),
    },
    {
        "name": "invoices",
        "description": (
            "Hisoblar va to'lovlar. Bir hisob bo'lib to'lanishi mumkin, shuning "
            "uchun `paid_amount` va qoldiq alohida kuzatiladi."
        ),
    },
    {
        "name": "payme",
        "description": (
            "Payme Merchant API. Bu yo'lni Payme serveri chaqiradi, "
            "foydalanuvchi emas — JSON-RPC va Basic auth ishlatiladi."
        ),
    },
    {
        "name": "messages",
        "description": "Ota-onalarga Telegram orqali xabar va e'lonlar.",
    },
    {
        "name": "reports",
        "description": "Bosh sahifa ko'rsatkichlari va davr bo'yicha hisobotlar.",
    },
    {
        "name": "tenants",
        "description": "Bog'chalar. Faqat super-admin uchun.",
    },
    {
        "name": "audit",
        "description": "Kim nimani o'zgartirgani — o'chirib bo'lmaydigan yozuv.",
    },
    {
        "name": "nodavlat",
        "description": (
            "nodavlat-bogcha.uz — davlat tizimidagi davomatni bizniki bilan "
            "solishtirish. Faqat o'qish: u yerga hech narsa yozilmaydi. "
            "Bolalar PINFL bo'yicha juftlanadi."
        ),
    },
    {
        "name": "service",
        "description": "Monitoring uchun. Autentifikatsiya talab qilinmaydi.",
    },
]
