from __future__ import annotations

from datetime import date, datetime, time, timezone
from typing import Any, Dict, Iterable, List, Optional, Sequence


STOCK_PROFILES: Dict[str, Dict[str, Any]] = {
    "SBER": {"yield": 10.6, "dates": [(7, 18)]},
    "SBERP": {"yield": 10.8, "dates": [(7, 18)]},
    "LKOH": {"yield": 11.4, "dates": [(7, 10), (12, 20)]},
    "GAZP": {"yield": 6.2, "dates": [(8, 5)]},
    "ROSN": {"yield": 9.1, "dates": [(6, 24), (10, 22)]},
    "NVTK": {"yield": 5.8, "dates": [(7, 3), (10, 10)]},
    "GMKN": {"yield": 8.7, "dates": [(6, 28), (12, 12)]},
    "MTSS": {"yield": 11.0, "dates": [(7, 30), (10, 31)]},
    "MOEX": {"yield": 8.3, "dates": [(6, 12)]},
    "TATN": {"yield": 12.4, "dates": [(7, 7), (10, 8), (12, 18)]},
    "TATNP": {"yield": 12.7, "dates": [(7, 7), (10, 8), (12, 18)]},
    "CHMF": {"yield": 9.5, "dates": [(6, 20), (9, 20), (12, 20)]},
    "NLMK": {"yield": 8.9, "dates": [(6, 16), (9, 16), (12, 16)]},
    "MAGN": {"yield": 8.6, "dates": [(6, 25), (9, 25), (12, 25)]},
    "ALRS": {"yield": 7.4, "dates": [(7, 15)]},
    "AFLT": {"yield": 0.0, "dates": []},
    "YDEX": {"yield": 0.0, "dates": []},
    "YNDX": {"yield": 0.0, "dates": []},
}

BOND_PROFILES: Dict[str, Dict[str, Any]] = {
    "RU000A0JXVC1": {"yield": 8.2, "dates": [(8, 20)]},
    "SU26207RMFS9": {"yield": 8.2, "dates": [(8, 20)]},
    "RU000A105EX7": {"yield": 12.1, "dates": [(6, 14), (9, 14), (12, 14)]},
    "RU000A106A86": {"yield": 13.0, "dates": [(6, 28), (9, 28), (12, 28)]},
}

DEFAULT_STOCK_PROFILE = {"yield": 6.8, "dates": [(7, 25), (12, 15)]}
DEFAULT_BOND_PROFILE = {"yield": 12.5, "dates": [(6, 18), (9, 18), (12, 18)]}


def as_utc_datetime(d: date) -> datetime:
    return datetime.combine(d, time(hour=10), tzinfo=timezone.utc)


def normalize_ticker(ticker: str) -> str:
    return (ticker or "").strip().upper()


def stock_profile(ticker: str) -> Dict[str, Any]:
    return STOCK_PROFILES.get(normalize_ticker(ticker), DEFAULT_STOCK_PROFILE)


def bond_profile(ticker: str) -> Dict[str, Any]:
    return BOND_PROFILES.get(normalize_ticker(ticker), DEFAULT_BOND_PROFILE)


def is_bond_ticker(ticker: str) -> bool:
    t = normalize_ticker(ticker)
    return t.startswith("RU000") or t.startswith("SU")


def future_profile_dates(
    profile_dates: Sequence[tuple[int, int]],
    year: int,
    as_of: Optional[datetime] = None,
) -> List[date]:
    today = (as_of or datetime.now(timezone.utc)).date()
    rows = [date(year, month, day) for month, day in profile_dates]
    return [d for d in rows if d >= today]


def _asset_numbers(asset: Dict[str, Any]) -> tuple[float, float, float]:
    qty = float(asset.get("quantity") or 0)
    current_value = float(asset.get("current_value") or 0)
    current_price = float(asset.get("current_price") or 0)
    if current_value <= 0 and qty > 0:
        current_value = qty * current_price
    if current_price <= 0 and qty > 0:
        current_price = current_value / qty
    return qty, current_value, current_price


def aggregate_payment_assets(assets: Iterable[Dict[str, Any]]) -> List[Dict[str, Any]]:
    grouped: Dict[str, Dict[str, Any]] = {}
    for asset in assets:
        ticker = normalize_ticker(asset.get("ticker") or "")
        if not ticker:
            continue
        qty, current_value, current_price = _asset_numbers(asset)
        target = grouped.setdefault(
            ticker,
            {
                "ticker": ticker,
                "name": asset.get("name") or ticker,
                "quantity": 0.0,
                "current_value": 0.0,
                "current_price": current_price,
            },
        )
        target["quantity"] += qty
        target["current_value"] += current_value
        if current_value > 0 and qty > 0:
            target["current_price"] = target["current_value"] / target["quantity"]

    return list(grouped.values())


def build_mock_dividend_payments(
    assets: Iterable[Dict[str, Any]],
    year: int,
    as_of: Optional[datetime] = None,
) -> List[Dict[str, Any]]:
    rows: List[Dict[str, Any]] = []
    for asset in assets:
        ticker = normalize_ticker(asset.get("ticker") or "")
        if not ticker:
            continue
        qty, current_value, current_price = _asset_numbers(asset)
        if qty <= 0 or current_value <= 0:
            continue

        profile = stock_profile(ticker)
        yield_pct = float(profile["yield"])
        dates = future_profile_dates(profile["dates"], year, as_of)
        if yield_pct <= 0 or not dates:
            continue

        annual_income = current_value * yield_pct / 100
        amount_per_share = annual_income / qty / len(dates)
        for d in dates:
            total = round(amount_per_share * qty, 2)
            rows.append(
                {
                    "ticker": ticker,
                    "name": asset.get("name") or ticker,
                    "quantity": qty,
                    "date": d.isoformat(),
                    "payment_date": as_utc_datetime(d),
                    "amount_per_share": round(amount_per_share, 2),
                    "value": round(amount_per_share, 2),
                    "total_amount": total,
                    "currency": "RUB",
                    "yield": yield_pct,
                    "annual_income": round(annual_income, 2),
                    "current_value": round(current_value, 2),
                    "current_price": round(current_price, 2),
                    "payment_type": "dividend",
                }
            )

    rows.sort(key=lambda item: (item["date"], item["ticker"]))
    return rows


def build_mock_coupon_payments(
    assets: Iterable[Dict[str, Any]],
    year: int,
    as_of: Optional[datetime] = None,
) -> List[Dict[str, Any]]:
    rows: List[Dict[str, Any]] = []
    for asset in assets:
        ticker = normalize_ticker(asset.get("ticker") or "")
        if not ticker:
            continue
        qty, current_value, current_price = _asset_numbers(asset)
        if qty <= 0 or current_value <= 0:
            continue

        profile = bond_profile(ticker)
        yield_pct = float(profile["yield"])
        dates = future_profile_dates(profile["dates"], year, as_of)
        if yield_pct <= 0 or not dates:
            continue

        annual_income = current_value * yield_pct / 100
        amount_per_bond = annual_income / qty / len(dates)
        for idx, d in enumerate(dates, start=1):
            total = round(amount_per_bond * qty, 2)
            rows.append(
                {
                    "ticker": ticker,
                    "name": asset.get("name") or ticker,
                    "quantity": qty,
                    "date": d.isoformat(),
                    "payment_date": as_utc_datetime(d),
                    "amount_per_bond": round(amount_per_bond, 2),
                    "value": round(amount_per_bond, 2),
                    "total_amount": total,
                    "currency": "RUB",
                    "coupon_rate": round(yield_pct / len(dates), 2),
                    "coupon_period": idx,
                    "yield": yield_pct,
                    "annual_income": round(annual_income, 2),
                    "current_value": round(current_value, 2),
                    "current_price": round(current_price, 2),
                    "payment_type": "coupon",
                }
            )

    rows.sort(key=lambda item: (item["date"], item["ticker"]))
    return rows


def summarize_income_assets(rows: Iterable[Dict[str, Any]]) -> List[Dict[str, Any]]:
    grouped: Dict[str, Dict[str, Any]] = {}
    for row in rows:
        ticker = row["ticker"]
        target = grouped.setdefault(
            ticker,
            {
                "ticker": ticker,
                "name": row.get("name") or ticker,
                "current_value": row.get("current_value") or 0,
                "yield": row.get("yield") or 0,
                "annual_income": 0.0,
            },
        )
        target["annual_income"] += float(row.get("total_amount") or 0)

    out = []
    for item in grouped.values():
        item["annual_income"] = round(item["annual_income"], 2)
        out.append(item)
    out.sort(key=lambda item: item["annual_income"], reverse=True)
    return out


def build_security_mock_payments(
    ticker: str,
    kind: str,
    limit: int,
    offset: int,
    as_of: Optional[datetime] = None,
) -> tuple[List[Dict[str, Any]], int]:
    year = (as_of or datetime.now(timezone.utc)).year
    t = normalize_ticker(ticker)
    asset = {
        "ticker": t,
        "name": t,
        "quantity": 1,
        "current_value": 1000 if is_bond_ticker(t) else 100,
        "current_price": 1000 if is_bond_ticker(t) else 100,
    }

    if kind == "dividend":
        rows = build_mock_dividend_payments([asset], year, as_of)
    elif kind == "coupon":
        rows = build_mock_coupon_payments([asset], year, as_of)
    elif kind == "all":
        rows = (
            build_mock_coupon_payments([asset], year, as_of)
            if is_bond_ticker(t)
            else build_mock_dividend_payments([asset], year, as_of)
        )
    else:
        rows = []

    total = len(rows)
    return rows[offset : offset + limit], total
