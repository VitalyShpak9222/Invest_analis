#!/usr/bin/env python
"""
Загрузка выплат по фондам (ETF, ПИФ) с API MOEX в таблицу payments.
Запуск: docker exec -e PYTHONPATH=/app investment-backend-1 python app/scripts/load_fund_payments.py
"""
import asyncio
import json
import sys
from datetime import datetime
from typing import List, Optional, Tuple

sys.path.insert(0, "/app")

import aiohttp
from sqlalchemy import select

from app.database import AsyncSessionLocal
from app.models.market_data import MarketData
from app.models.payments import Currency, Payment, PaymentType
from app.models.portfolio import AssetClass
from app.services.sync_progress_reporter import SyncProgressReporter

MOEX_BASE_URL = "https://iss.moex.com/iss"
REQUEST_TIMEOUT = aiohttp.ClientTimeout(total=30)
RETRIES = 3


def parse_date(date_str):
    if not date_str:
        return None
    try:
        if " " in date_str:
            return datetime.strptime(date_str, "%Y-%m-%d %H:%M:%S")
        return datetime.strptime(date_str, "%Y-%m-%d")
    except ValueError:
        return None


async def fetch_json(session: aiohttp.ClientSession, url: str):
    for attempt in range(RETRIES):
        try:
            async with session.get(url, timeout=REQUEST_TIMEOUT) as response:
                if response.status == 200:
                    return await response.json()
        except Exception:
            pass
        await asyncio.sleep(1 + attempt)
    return None


async def ensure_currency(session, currency_code: str):
    if not currency_code:
        currency_code = "RUB"
    result = await session.execute(select(Currency).where(Currency.code == currency_code))
    currency = result.scalar_one_or_none()
    if not currency:
        currency = Currency(code=currency_code, name=currency_code, symbol=currency_code)
        session.add(currency)
        await session.flush()
    return currency


async def get_funds_from_db(session) -> List[Tuple[str, str]]:
    result = await session.execute(
        select(MarketData.ticker, MarketData.name)
        .where(MarketData.asset_class.in_([AssetClass.ETF, AssetClass.FUND]))
        .order_by(MarketData.ticker)
    )
    return list(result.all())


async def load_fund_payments(reporter: Optional[SyncProgressReporter] = None):
    """Загрузка выплат по фондам из БД (список тикеров из market_data)."""
    quiet = reporter is not None
    if not quiet:
        print("=" * 70)
        print("Загрузка выплат по фондам (ETF, ПИФ) с API MOEX")
        print("=" * 70)

    async with AsyncSessionLocal() as db:
        await ensure_currency(db, "RUB")
        await ensure_currency(db, "USD")
        await ensure_currency(db, "EUR")

        funds = await get_funds_from_db(db)
        if not quiet:
            print(f"\nНайдено фондов в market_data: {len(funds)}")
        if not funds:
            if not quiet:
                print("  В базе нет фондов/ETF в market_data — пропуск.")
            if reporter:
                reporter.progress(0, 0, "нет фондов")
            return

        n = len(funds)
        total_rows = 0
        inserted = 0
        updated = 0
        skipped = 0
        no_data = 0

        async with aiohttp.ClientSession(headers={"User-Agent": "investment-service/1.0"}) as http:
            for i, (ticker, name) in enumerate(funds, start=1):
                if reporter:
                    reporter.progress(i - 1, n, ticker)
                elif n:
                    print(f"[{i}/{n}] {ticker}...", end=" ", flush=True)

                url = f"{MOEX_BASE_URL}/securities/{ticker}/dividends.json?iss.meta=off"
                data = await fetch_json(http, url)

                if not data or "dividends" not in data or not data["dividends"].get("data"):
                    no_data += 1
                    if not quiet:
                        print("нет данных")
                    await asyncio.sleep(0.2)
                    if reporter:
                        reporter.progress(i, n, ticker)
                    continue

                columns = data["dividends"].get("columns", [])
                for row in data["dividends"]["data"]:
                    row_dict = dict(zip(columns, row))
                    record_date = parse_date(row_dict.get("registryclosedate"))
                    value = row_dict.get("value")
                    currency = row_dict.get("currencyid", "RUB")

                    if not value or value == 0:
                        skipped += 1
                        continue

                    result = await db.execute(
                        select(Payment).where(
                            Payment.payment_type == PaymentType.FUND_DISTRIBUTION,
                            Payment.ticker == ticker,
                            Payment.record_date == record_date,
                        )
                    )
                    existing = result.scalar_one_or_none()
                    extra_data = json.dumps(
                        {
                            k: v
                            for k, v in row_dict.items()
                            if k not in ("registryclosedate", "value", "currencyid")
                        }
                    )

                    if existing:
                        existing.value = float(value)
                        existing.currency = currency
                        existing.extra_data = extra_data
                        existing.instrument_name = name or ticker
                        updated += 1
                    else:
                        db.add(
                            Payment(
                                payment_type=PaymentType.FUND_DISTRIBUTION,
                                ticker=ticker,
                                record_date=record_date,
                                value=float(value),
                                currency=currency,
                                extra_data=extra_data,
                                instrument_name=name or ticker,
                            )
                        )
                        inserted += 1
                    total_rows += 1

                await db.commit()
                if not quiet:
                    print(f"✓ {len(data['dividends']['data'])} строк API")
                if reporter:
                    reporter.progress(i, n, ticker)
                await asyncio.sleep(0.25)

    if not quiet:
        print("\n" + "=" * 70)
        print("Загрузка выплат по фондам завершена")
        print(f"  фондов: {len(funds)} | с данными: {len(funds) - no_data} | без данных: {no_data}")
        print(f"  строк выплат: {total_rows} | добавлено: {inserted} | обновлено: {updated} | пропущено: {skipped}")
        print("=" * 70)


if __name__ == "__main__":
    asyncio.run(load_fund_payments())
