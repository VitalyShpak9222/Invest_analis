#!/usr/bin/env python
"""
Расширяет market_data.name до VARCHAR(512) для полного наименования (SECNAME с MOEX).

Запуск (PostgreSQL):
  docker exec -e PYTHONPATH=/app investment-backend-1 python app/scripts/alter_market_data_name_512.py
"""
import asyncio
from sqlalchemy import text

from app.database import engine


async def main() -> None:
    print("ALTER market_data.name → VARCHAR(512)...")
    async with engine.begin() as conn:
        await conn.execute(
            text(
                """
                ALTER TABLE market_data
                ALTER COLUMN name TYPE VARCHAR(512)
                """
            )
        )
    print("Готово.")


if __name__ == "__main__":
    asyncio.run(main())
