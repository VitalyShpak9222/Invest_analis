"""
По расписанию поэтапно обновляет market_data и выплаты (MOEX → PostgreSQL).
Прогресс — через SyncProgressReporter (одна актуальная строка на этап).
"""

from __future__ import annotations

import asyncio
import logging
from datetime import datetime, timedelta
from typing import Optional
from zoneinfo import ZoneInfo

from app.config import settings
from app.services.sync_progress_reporter import (
    SyncProgressReporter,
    reset_moex_sync_progress_snapshot,
)

logger = logging.getLogger(__name__)

# Один одновременный полный прогон (ручной stream, фон POST, ночной cron)
run_full_sync_lock = asyncio.Lock()

MSK_TZ = ZoneInfo("Europe/Moscow")


def _parse_hh_mm(value: str) -> tuple[int, int]:
    parts = (value or "00:00").strip().split(":")
    h = int(parts[0]) if parts else 0
    m = int(parts[1]) if len(parts) > 1 else 0
    return max(0, min(h, 23)), max(0, min(m, 59))


def seconds_until_msk(hour: int, minute: int) -> float:
    """Секунды до следующего наступления hour:minute по московскому времени (Europe/Moscow)."""
    now = datetime.now(MSK_TZ)
    target = now.replace(hour=hour, minute=minute, second=0, microsecond=0)
    if target <= now:
        target += timedelta(days=1)
    return (target - now).total_seconds()


async def run_full_data_sync(reporter: Optional[SyncProgressReporter] = None) -> None:
    """Все этапы подряд: активы по классам, затем выплаты."""
    async with run_full_sync_lock:
        reset_moex_sync_progress_snapshot()
        r = reporter or SyncProgressReporter()

        await _run_full_data_sync_impl(r)


async def _run_full_data_sync_impl(r: SyncProgressReporter) -> None:
    from app.scripts.load_moex_stocks import load_moex_stocks
    from app.scripts.load_moex_bonds import load_moex_bonds
    from app.scripts.load_moex_currency import load_moex_currency
    from app.scripts.load_moex_funds import load_moex_funds
    from app.scripts.load_moex_etf import load_moex_etf
    from app.scripts.load_moex_futures import load_moex_futures
    from app.scripts.load_moex_options import load_moex_options
    from app.scripts.load_moex_derivatives import load_derivatives
    from app.scripts.load_market_payments import run_stock_dividends_sync, run_bond_coupons_sync
    from app.scripts.load_fund_payments import load_fund_payments

    stages = [
        ("Акции (market_data)", load_moex_stocks),
        ("Облигации (market_data)", load_moex_bonds),
        ("Валютные пары (market_data)", load_moex_currency),
        ("Фонды и ETF (market_data)", load_moex_funds),
        ("ETF (доп. список, market_data)", load_moex_etf),
        ("Фьючерсы (market_data)", load_moex_futures),
        ("Опционы (market_data)", load_moex_options),
        ("Прочие деривативы (market_data)", load_derivatives),
        ("Выплаты: дивиденды по акциям (payments)", run_stock_dividends_sync),
        ("Выплаты: купоны и амортизация по облигациям (payments)", run_bond_coupons_sync),
        ("Выплаты: распределения фондов/ETF (payments)", load_fund_payments),
    ]

    for title, fn in stages:
        r.set_stage(title)
        try:
            await fn(r)
            r.end_stage("OK")
        except Exception as e:
            r.end_stage("")
            r.log_line(f"ошибка на этапе «{title}»: {e}")
            logger.exception("Data sync stage failed: %s", title)
            raise


async def data_sync_scheduler_loop() -> None:
    """Спит до следующего DATA_SYNC_AT по МСК, затем запускает полную синхронизацию."""
    hour, minute = _parse_hh_mm(settings.DATA_SYNC_AT)
    while True:
        delay = seconds_until_msk(hour, minute)
        logger.info(
            "Следующая полная синхронизация MOEX через %.0f с (в %02d:%02d МСК, Europe/Moscow)",
            delay,
            hour,
            minute,
        )
        await asyncio.sleep(delay)
        reporter = SyncProgressReporter()
        try:
            logger.info("Запуск полной синхронизации данных MOEX")
            await run_full_data_sync(reporter)
            logger.info("Полная синхронизация данных MOEX завершена")
        except Exception:
            logger.exception("Полная синхронизация данных MOEX прервана ошибкой")
        # небольшая пауза, чтобы не зациклиться в тот же секундный интервал
        await asyncio.sleep(2.0)


def start_data_sync_scheduler() -> Optional[asyncio.Task]:
    if not settings.DATA_SYNC_ENABLED:
        logger.info("Плановая синхронизация MOEX отключена (DATA_SYNC_ENABLED=false)")
        return None
    return asyncio.create_task(data_sync_scheduler_loop(), name="moex_data_sync_scheduler")


# --- Ручной запуск (фон), независимо от DATA_SYNC_ENABLED ---

_manual_sync_task: Optional[asyncio.Task] = None


def schedule_manual_full_sync() -> tuple[bool, str]:
    """
    Старт полной синхронизации в фоне.
    Возвращает (True, 'started') или (False, 'already_running').
    """
    global _manual_sync_task

    if _manual_sync_task is not None and not _manual_sync_task.done():
        return False, "already_running"

    async def _job() -> None:
        reporter = SyncProgressReporter()
        try:
            logger.info("Ручной запуск полной синхронизации MOEX")
            await run_full_data_sync(reporter)
            logger.info("Ручная полная синхронизация MOEX завершена")
        except Exception:
            logger.exception("Ручная полная синхронизация MOEX завершилась ошибкой")
            raise

    _manual_sync_task = asyncio.create_task(_job(), name="manual_moex_full_sync")
    return True, "started"


def get_manual_sync_status() -> dict:
    """Состояние последнего/текущего ручного запуска."""
    global _manual_sync_task
    if _manual_sync_task is None:
        return {"running": False, "state": "never_started"}
    if not _manual_sync_task.done():
        return {"running": True, "state": "in_progress"}
    if _manual_sync_task.cancelled():
        return {"running": False, "state": "cancelled"}
    exc = _manual_sync_task.exception()
    if exc is not None:
        return {"running": False, "state": "failed", "error": str(exc)}
    return {"running": False, "state": "completed"}
