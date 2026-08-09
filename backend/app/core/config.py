from pydantic import field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

INSECURE_JWT_SECRET_DEFAULT = "change-me-in-production"


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    # "production" bo'lganda test rejimiga xos yumshoq yo'llar (masalan, Payme sinov
    # kaliti) o'chiriladi. Standart qiymat ataylab "production" — sozlash unutilgan
    # muhit xavfsiz tomonga og'ishi kerak, aksincha emas.
    environment: str = "production"

    # Backend nginx ortida `/api/` da turadi va nginx prefiksni kesib tashlaydi,
    # ya'ni ilova `/auth/login` ni ko'radi. Lekin brauzer uchun manzil
    # `/api/auth/login`. Shu farqni bilmasa, Swagger sahifasi o'z sxemasini
    # `/openapi.json` dan qidiradi va topa olmaydi — u yerda frontend turadi.
    # Lokal ishga tushirishda backend to'g'ridan-to'g'ri ochiladi, shuning uchun
    # standart qiymat bo'sh.
    root_path: str = ""

    database_url: str = "postgresql+asyncpg://pipookids:pipookids@localhost:5432/pipookids"
    redis_url: str = "redis://localhost:6379/0"

    jwt_secret_key: str = INSECURE_JWT_SECRET_DEFAULT
    jwt_algorithm: str = "HS256"
    access_token_expire_minutes: int = 30
    # Sessiya bir soat TEGILMAGANDAN keyin tugaydi.
    #
    # Bu — kutish muddati, umr emas: har safar access token yangilanganda yangi
    # refresh token ham beriladi, ya'ni ishlab o'tirgan odam chiqarib
    # yuborilmaydi. Soat faqat hech narsa qilinmaganda yuradi.
    #
    # Ilgari bu bir kun edi va u umr sifatida ishlardi: admin brauzerni yopib,
    # bir necha soatdan keyin qaytsa, hech narsa so'ralmay kirib ketaverardi.
    # Kirishning o'zi kuchli (parol + pochtaga kelgan kod), lekin undan keyingi
    # bir sutka davomida o'sha qurilmani qo'lga kiritgan har kim admin
    # huquqlariga ega bo'lardi — bog'chaning butun ma'lumoti va puli.
    #
    # Ota-onalar buni sezmaydi — ular botdagi "Open" orqali Telegram imzosi
    # bilan avtomatik qayta kiradi.
    refresh_token_expire_hours: int = 1

    # Refresh token brauzerga httpOnly cookie sifatida beriladi — JavaScript uni
    # o'qiy olmasin. Nom sozlanmaydi, faqat xavfsizlik bayroqlari muhitga qarab
    # o'zgaradi (lokal dev HTTPS'siz ishlaydi).
    refresh_cookie_name: str = "pipookids_refresh"

    # Bog'chaning nomi — Telegram xabarlari, emaillar va xato ogohlantirishlarida
    # ishlatiladi. Har bog'cha o'z nomi bilan sotiladi.
    brand_name: str = "PipooKids"

    telegram_bot_token: str = ""
    telegram_bot_username: str = ""
    frontend_base_url: str = "https://pipookids.com"

    # Bo'sh bo'lsa bot polling rejimida ishlaydi (lokal ishga tushirish uchun
    # shu qulay — tashqaridan kirish mumkin bo'lgan manzil talab qilinmaydi).
    # To'ldirilsa webhook rejimi yoqiladi: Telegram yangilanishlarni o'zi
    # yuboradi, bot esa doimiy so'rab turmaydi.
    #
    # Qiymat maxfiy: Telegram uni har so'rovda `X-Telegram-Bot-Api-Secret-Token`
    # sarlavhasida qaytaradi va bot shu orqali so'rov haqiqatan Telegram'dan
    # kelganini tekshiradi. Aks holda manzilni bilgan har kim botga soxta
    # yangilanish yubora olardi.
    telegram_webhook_secret: str = ""
    telegram_webhook_port: int = 8080

    # Brauzerdan so'rov yuborishga ruxsat etilgan manzillar (vergul bilan).
    # Har bog'cha o'z domenida ishlagani uchun bu ro'yxat kodda emas, .env da
    # bo'lishi shart — aks holda yangi domen CORS tomonidan bloklanadi.
    cors_origins: str = "http://localhost:3000,http://localhost:3001"

    otp_expire_minutes: int = 5

    payme_merchant_id: str = ""
    payme_key: str = ""
    payme_test_key: str = ""
    payme_checkout_base_url: str = "https://checkout.paycom.uz"

    admin_alert_chat_id: str = ""

    resend_api_key: str = ""
    email_from_address: str = "PipooKids <onboarding@resend.dev>"  # brend domeniga moslang

    # Davlat tizimi — nodavlat-bogcha.uz. FAQAT O'QISH uchun: u yerdagi kunlik
    # davomat olinadi va bizniki bilan solishtiriladi. Hech narsa yozilmaydi.
    #
    # Bo'sh qoldirilsa integratsiya butunlay o'chadi — bog'chaning davlat
    # tizimida hisobi bo'lmasligi ham mumkin, va u holda tizim shusiz ham
    # to'liq ishlayveradi.
    nodavlat_api_url: str = "https://api.nodavlat-bogcha.uz"
    nodavlat_username: str = ""
    nodavlat_password: str = ""
    # Bog'chaning davlat tizimidagi raqamlari. Ularni saytda davomat sahifasini
    # ochib, brauzer manzilidan ko'chiriladi: `mtt=`, `reg=`, `dist=`.
    nodavlat_mtt_id: str = ""
    nodavlat_region_id: str = ""
    nodavlat_district_id: str = ""

    @field_validator("jwt_secret_key")
    @classmethod
    def validate_jwt_secret_key(cls, value: str) -> str:
        if value == INSECURE_JWT_SECRET_DEFAULT or len(value) < 16:
            raise ValueError(
                "JWT_SECRET_KEY standart yoki xavfsiz bo'lmagan qiymatda qolib ketgan — "
                "backend/.env faylida tasodifiy, kamida 16 belgili maxfiy qiymat o'rnating"
            )
        return value

    @property
    def is_production(self) -> bool:
        return self.environment.strip().lower() == "production"

    @property
    def cors_origin_list(self) -> list[str]:
        """CORS ro'yxati. frontend_base_url har doim qo'shiladi — bog'chaning
        o'z domeni sozlashda unutilib qolmasligi uchun."""
        origins = {origin.strip() for origin in self.cors_origins.split(",") if origin.strip()}
        if self.frontend_base_url:
            origins.add(self.frontend_base_url.rstrip("/"))
        return sorted(origins)

    @property
    def sync_database_url(self) -> str:
        return self.database_url.replace("+asyncpg", "")

    @property
    def nodavlat_enabled(self) -> bool:
        """Davlat tizimidan davomat olinadimi.

        Uchala qiymat ham kerak: hisobsiz kira olmaymiz, `mtt` siz esa qaysi
        bog'chaning davomati so'ralayotgani ma'lum bo'lmaydi. Bittasi tushib
        qolsa integratsiya jim o'chadi — yarim sozlangan holatda so'rov yuborib,
        har kuni log'ni xato bilan to'ldirgandan ko'ra shu afzal.
        """
        return bool(self.nodavlat_username and self.nodavlat_password and self.nodavlat_mtt_id)


settings = Settings()
