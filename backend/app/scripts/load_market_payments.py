#!/usr/bin/env python
"""
Загрузка дивидендов и купонов/амортизаций из MOEX по инструментам из market_data.

Берёт из БД только:
- акции (asset_class = stock) -> dividends endpoint
- облигации (asset_class = bond) -> bondization endpoint (coupons + amortizations)

Запуск:
docker exec -e PYTHONPATH=/app investment-backend-1 python app/scripts/load_market_payments.py
"""

import asyncio
import json
from datetime import datetime
from typing import Any, Dict, List, Optional, Tuple

import aiohttp
from sqlalchemy import select

from app.database import AsyncSessionLocal
from app.services.sync_progress_reporter import SyncProgressReporter
from app.models.market_data import MarketData
from app.models.payments import Currency, Payment, PaymentType
from app.models.portfolio import AssetClass


MOEX_BASE_URL = "https://iss.moex.com/iss"
REQUEST_DELAY_SECONDS = 0.25
REQUEST_TIMEOUT_SECONDS = 30
RETRIES = 3


def parse_date(value: Optional[str]) -> Optional[datetime]:
    if not value:
        return None
    for fmt in ("%Y-%m-%d %H:%M:%S", "%Y-%m-%d"):
        try:
            return datetime.strptime(value, fmt)
        except ValueError:
            continue
    return None


async def fetch_json(session: aiohttp.ClientSession, url: str) -> Optional[Dict[str, Any]]:
    for attempt in range(RETRIES):
        try:
            timeout = aiohttp.ClientTimeout(total=REQUEST_TIMEOUT_SECONDS)
            async with session.get(url, timeout=timeout) as response:
                if response.status == 200:
                    return await response.json()
                if response.status in (404, 400):
                    return None
        except Exception:
            pass
        await asyncio.sleep(1 + attempt)
    return None


async def ensure_currency(db, code: str) -> None:
    result = await db.execute(select(Currency).where(Currency.code == code))
    currency = result.scalar_one_or_none()
    if currency is None:
        db.add(Currency(code=code, name=code, symbol=code))
        await db.flush()


async def get_tickers_from_market_data(db) -> Tuple[List[Tuple[int, str, str]], List[Tuple[int, str, str]]]:
    stocks_result = await db.execute(
        select(MarketData.id, MarketData.ticker, MarketData.name).where(MarketData.asset_class == AssetClass.STOCK)
    )
    bonds_result = await db.execute(
        select(MarketData.id, MarketData.ticker, MarketData.name).where(MarketData.asset_class == AssetClass.BOND)
    )
    stocks = stocks_result.all()
    bonds = bonds_result.all()
    return stocks, bonds


def _to_float(value: Any, default: float = 0.0) -> float:
    try:
        if value is None or value == "":
            return default
        return float(value)
    except (TypeError, ValueError):
        return default


def _values_only_text(row_dict: Dict[str, Any]) -> str:
    """
    Convert MOEX payload to text containing only field values (no field names).
    """
    values = [str(v) for v in row_dict.values() if v is not None and str(v).strip() != ""]
    return " | ".join(values)


async def upsert_dividend(
    db, market_data_id: int, ticker: str, instrument_name: str, row_dict: Dict[str, Any]
) -> str:
    record_date = parse_date(row_dict.get("registryclosedate"))
    payment_date = parse_date(row_dict.get("paymentdate"))
    declared_date = parse_date(row_dict.get("declareddate"))
    value = _to_float(row_dict.get("value"))
    if value == 0:
        return "skipped"

    currency = (row_dict.get("currencyid") or "RUB").upper()
    await ensure_currency(db, currency)

    result = await db.execute(
        select(Payment).where(
            Payment.payment_type == PaymentType.DIVIDEND,
            Payment.ticker == ticker,
            Payment.record_date == record_date,
        )
    )
    existing = result.scalar_one_or_none()

    extra_data = _values_only_text(row_dict)

    if existing:
        existing.market_data_id = market_data_id
        existing.payment_date = payment_date
        existing.declared_date = declared_date
        existing.value = value
        existing.gross_value = _to_float(row_dict.get("value_rub"), default=0.0) or None
        existing.currency = currency
        existing.instrument_name = instrument_name or ticker
        existing.extra_data = extra_data
        return "updated"

    db.add(
        Payment(
            payment_type=PaymentType.DIVIDEND,
            market_data_id=market_data_id,
            ticker=ticker,
            instrument_name=instrument_name or ticker,
            payment_date=payment_date,
            record_date=record_date,
            declared_date=declared_date,
            value=value,
            gross_value=_to_float(row_dict.get("value_rub"), default=0.0) or None,
            currency=currency,
            extra_data=extra_data,
        )
    )
    return "inserted"


async def upsert_coupon_or_amortization(
    db,
    market_data_id: int,
    ticker: str,
    instrument_name: str,
    row_dict: Dict[str, Any],
    payment_type: PaymentType,
) -> str:
    payment_date = parse_date(row_dict.get("COUPONDATE"))
    value = _to_float(row_dict.get("VALUE"))
    if value == 0:
        return "skipped"

    currency = (row_dict.get("FACEUNIT") or "RUB").upper()
    await ensure_currency(db, currency)

    result = await db.execute(
        select(Payment).where(
            Payment.payment_type == payment_type,
            Payment.ticker == ticker,
            Payment.payment_date == payment_date,
        )
    )
    existing = result.scalar_one_or_none()

    extra_data = _values_only_text(row_dict)
    common_fields = {
        "market_data_id": market_data_id,
        "instrument_name": instrument_name or ticker,
        "payment_date": payment_date,
        "value": value,
        "currency": currency,
        "extra_data": extra_data,
    }

    if payment_type == PaymentType.COUPON:
        common_fields["value_percent"] = _to_float(row_dict.get("VALUEPRC"), default=0.0) or None
        common_fields["coupon_period"] = row_dict.get("COUPONPERIOD")
    elif payment_type == PaymentType.AMORTIZATION:
        common_fields["amortization_size"] = _to_float(row_dict.get("AMORTIZATIONSIZE"), default=0.0) or None
        common_fields["remaining_nominal"] = _to_float(row_dict.get("NOMINAL"), default=0.0) or None

    if existing:
        for field, val in common_fields.items():
            setattr(existing, field, val)
        return "updated"

    db.add(Payment(payment_type=payment_type, ticker=ticker, **common_fields))
    return "inserted"


async def load_dividends_for_stocks(
    db,
    http_session,
    stocks: List[Tuple[int, str, str]],
    reporter: Optional[SyncProgressReporter] = None,
) -> Dict[str, int]:
    stats = {"inserted": 0, "updated": 0, "skipped": 0, "with_data": 0, "without_data": 0}
    n = len(stocks)

    for idx, (market_data_id, ticker, name) in enumerate(stocks, start=1):
        if reporter:
            reporter.progress(idx - 1, n, ticker)
        elif n:
            print(f"[stocks {idx}/{n}] {ticker}...", end=" ")
        url = f"{MOEX_BASE_URL}/securities/{ticker}/dividends.json?iss.meta=off"
        data = await fetch_json(http_session, url)
        if not data or not data.get("dividends", {}).get("data"):
            stats["without_data"] += 1
            if not reporter:
                print("no data")
            await asyncio.sleep(REQUEST_DELAY_SECONDS)
            continue

        stats["with_data"] += 1
        columns = data["dividends"].get("columns", [])
        rows = data["dividends"].get("data", [])

        for row in rows:
            row_dict = dict(zip(columns, row))
            result = await upsert_dividend(db, market_data_id, ticker, name or ticker, row_dict)
            stats[result] += 1

        await db.commit()
        if not reporter:
            print(f"{len(rows)} rows")
        if reporter:
            reporter.progress(idx, n, ticker)
        await asyncio.sleep(REQUEST_DELAY_SECONDS)

    return stats


async def load_coupon_and_amort_for_bonds(
    db,
    http_session,
    bonds: List[Tuple[int, str, str]],
    reporter: Optional[SyncProgressReporter] = None,
) -> Dict[str, int]:
    stats = {"inserted": 0, "updated": 0, "skipped": 0, "with_data": 0, "without_data": 0}
    n = len(bonds)

    for idx, (market_data_id, ticker, name) in enumerate(bonds, start=1):
        if reporter:
            reporter.progress(idx - 1, n, ticker)
        elif n:
            print(f"[bonds {idx}/{n}] {ticker}...", end=" ")
        url = (
            f"{MOEX_BASE_URL}/statistics/engines/stock/markets/bonds/bondization/"
            f"{ticker}.json?from=2020-01-01&iss.only=coupons,amortizations&iss.meta=off"
        )
        data = await fetch_json(http_session, url)
        if not data:
            stats["without_data"] += 1
            if not reporter:
                print("no data")
            await asyncio.sleep(REQUEST_DELAY_SECONDS)
            continue

        coupon_rows = data.get("coupons", {}).get("data", [])
        amort_rows = data.get("amortizations", {}).get("data", [])
        if not coupon_rows and not amort_rows:
            stats["without_data"] += 1
            if not reporter:
                print("no rows")
            await asyncio.sleep(REQUEST_DELAY_SECONDS)
            continue

        stats["with_data"] += 1

        coupon_cols = data.get("coupons", {}).get("columns", [])
        for row in coupon_rows:
            row_dict = dict(zip(coupon_cols, row))
            result = await upsert_coupon_or_amortization(
                db, market_data_id, ticker, name or ticker, row_dict, PaymentType.COUPON
            )
            stats[result] += 1

        amort_cols = data.get("amortizations", {}).get("columns", [])
        for row in amort_rows:
            row_dict = dict(zip(amort_cols, row))
            result = await upsert_coupon_or_amortization(
                db, market_data_id, ticker, name or ticker, row_dict, PaymentType.AMORTIZATION
            )
            stats[result] += 1

        await db.commit()
        if not reporter:
            print(f"coupons={len(coupon_rows)}, amort={len(amort_rows)}")
        if reporter:
            reporter.progress(idx, n, ticker)
        await asyncio.sleep(REQUEST_DELAY_SECONDS)

    return stats


async def run_stock_dividends_sync(reporter: Optional[SyncProgressReporter] = None) -> Dict[str, int]:
    async with AsyncSessionLocal() as db:
        await ensure_currency(db, "RUB")
        await ensure_currency(db, "USD")
        await ensure_currency(db, "EUR")
        await db.commit()

        stocks, bonds = await get_tickers_from_market_data(db)
        if not stocks:
            if reporter:
                reporter.progress(0, 0, "нет акций в market_data")
            return {}

        async with aiohttp.ClientSession(headers={"User-Agent": "investment-service/1.0"}) as http_session:
            return await load_dividends_for_stocks(db, http_session, stocks, reporter)


async def run_bond_coupons_sync(reporter: Optional[SyncProgressReporter] = None) -> Dict[str, int]:
    async with AsyncSessionLocal() as db:
        await ensure_currency(db, "RUB")
        await ensure_currency(db, "USD")
        await ensure_currency(db, "EUR")
        await db.commit()

        stocks, bonds = await get_tickers_from_market_data(db)
        if not bonds:
            if reporter:
                reporter.progress(0, 0, "нет облигаций в market_data")
            return {}

        async with aiohttp.ClientSession(headers={"User-Agent": "investment-service/1.0"}) as http_session:
            return await load_coupon_and_amort_for_bonds(db, http_session, bonds, reporter)


async def main() -> None:
    print("=" * 80)
    print("MOEX payments loader from market_data (stocks + bonds)")
    print("=" * 80)

    async with AsyncSessionLocal() as db:
        stocks, bonds = await get_tickers_from_market_data(db)
        print(f"Stocks in market_data: {len(stocks)}")
        print(f"Bonds in market_data:  {len(bonds)}")

        if not stocks and not bonds:
            print("No stocks/bonds found in market_data, nothing to load.")
            return

    stock_stats = await run_stock_dividends_sync()
    bond_stats = await run_bond_coupons_sync()

    print("\n" + "=" * 80)
    print("DONE")
    print("=" * 80)
    print(
        "Dividends (stocks): "
        f"inserted={stock_stats.get('inserted', 0)} updated={stock_stats.get('updated', 0)} "
        f"skipped={stock_stats.get('skipped', 0)} with_data={stock_stats.get('with_data', 0)} without_data={stock_stats.get('without_data', 0)}"
    )
    print(
        "Coupons+Amortizations (bonds): "
        f"inserted={bond_stats.get('inserted', 0)} updated={bond_stats.get('updated', 0)} "
        f"skipped={bond_stats.get('skipped', 0)} with_data={bond_stats.get('with_data', 0)} without_data={bond_stats.get('without_data', 0)}"
    )
    print("=" * 80)


if __name__ == "__main__":
    asyncio.run(main())
