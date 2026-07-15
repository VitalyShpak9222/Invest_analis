#!/usr/bin/env python
"""
Rebuild market_data.company_description for stocks and bonds only.

The script clears descriptions for every row first, then repopulates only
MarketData rows with asset_class stock or bond.

Run in Docker:
  docker exec -e PYTHONPATH=/app investment-backend-1 python app/scripts/rebuild_all_company_descriptions.py
"""
import asyncio
import sys

sys.path.insert(0, "/app")

from sqlalchemy import select

from app.database import AsyncSessionLocal
from app.models.market_data import MarketData
from app.models.portfolio import AssetClass
from app.services.company_description_service import (
    apply_company_descriptions_to_db,
    print_wiki_progress_line,
)


CHUNK_SIZE = 35


async def main() -> None:
    async with AsyncSessionLocal() as db:
        total_result = await db.execute(select(MarketData.id))
        total_rows = len(total_result.scalars().all())
        print(f"Total market_data rows: {total_rows}")
        if total_rows == 0:
            print("Nothing to process.")
            return

        print("Step 1: clearing company_description for all asset classes...")
        rows_result = await db.execute(select(MarketData))
        for row in rows_result.scalars().all():
            row.company_description = None
        await db.commit()
        print("  Done.")

        result = await db.execute(
            select(MarketData.ticker)
            .where(MarketData.asset_class.in_([AssetClass.STOCK, AssetClass.BOND]))
            .order_by(MarketData.ticker.asc())
        )
        tickers = list(result.scalars().all())

    total_all = len(tickers)
    print(
        f"Step 2: loading descriptions for {total_all} stock/bond tickers "
        f"(chunks of {CHUNK_SIZE}).\n"
    )

    def make_progress_cb(chunk_start: int):
        def cb(done_in_batch: int, _batch_total: int, ticker: str) -> None:
            print_wiki_progress_line(chunk_start + done_in_batch, total_all, ticker)

        return cb

    total_written = 0
    chunks_done = 0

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
            total_written += n
            chunks_done += 1
            print(
                f"  Chunk {chunks_done}: tickers {len(chunk)}, "
                f"descriptions written: {n} (total: {total_written})"
            )

    print(
        f"Done. Processed stock/bond tickers: {len(tickers)}, "
        f"successfully written company_description: {total_written}."
    )


if __name__ == "__main__":
    asyncio.run(main())
