#!/usr/bin/env python
"""
Поэтапно: создать таблицу security_daily_prices (если нужно) и загрузить дневную историю
для всех классов активов из market_data.

Запуск (Docker, из корня проекта с docker compose):
  docker compose exec backend python app/scripts/load_daily_prices_all_stages.py

С периодом (передаётся всем этапам):
  docker compose exec backend python app/scripts/load_daily_prices_all_stages.py --from-date 2022-01-01 --to-date 2025-04-23

Локально (из папки backend, с установленным PYTHONPATH):
  set PYTHONPATH=.
  python app/scripts/load_daily_prices_all_stages.py
"""
from __future__ import annotations

import argparse
import asyncio
import sys
from pathlib import Path

_backend_root = Path(__file__).resolve().parents[2]
if str(_backend_root) not in sys.path:
    sys.path.insert(0, str(_backend_root))

from app.database import engine, Base
from app.daily_price_history_loader import run_for_asset_classes
from app.models.portfolio import AssetClass


async def ensure_table() -> None:
    import app.models  # noqa: F401

    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    print("Таблицы проверены/созданы (metadata.create_all).\n")


STAGES: list[tuple[str, tuple[AssetClass, ...]]] = [
    ("Акции (stock)", (AssetClass.STOCK,)),
    ("Облигации (bond)", (AssetClass.BOND,)),
    ("ETF и паи (etf, fund)", (AssetClass.ETF, AssetClass.FUND)),
    ("Фьючерсы (futures)", (AssetClass.FUTURES,)),
    ("Опционы (options)", (AssetClass.OPTIONS,)),
    ("Валюта (currency)", (AssetClass.CURRENCY,)),
    ("Товары (commodity)", (AssetClass.COMMODITY,)),
    ("Крипто (crypto)", (AssetClass.CRYPTO,)),
]


async def main() -> None:
    parser = argparse.ArgumentParser(
        description="Поэтапная загрузка дневной истории цен MOEX для всех классов"
    )
    parser.add_argument("--from-date", dest="from_date", default=None)
    parser.add_argument("--to-date", dest="to_date", default=None)
    parser.add_argument(
        "--skip-create",
        action="store_true",
        help="Не вызывать create_all в начале (таблица уже есть)",
    )
    args = parser.parse_args()
    extra = []
    if args.from_date:
        extra += ["--from-date", args.from_date]
    if args.to_date:
        extra += ["--to-date", args.to_date]

    if not args.skip_create:
        await ensure_table()

    for i, (title, classes) in enumerate(STAGES, start=1):
        print(f"--- Этап {i}/{len(STAGES)}: {title} ---")
        await run_for_asset_classes(classes, extra)
        print()

    print("Готово: все этапы выполнены.")


if __name__ == "__main__":
    asyncio.run(main())
