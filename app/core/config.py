from typing import Literal
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from pydantic import Field, field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    DATABASE_URL: str = (
        "postgresql+psycopg2://postgres:clinic_dev_password@localhost:5432/clinic"
    )

    SECRET_KEY: str = "change-this-in-.env"
    ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = Field(default=30, gt=0)

    CORS_ALLOWED_ORIGINS: str = "http://localhost:3000"
    ENVIRONMENT: str = "development"

    EMAIL_BACKEND: Literal["mock", "smtp"] = "mock"
    SMTP_HOST: str = "localhost"
    SMTP_PORT: int = Field(default=1025, ge=1, le=65535)
    SMTP_TIMEOUT_SECONDS: float = Field(default=5.0, gt=0)
    SMTP_USER: str = ""
    SMTP_PASSWORD: str = ""
    SMTP_FROM: str = "clinic@example.com"
    SMTP_FROM_NAME: str = "Clinic Appointment Booking"

    CLINIC_TIMEZONE: str = "UTC"
    APPOINTMENT_DURATION_MINUTES: int = Field(default=30, gt=0)

    @field_validator("CLINIC_TIMEZONE")
    @classmethod
    def validate_clinic_timezone(cls, value: str) -> str:
        try:
            ZoneInfo(value)
        except ZoneInfoNotFoundError as exc:
            raise ValueError("CLINIC_TIMEZONE must be a valid IANA timezone") from exc
        return value

    @model_validator(mode="after")
    def require_production_secret(self) -> "Settings":
        if self.ENVIRONMENT == "production" and len(self.SECRET_KEY) < 32:
            raise ValueError("Production requires a SECRET_KEY of at least 32 characters")
        return self

    @property
    def cors_origins_list(self) -> list[str]:
        return [
            origin.strip()
            for origin in self.CORS_ALLOWED_ORIGINS.split(",")
            if origin.strip()
        ]


settings = Settings()
