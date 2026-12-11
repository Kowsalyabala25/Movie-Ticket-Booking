from functools import lru_cache
from typing import List
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    APP_NAME: str = "CineWave"
    ENVIRONMENT: str = "development"
    DEBUG: bool = False
    FRONTEND_URL: str = "http://localhost:5173"
    BACKEND_URL: str = "http://localhost:8000"
    CORS_ORIGINS: str = "http://localhost:5173,http://127.0.0.1:5173"

    DATABASE_URL: str = "postgresql+psycopg://postgres:postgres@localhost:5432/cinewave"

    JWT_SECRET_KEY: str = "change-me-in-production-use-64-char-secret"
    JWT_ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 60
    REFRESH_TOKEN_EXPIRE_DAYS: int = 7
    QR_SIGNING_SECRET: str = "change-me-in-production-qr-signing-secret"
    BOOTSTRAP_SECRET: str = ""

    RAZORPAY_KEY_ID: str = ""
    RAZORPAY_KEY_SECRET: str = ""
    RAZORPAY_WEBHOOK_SECRET: str = ""

    SMTP_HOST: str = ""
    SMTP_PORT: int = 587
    SMTP_USER: str = ""
    SMTP_PASSWORD: str = ""
    SMTP_FROM_EMAIL: str = "tickets@cinewave.in"
    SMTP_FROM_NAME: str = "CineWave Tickets"
    SMTP_USE_TLS: bool = True

    SMS_PROVIDER: str = "msg91"
    MSG91_AUTH_KEY: str = ""
    MSG91_SENDER_ID: str = "CINEWV"
    MSG91_OTP_TEMPLATE_ID: str = ""
    MSG91_BOOKING_TEMPLATE_ID: str = ""

    TWILIO_ACCOUNT_SID: str = ""
    TWILIO_AUTH_TOKEN: str = ""
    TWILIO_FROM_NUMBER: str = ""

    SEAT_LOCK_MINUTES: int = 10
    SEAT_LOCK_CLEANUP_INTERVAL_SECONDS: int = 60
    ENABLE_BACKGROUND_CLEANUP: bool = True

    OTP_RESEND_COOLDOWN_SECONDS: int = 60
    OTP_HOURLY_LIMIT_PER_TARGET: int = 5
    AUTH_RATE_LIMIT_PER_MINUTE: int = 30

    LOG_LEVEL: str = "INFO"
    LOG_FORMAT: str = "text"

    @property
    def cors_origins_list(self) -> List[str]:
        return [o.strip() for o in self.CORS_ORIGINS.split(",") if o.strip()]

    @property
    def is_razorpay_configured(self) -> bool:
        return bool(self.RAZORPAY_KEY_ID and self.RAZORPAY_KEY_SECRET)

    @property
    def is_smtp_configured(self) -> bool:
        return bool(self.SMTP_HOST and self.SMTP_USER and self.SMTP_PASSWORD)

    @property
    def is_sms_configured(self) -> bool:
        if self.SMS_PROVIDER == "msg91":
            return bool(self.MSG91_AUTH_KEY)
        if self.SMS_PROVIDER == "twilio":
            return bool(self.TWILIO_ACCOUNT_SID and self.TWILIO_AUTH_TOKEN and self.TWILIO_FROM_NUMBER)
        return False


@lru_cache
def get_settings() -> Settings:
    return Settings()
