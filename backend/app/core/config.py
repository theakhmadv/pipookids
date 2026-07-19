from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    database_url: str = "postgresql+asyncpg://pipookids:pipookids@localhost:5432/pipookids"
    redis_url: str = "redis://localhost:6379/0"

    jwt_secret_key: str = "change-me-in-production"
    jwt_algorithm: str = "HS256"
    access_token_expire_minutes: int = 30
    refresh_token_expire_days: int = 30

    telegram_bot_token: str = ""
    telegram_bot_username: str = ""

    otp_expire_minutes: int = 5

    payme_merchant_id: str = ""
    payme_key: str = ""
    payme_checkout_base_url: str = "https://checkout.paycom.uz"

    admin_alert_chat_id: str = ""

    @property
    def sync_database_url(self) -> str:
        return self.database_url.replace("+asyncpg", "")


settings = Settings()
