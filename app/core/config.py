"""Centralised, type-safe application settings.

All configuration is read from environment variables (or a local ``.env``
file) so the very same code runs unchanged on a laptop or in the cloud.
"""

from __future__ import annotations

from functools import lru_cache
from typing import Literal

from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env", env_file_encoding="utf-8", extra="ignore"
    )

    # ---- Core ----
    secret_key: str = Field(default="dev-insecure-change-me", min_length=8)
    environment: Literal["development", "production"] = "development"
    debug: bool = True

    # ---- Clinic branding ----
    clinic_name: str = "Narayani Dental Clinic"
    clinic_address: str = "123 Smile Street, Your City"
    clinic_phone: str = "+91-00000-00000"
    clinic_email: str = "contact@narayanidental.example"

    # ---- Database ----
    database_url: str = "sqlite:///./data/clinic.db"

    # ---- Auth ----
    access_token_expire_minutes: int = 720
    cookie_secure: bool = False
    algorithm: str = "HS256"

    # ---- First admin (seed) ----
    first_admin_name: str = "Clinic Admin"
    first_admin_email: str = "admin@narayanidental.example"
    first_admin_password: str = "ChangeMe!2026"

    # ---- Storage ----
    storage_backend: Literal["local", "s3"] = "local"
    storage_local_dir: str = "./storage"
    max_upload_mb: int = 25
    s3_bucket: str = ""
    s3_region: str = ""
    s3_endpoint_url: str = ""
    s3_access_key: str = ""
    s3_secret_key: str = ""

    # ---- AI ----
    ai_default_provider: Literal["anthropic", "openai", "perplexity", "null"] = "null"
    anthropic_api_key: str = ""
    anthropic_model: str = "claude-opus-4-8"
    openai_api_key: str = ""
    openai_model: str = "gpt-4o"
    perplexity_api_key: str = ""
    perplexity_model: str = "sonar"

    # ---- Messaging ----
    messaging_backend: Literal["console", "smtp", "twilio"] = "console"
    smtp_host: str = ""
    smtp_port: int = 587
    smtp_user: str = ""
    smtp_password: str = ""
    smtp_from: str = ""
    twilio_account_sid: str = ""
    twilio_auth_token: str = ""
    twilio_from: str = ""

    # ---- CORS ----
    cors_origins: str = ""

    @field_validator("cors_origins")
    @classmethod
    def _strip(cls, v: str) -> str:
        return v.strip()

    @property
    def cors_origin_list(self) -> list[str]:
        return [o.strip() for o in self.cors_origins.split(",") if o.strip()]

    @property
    def is_production(self) -> bool:
        return self.environment == "production"

    @property
    def max_upload_bytes(self) -> int:
        return self.max_upload_mb * 1024 * 1024


@lru_cache
def get_settings() -> Settings:
    """Cached singleton so the ``.env`` file is parsed only once."""
    return Settings()


settings = get_settings()
