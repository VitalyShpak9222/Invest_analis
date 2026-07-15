#!/usr/bin/env python
"""
Fill missing market_data.company_description values for stocks and bonds only.

Run in Docker:
  docker exec -e PYTHONPATH=/app investment-backend-1 python app/scripts/backfill_market_data_descriptions.py
"""
import asyncio
import sys

sys.path.insert(0, "/app")

from sqlalchemy import func, select

from app.database import AsyncSessionLocal
from app.models.market_data import MarketData
from app.models.portfolio import AssetClass
from app.services.company_description_service import (
    apply_company_descriptions_to_db,
    print_wiki_progress_line,
)


CHUNK_SIZE = 40


async def main() -> None:
    async with AsyncSessionLocal() as db:
        result = await db.execute(
            select(MarketData.ticker)
            .where(
                MarketData.asset_class.in_([AssetClass.STOCK, AssetClass.BOND]),
                (MarketData.company_description.is_(None))
                | (func.trim(MarketData.company_description) == ""),
            )
            .order_by(MarketData.ticker.asc())
        )
        tickers = list(result.scalars().all())

    total_all = len(tickers)
    print(f"Stock/bond rows without company description: {total_all}")
    if not tickers:
        return

    print("Progress by ticker (DB metadata -> Wikidata/Wikipedia), then chunk summary.\n")

    def make_progress_cb(chunk_start: int):
        def cb(done_in_batch: int, _batch_total: int, ticker: str) -> None:
            print_wiki_progress_line(chunk_start + done_in_batch, total_all, ticker)

        return cb

    total_updated = 0
    async with AsyncSessionLocal() as db:
        for i in range(0, len(tickers), CHUNK_SIZE):
            chunk = tickers[i : i + CHUNK_SIZE]
            n = await apply_company_descriptions_to_db(
                db,
                chunk,
                concurrency=2,
                progress_callback=make_progress_cb(i),
            )
            print()
            total_updated += n
            print(
                f"  Chunk {i // CHUNK_SIZE + 1}: "
                f"tickers {len(chunk)}, descriptions written: {n} "
                f"(total written: {total_updated})"
            )

    print(f"\nDone. Updated market_data rows: {total_updated}")


if __name__ == "__main__":
    asyncio.run(main())
