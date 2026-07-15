#!/usr/bin/env python
"""Создать таблицу portfolio_free_funds_entries, если её ещё нет."""
import asyncio
import sys

sys.path.insert(0, "/app")

from app.database import engine  # noqa: E402
from app.models.portfolio_free_funds_entry import PortfolioFreeFundsEntry  # noqa: E402


async def main():
    async with engine.begin() as conn:
        await conn.run_sync(PortfolioFreeFundsEntry.__table__.create, checkfirst=True)
    print("Table portfolio_free_funds_entries is ready.")


if __name__ == "__main__":
    asyncio.run(main())
