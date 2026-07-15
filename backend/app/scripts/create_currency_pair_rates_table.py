#!/usr/bin/env python
"""Создать таблицу currency_pair_rates, если её ещё нет."""
import asyncio
import sys

sys.path.insert(0, "/app")

from app.database import engine  # noqa: E402
from app.models.currency_pair_rate import CurrencyPairRate  # noqa: E402


async def main():
    async with engine.begin() as conn:
        await conn.run_sync(CurrencyPairRate.__table__.create, checkfirst=True)
    print("Table currency_pair_rates is ready.")


if __name__ == "__main__":
    asyncio.run(main())
