from sqlalchemy import text
from sqlalchemy.ext.asyncio import create_async_engine, AsyncSession, async_sessionmaker
from sqlalchemy.orm import declarative_base
from sqlalchemy.ext.asyncio import AsyncConnection

from app.config import settings

engine = create_async_engine(
    settings.DATABASE_URL,
    echo=settings.DEBUG,
    pool_pre_ping=True,
    pool_size=10,
    max_overflow=20,
)

AsyncSessionLocal = async_sessionmaker(
    engine,
    class_=AsyncSession,
    expire_on_commit=False,
    autocommit=False,
    autoflush=False,
)

Base = declarative_base()


async def get_db():
    async with AsyncSessionLocal() as session:
        try:
            yield session
        finally:
            await session.close()


async def _ensure_user_email_verification_columns(conn: AsyncConnection) -> None:
    """create_all не добавляет колонки в уже существующую таблицу users — только для PostgreSQL."""
    if "postgresql" not in settings.DATABASE_URL.lower():
        return
    for stmt in (
        "ALTER TABLE users ADD COLUMN IF NOT EXISTS verification_token VARCHAR(255)",
        "ALTER TABLE users ADD COLUMN IF NOT EXISTS verification_token_expires TIMESTAMP WITH TIME ZONE",
        "CREATE INDEX IF NOT EXISTS ix_users_verification_token ON users (verification_token)",
    ):
        await conn.execute(text(stmt))


async def init_db():
    import app.models  # noqa: F401 — регистрация всех моделей в Base.metadata (в т.ч. security_daily_prices)

    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
        await _ensure_user_email_verification_columns(conn)