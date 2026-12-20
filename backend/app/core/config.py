"""Application configuration and environment validation."""

from __future__ import annotations

import os
from functools import lru_cache
from pathlib import Path
from typing import List

from pydantic import field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


BASE_DIR = Path(__file__).resolve().parents[2]


class Settings(BaseSettings):
    """Typed application settings loaded from environment variables."""

    model_config = SettingsConfigDict(
        env_file=str(BASE_DIR / ".env"),
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    app_env: str = "development"
    app_name: str = "RERA AUDITOR AI"
    app_secret_key: str = "dev-only-insecure-app-secret-change-in-prod"
    internal_api_secret: str = "dev-only-internal-secret-change-in-prod"

    database_url: str = "postgresql+psycopg://postgres:postgres@127.0.0.1:5432/rera_auditor"

    jwt_secret_key: str = "dev-only-insecure-jwt-secret-change-in-prod"
    jwt_algorithm: str = "HS256"
    access_token_expire_minutes: int = 60

    cors_origins: str = "http://localhost:3000,http://127.0.0.1:3000"

    upload_dir: str = str(BASE_DIR / "uploads")
    report_dir: str = str(BASE_DIR / "generated_reports")
    max_upload_size_mb: int = 50

    object_storage_endpoint: str = ""
    object_storage_bucket: str = ""
    object_storage_access_key: str = ""
    object_storage_secret_key: str = ""

    rate_limit_enabled: bool = True
    rate_limit_per_minute: int = 120
    rate_limit_auth_per_minute: int = 10

    # Comma-separated emails that receive administrator rights when they register
    admin_emails: str = ""

    # Optional second LLM provider for rule extraction / baselines:
    # "groq" (default) or "openai_compatible" (e.g. local llama.cpp server)
    llm_provider: str = "groq"
    llm_base_url: str = ""
    llm_model: str = ""

    groq_api_key: str = ""
    groq_model: str = "llama-3.3-70b-versatile"
    groq_timeout_seconds: float = 20.0

    embedding_provider: str = "local_hash"
    embedding_api_key: str = ""
    embedding_model: str = "BAAI/bge-small-en-v1.5"
    embedding_dimension: int = 384
    embedding_api_url: str = ""

    geocoding_provider: str = "nominatim"
    map_provider_api_key: str = ""
    geocoding_user_agent: str = "RERA-Auditor-AI/1.0"

    @field_validator("database_url", mode="before")
    @classmethod
    def normalize_database_url(cls, value: str) -> str:
        """Normalize postgres:// or postgresql:// URLs to use psycopg v3 driver."""
        if not value:
            raise ValueError("DATABASE_URL must be configured")
        if value.startswith("postgres://"):
            return value.replace("postgres://", "postgresql+psycopg://", 1)
        if value.startswith("postgresql://") and "+psycopg" not in value:
            return value.replace("postgresql://", "postgresql+psycopg://", 1)
        return value

    @property
    def cors_origin_list(self) -> List[str]:
        return [origin.strip() for origin in self.cors_origins.split(",") if origin.strip()]

    @property
    def admin_email_list(self) -> List[str]:
        return [e.strip().lower() for e in self.admin_emails.split(",") if e.strip()]

    @property
    def max_upload_bytes(self) -> int:
        return self.max_upload_size_mb * 1024 * 1024

    @property
    def is_production(self) -> bool:
        return self.app_env.lower() == "production"

    def validate_startup(self) -> List[str]:
        """Validate critical environment settings and ensure storage directories exist."""
        warnings: List[str] = []
        os.makedirs(self.upload_dir, exist_ok=True)
        os.makedirs(self.report_dir, exist_ok=True)

        if self.is_production:
            insecure_defaults = {
                "APP_SECRET_KEY": self.app_secret_key,
                "JWT_SECRET_KEY": self.jwt_secret_key,
                "INTERNAL_API_SECRET": self.internal_api_secret,
            }
            for key, val in insecure_defaults.items():
                if not val or "change-in-prod" in val or "change-me" in val or len(val) < 32:
                    raise RuntimeError(f"Production startup blocked: {key} must be a strong secret (>=32 chars).")
            if "127.0.0.1" in self.database_url or "localhost" in self.database_url:
                warnings.append("DATABASE_URL points to localhost in production environment.")

        if not self.groq_api_key:
            warnings.append("GROQ_API_KEY is not configured; AI explanations and chat will return an unavailable state.")
        if self.embedding_provider in {"openai", "huggingface", "jina"} and not self.embedding_api_key:
            warnings.append(
                f"EMBEDDING_PROVIDER={self.embedding_provider} has no EMBEDDING_API_KEY; "
                "falling back to deterministic offline embeddings."
            )
        return warnings


@lru_cache
def get_settings() -> Settings:
    return Settings()
