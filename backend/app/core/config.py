from __future__ import annotations

from functools import lru_cache
from typing import Literal

from pydantic import field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
        case_sensitive=False,
    )

    # Core application
    app_env: Literal["development", "test", "staging", "production"] = "development"
    app_secret: str = "dev-insecure-app-secret-change-in-production-32chars"
    frontend_url: str = "http://localhost:3000"
    backend_url: str = "http://localhost:8000"
    database_url: str = "postgresql+psycopg://buildwitness:buildwitness@postgres:5432/buildwitness"
    redis_url: str = "redis://redis:6379/0"

    # Auth
    auth_secret: str = "dev-insecure-auth-secret-change-in-production-32chars"
    auth_url: str = "http://localhost:3000"
    session_cookie_name: str = "bw_session"
    session_ttl_hours: int = 168

    # Google OAuth 2.0
    google_client_id: str = ""
    google_client_secret: str = ""
    google_oauth_authorize_url: str = "https://accounts.google.com/o/oauth2/v2/auth"
    google_oauth_token_url: str = "https://oauth2.googleapis.com/token"
    google_oauth_userinfo_url: str = "https://openidconnect.googleapis.com/v1/userinfo"

    # Git integrations
    github_client_id: str = ""
    github_client_secret: str = ""
    github_webhook_secret: str = ""
    gitlab_client_id: str = ""
    gitlab_client_secret: str = ""
    bitbucket_client_id: str = ""
    bitbucket_client_secret: str = ""

    # AI providers
    ai_provider: Literal["ollama", "openai", "fallback"] = "ollama"
    ollama_base_url: str = "http://ollama:11434"
    ollama_model: str = "llama3.1"
    openai_base_url: str = "https://api.openai.com/v1"
    openai_api_key: str = ""
    openai_model: str = "gpt-4o-mini"
    ai_request_timeout_seconds: float = 15.0

    # Storage
    storage_provider: Literal["local", "s3"] = "local"
    storage_local_path: str = "/tmp/buildwitness-uploads"
    s3_endpoint: str = ""
    s3_bucket: str = ""
    s3_access_key: str = ""
    s3_secret_key: str = ""

    # Billing
    billing_provider: Literal["none", "stripe"] = "none"
    billing_secret_key: str = ""
    billing_webhook_secret: str = ""

    # Security & Logging
    encryption_key: str = ""
    log_level: str = "INFO"
    cors_origins: str = "http://localhost:3000,http://localhost:80,http://localhost"

    @field_validator("database_url", mode="before")
    @classmethod
    def normalize_database_url(cls, value: str) -> str:
        if isinstance(value, str) and value.startswith("postgresql://"):
            return value.replace("postgresql://", "postgresql+psycopg://", 1)
        return value

    @property
    def cors_origin_list(self) -> list[str]:
        return [origin.strip() for origin in self.cors_origins.split(",") if origin.strip()]

    @property
    def google_oauth_configured(self) -> bool:
        return bool(self.google_client_id.strip() and self.google_client_secret.strip())

    @property
    def github_oauth_configured(self) -> bool:
        return bool(self.github_client_id.strip() and self.github_client_secret.strip())

    @property
    def is_production(self) -> bool:
        return self.app_env == "production"


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    return Settings()
