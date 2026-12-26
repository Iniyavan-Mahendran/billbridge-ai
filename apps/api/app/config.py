"""Application configuration with strict production safety guards."""

from functools import lru_cache
from typing import Literal

from pydantic import field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=(".env", "../../.env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    environment: Literal["development", "staging", "test", "production"] = "development"
    log_level: str = "INFO"
    app_base_url: str = "http://localhost:3000"
    api_base_url: str = "http://localhost:8000"
    cors_origins: str = "http://localhost:3000"
    admin_metrics_secret: str = "dev-admin-secret-change-me"
    file_retention_hours: int = 24
    max_upload_bytes: int = 10 * 1024 * 1024  # 10 MB

    # Database: SQLite for local dev/tests; Neon/Supabase Postgres+pgvector in prod
    database_url: str = "sqlite:///./billbridge_dev.db"

    # Auth
    supabase_url: str = ""
    supabase_jwt_secret: str = ""
    allow_demo_auth: bool = True

    # AI Providers
    gemini_api_key: str = ""
    gemini_model: str = "gemini-2.5-flash"
    openai_api_key: str = ""
    openai_model: str = "gpt-4o-mini"
    llm_timeout_seconds: float = 30.0
    llm_max_retries: int = 2
    enable_demo_extraction: bool = True
    prompt_version: str = "inv-extract-v1.0"

    # Rate limits
    trial_daily_limit: int = 5
    trial_max_pages: int = 3

    # Billing (Razorpay behind pluggable BillingProvider interface)
    billing_provider: Literal["razorpay", "mor_stub"] = "razorpay"
    razorpay_key_id: str = ""
    razorpay_key_secret: str = ""
    razorpay_webhook_secret: str = ""
    razorpay_plan_starter_id: str = ""
    razorpay_plan_pro_id: str = ""

    # Email & Observability
    resend_api_key: str = ""
    resend_from_email: str = "hello@billbridge.example"
    sentry_dsn: str = ""

    @property
    def cors_origin_list(self) -> list[str]:
        return [o.strip() for o in self.cors_origins.split(",") if o.strip()]

    @property
    def is_production(self) -> bool:
        return self.environment == "production"

    @field_validator("database_url")
    @classmethod
    def normalize_postgres_url(cls, value: str) -> str:
        # Railway/Render sometimes provide postgres:// or postgresql:// URLs.
        if value.startswith("postgres://"):
            return value.replace("postgres://", "postgresql+psycopg://", 1)
        if value.startswith("postgresql://") and "+psycopg" not in value:
            return value.replace("postgresql://", "postgresql+psycopg://", 1)
        return value

    def validate_production_guards(self) -> None:
        """Fail fast at boot if insecure dev defaults leak into production."""
        if not self.is_production:
            return
        errors: list[str] = []
        if self.allow_demo_auth:
            errors.append("ALLOW_DEMO_AUTH must be false in production.")
        if self.enable_demo_extraction:
            errors.append("ENABLE_DEMO_EXTRACTION must be false in production.")
        if self.database_url.startswith("sqlite"):
            errors.append("DATABASE_URL must point to PostgreSQL in production.")
        if not self.supabase_jwt_secret:
            errors.append("SUPABASE_JWT_SECRET is required in production.")
        if not (self.gemini_api_key or self.openai_api_key):
            errors.append(
                "At least one LLM key (GEMINI_API_KEY or OPENAI_API_KEY) is required in production."
            )
        if self.admin_metrics_secret == "dev-admin-secret-change-me":
            errors.append("ADMIN_METRICS_SECRET must be rotated for production.")
        if errors:
            raise RuntimeError("Production safety check failed: " + " | ".join(errors))


@lru_cache
def get_settings() -> Settings:
    return Settings()
