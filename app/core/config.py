"""
app/core/config.py
------------------
Application settings loaded from environment variables / .env file.
All other modules import from here — never read os.environ directly.
"""

from functools import lru_cache
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    # ── Application ────────────────────────────────────────────────────────
    APP_NAME: str = "Content AI Service"
    APP_VERSION: str = "1.0.0"
    APP_ENV: str = "development"          # development | staging | production

    # ── Security ───────────────────────────────────────────────────────────
    SECRET_KEY: str = "change-me-in-production"   # HS256 JWT signing key

    # ── Google Gemini ──────────────────────────────────────────────────────
    GEMINI_API_KEY: str = ""

    # ── Redis ──────────────────────────────────────────────────────────────
    REDIS_URL: str = "redis://localhost:6379/0"

    # ── Token expiry ───────────────────────────────────────────────────────
    # Set to 0 for non-expiring tokens (omits 'exp' claim from JWT)
    TOKEN_EXPIRY_SECONDS: int = 86400     # 24 hours

    # ── Chat session ───────────────────────────────────────────────────────
    SESSION_TTL_SECONDS: int = 1800       # 30 minutes inactivity timeout

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=True,
        extra="ignore",
    )


@lru_cache
def get_settings() -> Settings:
    """
    Return a cached Settings singleton.
    Use FastAPI Depends(get_settings) to inject into route handlers.
    """
    return Settings()
