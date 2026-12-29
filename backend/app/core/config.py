"""Application settings loaded safely from environment variables."""

from functools import lru_cache
import os
from urllib.parse import urlparse

from pydantic import field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

_WEAK_SECRET_PREFIXES = ("dev_only", "change_me", "example", "secret", "default", "test_secret")


def normalize_database_url(url: str) -> str:
    """Ensure managed PostgreSQL URLs (e.g. Render postgres://) use psycopg3."""
    cleaned = url.strip()
    if cleaned.startswith("postgres://"):
        return "postgresql+psycopg://" + cleaned[len("postgres://") :]
    if cleaned.startswith("postgresql://"):
        return "postgresql+psycopg://" + cleaned[len("postgresql://") :]
    return cleaned


class Settings(BaseSettings):
    """Runtime configuration for Dalil API."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    APP_NAME: str = "Dalil API"
    APP_ENV: str = "development"
    APP_VERSION: str = "0.1.0"
    API_V1_PREFIX: str = "/api/v1"

    DATABASE_URL: str = "sqlite:///./dalil_local.db"
    CORS_ORIGINS: str = "http://localhost:5173,http://localhost:3000"

    JWT_SECRET_KEY: str = ""
    JWT_ISSUER: str = "dalil-api"
    JWT_AUDIENCE: str = "dalil-clients"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 15
    REFRESH_TOKEN_EXPIRE_DAYS: int = 7

    RATE_LIMIT_AUTH_PER_MINUTE: int = 10
    RATE_LIMIT_AI_PER_MINUTE: int = 10
    TRUST_PROXY_HEADERS: bool = False

    ADMIN_EMAIL: str = ""
    ADMIN_PASSWORD: str = ""
    ADMIN_FULL_NAME: str = "Dalil Admin"

    ENABLE_SCHEDULED_CHECKS: bool = False
    HEALTH_CHECK_INTERVAL_SECONDS: int = 3600
    HEALTH_CHECK_TIMEOUT_SECONDS: float = 8.0
    MAX_CHECK_RESPONSE_BYTES: int = 1_048_576  # 1 MiB cap for Proof checks
    GITHUB_TOKEN: str = ""

    GEMINI_API_KEY: str = ""
    GEMINI_MODEL: str = "gemini-2.5-flash"
    GEMINI_DAILY_CALL_LIMIT: int = 100
    GEMINI_MAX_INPUT_CHARS: int = 4000
    GEMINI_MAX_OUTPUT_TOKENS: int = 1024
    GEMINI_TIMEOUT_SECONDS: float = 15.0
    LLM_LOG_PATH: str = "logs/llm_calls.jsonl"
    MCP_LOG_PATH: str = "logs/mcp_calls.jsonl"

    GOOGLE_CLIENT_ID: str = ""
    GOOGLE_CLIENT_SECRET: str = ""
    GITHUB_CLIENT_ID: str = ""
    GITHUB_CLIENT_SECRET: str = ""
    OAUTH_ALLOWED_REDIRECT_URIS: str = (
        "http://localhost:5173/auth/callback/google,"
        "http://localhost:5173/auth/callback/github"
    )
    MCP_ALLOWED_HOSTS: str = ""
    REDIS_URL: str = ""
    FRONTEND_BASE_URL: str = "http://localhost:5173"
    COOKIE_SAMESITE: str = "lax"
    REQUIRE_VERIFIED_EMAIL_FOR_WRITES: bool = False
    SMTP_HOST: str = ""
    SMTP_PORT: int = 587
    SMTP_USER: str = ""
    SMTP_PASSWORD: str = ""
    SMTP_FROM: str = "no-reply@dalil.tn"
    SMTP_USE_TLS: bool = True
    EMAIL_OUTBOX_PATH: str = "logs/email_outbox.jsonl"

    @field_validator("COOKIE_SAMESITE", mode="before")
    @classmethod
    def _validate_cookie_samesite(cls, value: object) -> str:
        normalized = str(value or "lax").strip().lower()
        if normalized not in ("lax", "strict", "none"):
            return "lax"
        return normalized

    @field_validator("DATABASE_URL", mode="before")
    @classmethod
    def _normalize_db_url(cls, value: object) -> object:
        if isinstance(value, str):
            return normalize_database_url(value)
        return value

    @property
    def mcp_allowed_hosts_list(self) -> list[str]:
        """Allow explicit MCP Host headers plus Render's RENDER_EXTERNAL_HOSTNAME."""
        hosts = [
            host.strip()
            for host in self.MCP_ALLOWED_HOSTS.split(",")
            if host.strip()
        ]
        render_host = os.environ.get("RENDER_EXTERNAL_HOSTNAME", "").strip()
        if render_host and render_host not in hosts:
            hosts.append(render_host)
        return hosts

    @property
    def oauth_allowed_redirect_uris_list(self) -> list[str]:
        """Parse allowed exact OAuth redirect URIs."""
        return [
            uri.strip()
            for uri in self.OAUTH_ALLOWED_REDIRECT_URIS.split(",")
            if uri.strip()
        ]

    @property
    def cors_origins_list(self) -> list[str]:
        """Parse comma-separated CORS origins into a clean list."""
        return [origin.strip() for origin in self.CORS_ORIGINS.split(",") if origin.strip()]

    def validate_security_settings(self) -> None:
        """Refuse to start in any environment with missing, weak, or example secrets."""
        secret = self.JWT_SECRET_KEY.strip()
        if (
            not secret
            or len(secret) < 32
            or secret.lower().startswith(_WEAK_SECRET_PREFIXES)
        ):
            raise RuntimeError(
                "JWT_SECRET_KEY must be configured with at least 32 non-default characters."
            )

        if self.DATABASE_URL.startswith("postgresql"):
            parsed = urlparse(self.DATABASE_URL)
            db_pass = (parsed.password or "").strip()
            if (
                not db_pass
                or len(db_pass) < 8
                or db_pass.lower().startswith(_WEAK_SECRET_PREFIXES)
                or db_pass.lower() == "dalil_dev_password"
            ):
                raise RuntimeError(
                    "PostgreSQL DATABASE_URL must include a non-default password of at least 8 characters."
                )


@lru_cache
def get_settings() -> Settings:
    """Return cached application settings instance."""
    return Settings()
