"""
Создание таблицы security_daily_prices (дневные котировки MOEX).

Запуск:
  docker exec -e PYTHONPATH=/app investment-backend-1 python app/scripts/create_security_daily_prices_table.py
"""

import asyncio

from app.database import engine, Base
from app.models.market_data import MarketData  # noqa: F401
from app.models.security_daily_price import SecurityDailyPrice  # noqa: F401


async def main() -> None:
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    print("OK: таблица security_daily_prices (и прочие отсутствующие) создана через metadata.create_all.")


if __name__ == "__main__":
    asyncio.run(main())
