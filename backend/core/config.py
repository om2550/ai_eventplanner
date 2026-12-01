"""Core configuration and settings for FastAPI backend."""
import os
import secrets
from typing import Optional, List
from pydantic import BaseModel, Field
from dotenv import load_dotenv

load_dotenv()

MIN_JWT_SECRET_LENGTH = 32
_WEAK_JWT_SECRETS = {
    "secret",
    "changeme",
    "password",
    "jwt_secret",
    "supersecret",
    "your-secret-key",
    "your_jwt_secret_here",
    "super-secret-jwt-signing-key-for-ai-event-planner-local-use",
}
_EPHEMERAL_DEV_JWT_SECRET: Optional[str] = None


def is_production_env(app_env: Optional[str] = None) -> bool:
    """Return True when running in production mode."""
    env_val = (app_env or os.getenv("APP_ENV") or os.getenv("ENV") or "development").strip().lower()
    return env_val in ("prod", "production")


def validate_jwt_secret_strength(secret: str) -> str:
    """Validate JWT signing secret entropy and length without logging secret material."""
    cleaned = (secret or "").strip()
    if len(cleaned) < MIN_JWT_SECRET_LENGTH:
        raise RuntimeError(
            f"JWT_SECRET is missing or too weak (minimum {MIN_JWT_SECRET_LENGTH} characters required)."
        )
    if cleaned.lower() in _WEAK_JWT_SECRETS or len(set(cleaned)) < 8:
        raise RuntimeError(
            "JWT_SECRET uses a known placeholder or low-entropy value. Configure a strong random secret."
        )
    return cleaned


def resolve_jwt_secret(raw_secret: Optional[str] = None, app_env: Optional[str] = None) -> str:
    """Resolve JWT secret from environment; fail fast in production if missing or weak."""
    global _EPHEMERAL_DEV_JWT_SECRET
    env_secret = (os.getenv("JWT_SECRET", "") if raw_secret is None else raw_secret).strip()
    if env_secret:
        return validate_jwt_secret_strength(env_secret)

    if is_production_env(app_env):
        raise RuntimeError(
            "JWT_SECRET environment variable must be set to a strong random secret (>=32 chars) in production."
        )

    if _EPHEMERAL_DEV_JWT_SECRET is None:
        _EPHEMERAL_DEV_JWT_SECRET = secrets.token_urlsafe(48)
    return _EPHEMERAL_DEV_JWT_SECRET


class Settings(BaseModel):
    APP_NAME: str = "AI Event Planner API"
    APP_VERSION: str = "1.0.0"
    APP_ENV: str = Field(default_factory=lambda: (os.getenv("APP_ENV") or os.getenv("ENV") or "development").strip().lower())
    API_V1_PREFIX: str = "/api/v1"
    GEMINI_API_KEY: str = Field(default_factory=lambda: os.getenv("GEMINI_API_KEY", "").strip())
    GEMINI_MODEL: str = os.getenv("GEMINI_MODEL", "gemini-3.5-flash-lite").strip() or "gemini-3.5-flash-lite"
    LOG_LEVEL: str = (os.getenv("LOG_LEVEL") or "INFO").strip().upper()
    GOOGLE_MAPS_API_KEY: str = Field(default_factory=lambda: os.getenv("GOOGLE_MAPS_API_KEY", "").strip())
    GOOGLE_MAPS_BROWSER_KEY: str = Field(default_factory=lambda: os.getenv("GOOGLE_MAPS_BROWSER_KEY", "").strip())
    GEMINI_EMBEDDING_MODEL: str = Field(default_factory=lambda: os.getenv("GEMINI_EMBEDDING_MODEL", "gemini-embedding-2").strip())
    CHROMA_PERSIST_DIRECTORY: str = Field(default_factory=lambda: os.getenv("CHROMA_PERSIST_DIRECTORY", "data/chroma").strip())
    CHROMA_COLLECTION_NAME: str = Field(default_factory=lambda: os.getenv("CHROMA_COLLECTION_NAME", "event_planner_knowledge").strip())
    JWT_SECRET: str = Field(default_factory=resolve_jwt_secret)
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 60 * 24  # 24 hours

    # Secure SMTP password-reset email delivery settings
    SMTP_HOST: str = Field(default_factory=lambda: os.getenv("SMTP_HOST", "").strip())
    SMTP_PORT: int = Field(default_factory=lambda: int(os.getenv("SMTP_PORT", "587").strip() or "587"))
    SMTP_USER: str = Field(default_factory=lambda: (os.getenv("SMTP_USER") or os.getenv("SMTP_USERNAME") or "").strip())
    SMTP_PASSWORD: str = Field(default_factory=lambda: os.getenv("SMTP_PASSWORD", "").strip())
    SMTP_FROM_EMAIL: str = Field(default_factory=lambda: os.getenv("SMTP_FROM_EMAIL", "").strip())
    SMTP_USE_TLS: bool = Field(default_factory=lambda: os.getenv("SMTP_USE_TLS", "true").strip().lower() != "false")
    PASSWORD_RESET_URL_BASE: str = Field(
        default_factory=lambda: (os.getenv("PASSWORD_RESET_URL_BASE") or os.getenv("PASSWORD_RESET_BASE_URL") or "").strip()
    )

    # Deployment & CORS settings (configurable via environment; localhost defaults preserved for dev)
    ALLOWED_ORIGINS: str = Field(
        default_factory=lambda: os.getenv(
            "ALLOWED_ORIGINS",
            "http://localhost:8501,http://127.0.0.1:8501,http://localhost:8000,http://127.0.0.1:8000",
        ).strip()
    )
    ENABLE_API_DOCS: Optional[bool] = Field(
        default_factory=lambda: (
            None
            if os.getenv("ENABLE_API_DOCS", "").strip() == ""
            else os.getenv("ENABLE_API_DOCS", "").strip().lower() in ("1", "true", "yes")
        )
    )
    API_HOST: str = Field(default_factory=lambda: os.getenv("API_HOST", "127.0.0.1").strip())
    API_PORT: int = Field(default_factory=lambda: int(os.getenv("API_PORT", "8000").strip() or "8000"))

    # Rate limiting configuration
    RATE_LIMIT_ENABLED: bool = Field(
        default_factory=lambda: os.getenv("RATE_LIMIT_ENABLED", "true").strip().lower() not in ("0", "false", "no")
    )
    RATE_LIMIT_WINDOW_SECONDS: int = Field(
        default_factory=lambda: int(os.getenv("RATE_LIMIT_WINDOW_SECONDS", "60").strip() or "60")
    )
    RATE_LIMIT_AUTH_MAX: int = Field(
        default_factory=lambda: int(os.getenv("RATE_LIMIT_AUTH_MAX", "20").strip() or "20")
    )
    RATE_LIMIT_RESET_MAX: int = Field(
        default_factory=lambda: int(os.getenv("RATE_LIMIT_RESET_MAX", "5").strip() or "5")
    )
    RATE_LIMIT_GENERATE_MAX: int = Field(
        default_factory=lambda: int(os.getenv("RATE_LIMIT_GENERATE_MAX", "15").strip() or "15")
    )
    RATE_LIMIT_RAG_WRITE_MAX: int = Field(
        default_factory=lambda: int(os.getenv("RATE_LIMIT_RAG_WRITE_MAX", "20").strip() or "20")
    )

    @property
    def is_production(self) -> bool:
        return is_production_env(self.APP_ENV)

    @property
    def docs_enabled(self) -> bool:
        if self.ENABLE_API_DOCS is not None:
            return self.ENABLE_API_DOCS
        return not self.is_production

    @property
    def cors_origins(self) -> List[str]:
        return [o.strip().rstrip("/") for o in self.ALLOWED_ORIGINS.split(",") if o.strip()]

    def validate_security(self) -> None:
        """Validate critical security settings before serving requests."""
        if self.is_production:
            raw_env_secret = os.getenv("JWT_SECRET", "").strip()
            validate_jwt_secret_strength(raw_env_secret)
        validate_jwt_secret_strength(self.JWT_SECRET)


settings = Settings()
