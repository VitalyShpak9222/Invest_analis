#!/usr/bin/env python
"""
Дневная история цен MOEX → security_daily_prices (ETF и паи, рынок shares).

Запуск:
  docker exec -e PYTHONPATH=/app investment-backend-1 python app/scripts/load_daily_prices_etf.py
"""
import asyncio
import sys

sys.path.insert(0, "/app")

from app.daily_price_history_loader import run_for_asset_classes
from app.models.portfolio import AssetClass

if __name__ == "__main__":
    asyncio.run(run_for_asset_classes((AssetClass.ETF, AssetClass.FUND)))
