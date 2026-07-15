import os
from pydantic_settings import BaseSettings
from functools import lru_cache


class Settings(BaseSettings):
    # App
    APP_NAME: str = "Investment Analysis Service"
    DEBUG: bool = True
    
    # Database
    DATABASE_URL: str = os.getenv(
        "DATABASE_URL", 
        "postgresql+asyncpg://postgres:postgres@db:5432/investments"
    )
    
    # JWT
    SECRET_KEY: str = os.getenv(
        "SECRET_KEY", 
        "your-super-secret-key-change-in-production-2024"
    )
    ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 30
    REFRESH_TOKEN_EXPIRE_DAYS: int = 7
    
    # MOEX API
    MOEX_BASE_URL: str = "https://iss.moex.com/iss"
    MOEX_TIMEOUT: int = 30
    
    # Cache
    CACHE_TTL_SECONDS: int = 3600
    
    # Redis
    REDIS_URL: str = os.getenv("REDIS_URL", "redis://redis:6379/0")

    # Frontend (ссылка в письме подтверждения email)
    FRONTEND_URL: str = os.getenv("FRONTEND_URL", "http://localhost:5173")

    # SMTP (если SMTP_HOST пустой — письма не отправляются, в DEBUG в лог пишется ссылка)
    SMTP_HOST: str = os.getenv("SMTP_HOST", "")
    SMTP_PORT: int = int(os.getenv("SMTP_PORT", "587"))
    SMTP_USER: str = os.getenv("SMTP_USER", "")
    SMTP_PASSWORD: str = os.getenv("SMTP_PASSWORD", "")
    SMTP_FROM: str = os.getenv("SMTP_FROM", "noreply@localhost")
    SMTP_USE_TLS: bool = os.getenv("SMTP_USE_TLS", "true").lower() in ("1", "true", "yes")
    # Порт 465: SMTP_USE_SSL=true, SMTP_USE_TLS игнорируется при SSL
    SMTP_USE_SSL: bool = os.getenv("SMTP_USE_SSL", "false").lower() in ("1", "true", "yes")
    EMAIL_VERIFICATION_EXPIRE_HOURS: int = int(os.getenv("EMAIL_VERIFICATION_EXPIRE_HOURS", "48"))

    # Поэтапная синхронизация MOEX → БД; время суток в часовом поясе Europe/Moscow (МСК), формат ЧЧ:ММ
    DATA_SYNC_ENABLED: bool = os.getenv("DATA_SYNC_ENABLED", "false").lower() in ("1", "true", "yes")
    DATA_SYNC_AT: str = os.getenv("DATA_SYNC_AT", "00:00")
    # Ручной запуск POST /api/maintenance/moex-full-sync: заголовок X-MOEX-Sync-Token (если пусто — только JWT)
    DATA_SYNC_MANUAL_SECRET: str = os.getenv("DATA_SYNC_MANUAL_SECRET", "")
    
    class Config:
        env_file = ".env"
        extra = "allow"


@lru_cache()
def get_settings() -> Settings:
    return Settings()


settings = get_settings()
