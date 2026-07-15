#!/usr/bin/env python
"""
Скрипт для загрузки данных по валютным парам с API Московской биржи (MOEX)
Запускать: docker exec -e PYTHONPATH=/app investment-backend-1 python app/scripts/load_moex_currency.py

Логика выбора цены: LAST -> MARKETPRICE -> WAPRICE -> 0
Скрипт обновляет существующие записи или добавляет новые (UPSERT)
"""
import asyncio
import aiohttp
import sys
from typing import Optional

sys.path.insert(0, '/app')

from sqlalchemy import text
from app.database import AsyncSessionLocal
from app.services.sync_progress_reporter import SyncProgressReporter


# Базовый URL API MOEX
MOEX_BASE_URL = "http://iss.moex.com/iss"

# URL для валют
CURRENCY_CONFIG = {
    'url': f'{MOEX_BASE_URL}/engines/currency/markets/selt/securities.json',
    'market_url': f'{MOEX_BASE_URL}/engines/currency/markets/selt/securities.json',
    'name': 'Валютные пары',
    'asset_class': 'CURRENCY'
}


async def fetch_json(session, url, retries=3, quiet: bool = False):
    """Загрузка JSON с повторными попытками"""
    for attempt in range(retries):
        try:
            async with session.get(url, timeout=aiohttp.ClientTimeout(total=60)) as response:
                if response.status == 200:
                    return await response.json()
                elif response.status >= 500:
                    if not quiet:
                        print(f"  Сервер вернул ошибку {response.status}, попытка {attempt + 1}/{retries}")
                    await asyncio.sleep(2)
                else:
                    if not quiet:
                        print(f"  Ошибка HTTP {response.status}: {url}")
                    return None
        except asyncio.TimeoutError:
            if not quiet:
                print(f"  Таймаут, попытка {attempt + 1}/{retries}")
            await asyncio.sleep(2)
        except Exception as e:
            if not quiet:
                print(f"  Ошибка: {e}, попытка {attempt + 1}/{retries}")
            await asyncio.sleep(2)
    return None


def get_price_with_fallback(row_data, columns):
    """
    Получение цены с резервными вариантами
    Приоритет: LAST -> MARKETPRICE -> WAPRICE -> 0
    """
    last = row_data.get('LAST')
    market_price = row_data.get('MARKETPRICE')
    waprice = row_data.get('WAPRICE')
    
    # Логика выбора цены
    if last is not None and last != 0:
        return float(last)
    elif market_price is not None and market_price != 0:
        return float(market_price)
    elif waprice is not None and waprice != 0:
        return float(waprice)
    else:
        return 0.0


async def get_securities_list(session, config, quiet: bool = False):
    """Получение списка валютных пар"""
    url = config['url']
    data = await fetch_json(session, url, quiet=quiet)
    
    if not data or 'securities' not in data or 'data' not in data['securities']:
        return []
    
    columns = data['securities'].get('columns', [])
    if not quiet:
        print(f"    Колонки: {columns[:10]}...")
    
    securities = []
    for row in data['securities']['data']:
        sec = {}
        for i, col in enumerate(columns):
            if i < len(row):
                sec[col] = row[i]
        
        if sec.get('SECID'):
            securities.append({
                'ticker': sec.get('SECID'),
                'name': sec.get('SECNAME') or sec.get('SHORTNAME') or sec.get('SECID'),
                'shortname': sec.get('SHORTNAME'),
                'board': sec.get('BOARDID'),
                'lot_size': sec.get('LOTSIZE'),
            })
    
    return securities


async def get_market_data(session, tickers, market_url, batch_size=50, quiet: bool = False):
    """Получение рыночных данных для валютных пар"""
    if not tickers:
        return {}
    
    all_data = {}
    
    for i in range(0, len(tickers), batch_size):
        batch = tickers[i:i + batch_size]
        secids = ','.join(batch)
        url = f"{market_url}?secid={secids}&iss.meta=off"
        
        data = await fetch_json(session, url, quiet=quiet)
        
        if data and 'marketdata' in data and 'data' in data['marketdata']:
            columns = data['marketdata'].get('columns', [])
            for row in data['marketdata']['data']:
                row_data = {}
                for j, col in enumerate(columns):
                    if j < len(row):
                        row_data[col] = row[j]
                
                ticker = row_data.get('SECID')
                if ticker:
                    # Используем функцию выбора цены с резервными вариантами
                    last_price = get_price_with_fallback(row_data, columns)
                    
                    all_data[ticker] = {
                        'last_price': last_price,
                        'open_price': float(row_data.get('OPEN') or 0),
                        'high_price': float(row_data.get('HIGH') or 0),
                        'low_price': float(row_data.get('LOW') or 0),
                        'volume': int(row_data.get('VOLTODAY') or row_data.get('QUANTITY') or 0),
                    }
        
        await asyncio.sleep(0.5)
    
    return all_data


async def load_moex_currency(reporter: Optional[SyncProgressReporter] = None):
    """Загрузка данных по валютным парам с MOEX"""
    quiet = reporter is not None
    if not quiet:
        print("=" * 60)
        print("Загрузка валютных пар с MOEX")
        print("=" * 60)
    
    config = CURRENCY_CONFIG
    zero_price_count = 0
    
    async with aiohttp.ClientSession() as session:
        if not quiet:
            print(f"\nЗагрузка {config['name']}...")
        
        # Получаем список валютных пар
        securities = await get_securities_list(session, config, quiet=quiet)
        if not quiet:
            print(f"  Найдено: {len(securities)}")
        
        if not securities:
            if not quiet:
                print(f"  Нет данных для {config['name']}, пропускаем...")
            return
        
        tickers = [s['ticker'] for s in securities]
        
        # Получаем рыночные данные
        if not quiet:
            print("  Загрузка рыночных данных...")
        market_data = await get_market_data(session, tickers, config['market_url'], quiet=quiet)
        if not quiet:
            print(f"  Получено рыночных данных: {len(market_data)}")
        
        # Сохраняем в базу (UPSERT: UPDATE или INSERT)
        if not quiet:
            print("  Сохранение в базу (обновление или добавление)...")

        total_to_save = sum(
            1
            for s in securities
            if s.get("ticker") and (market_data.get(s["ticker"], {}).get("last_price") or 0) > 0
        )
        if reporter:
            reporter.progress(0, total_to_save, "запись в БД")

        total_count = 0
        async with AsyncSessionLocal() as db:
            try:
                batch = []
                
                for sec in securities:
                    ticker = sec.get('ticker')
                    if not ticker:
                        continue
                    
                    md = market_data.get(ticker, {})
                    last_price = md.get('last_price', 0)
                    
                    # Пропускаем валютные пары с нулевой ценой
                    if last_price == 0:
                        zero_price_count += 1
                        if not quiet:
                            print(f"  ⚠️  {ticker}: цена = 0, пропускаем")
                        continue
                    
                    batch.append({
                        'ticker': ticker,
                        'name': sec.get('name') or ticker,
                        'asset_class': config['asset_class'],
                        'last_price': last_price,
                        'open_price': md.get('open_price', 0),
                        'high_price': md.get('high_price', 0),
                        'low_price': md.get('low_price', 0),
                        'close_price': last_price,
                        'volume': md.get('volume', 0),
                        'currency': 'RUB',
                        'sector': sec.get('board', 'Валюты') or 'Валюты',
                    })
                    
                    if len(batch) >= 100:
                        await db.execute(
                            text("""
                                INSERT INTO market_data (
                                    ticker, name, asset_class, last_price, open_price, 
                                    high_price, low_price, close_price, volume, currency,
                                    source, is_tradable, sector, country
                                ) VALUES (
                                    :ticker, :name, :asset_class, :last_price, :open_price,
                                    :high_price, :low_price, :close_price, :volume, :currency,
                                    'MOEX', true, :sector, 'RU'
                                )
                                ON CONFLICT (ticker) DO UPDATE SET
                                    name = EXCLUDED.name,
                                    asset_class = EXCLUDED.asset_class,
                                    last_price = EXCLUDED.last_price,
                                    open_price = EXCLUDED.open_price,
                                    high_price = EXCLUDED.high_price,
                                    low_price = EXCLUDED.low_price,
                                    close_price = EXCLUDED.close_price,
                                    volume = EXCLUDED.volume,
                                    currency = EXCLUDED.currency,
                                    sector = EXCLUDED.sector,
                                    source = 'MOEX'
                            """),
                            batch
                        )
                        total_count += len(batch)
                        if reporter:
                            reporter.progress(total_count, total_to_save, "")
                        elif not quiet:
                            print(f"    Обработано {total_count}...")
                        batch = []
                
                if batch:
                    await db.execute(
                        text("""
                            INSERT INTO market_data (
                                ticker, name, asset_class, last_price, open_price, 
                                high_price, low_price, close_price, volume, currency,
                                source, is_tradable, sector, country
                            ) VALUES (
                                :ticker, :name, :asset_class, :last_price, :open_price,
                                :high_price, :low_price, :close_price, :volume, :currency,
                                'MOEX', true, :sector, 'RU'
                            )
                            ON CONFLICT (ticker) DO UPDATE SET
                                name = EXCLUDED.name,
                                asset_class = EXCLUDED.asset_class,
                                last_price = EXCLUDED.last_price,
                                open_price = EXCLUDED.open_price,
                                high_price = EXCLUDED.high_price,
                                low_price = EXCLUDED.low_price,
                                close_price = EXCLUDED.close_price,
                                volume = EXCLUDED.volume,
                                currency = EXCLUDED.currency,
                                sector = EXCLUDED.sector,
                                source = 'MOEX',
                                updated_at = CURRENT_TIMESTAMP
                        """),
                        batch
                    )
                    total_count += len(batch)
                
                await db.commit()
                if reporter:
                    reporter.progress(total_count, total_to_save, "сохранено")
                elif not quiet:
                    print(f"\n  ✅ Успешно сохранено: {total_count}")
                if zero_price_count > 0 and not quiet:
                    print(f"  ⚠️  Пропущено валютных пар с ценой 0: {zero_price_count}")

            except Exception as e:
                await db.rollback()
                if not quiet:
                    print(f"  ❌ Ошибка сохранения: {e}")
                raise
    
    if reporter:
        reporter.progress(total_count, total_to_save, "готово")
    elif not quiet:
        print("\n" + "=" * 60)
        print("Загрузка валютных пар завершена!")
        print("=" * 60)


if __name__ == "__main__":
    asyncio.run(load_moex_currency())
