#!/usr/bin/env python
"""
Скрипт для загрузки данных по фьючерсам с API Московской биржи (MOEX)
Запускать: docker exec -e PYTHONPATH=/app investment-backend-1 python app/scripts/load_moex_futures.py

Логика выбора цены: LAST -> MARKETPRICE -> WAPRICE -> 0
Скрипт обновляет существующие записи или добавляет новые (UPSERT)
"""
import asyncio
import aiohttp
import sys
from typing import Optional

sys.path.insert(0, '/app')

from sqlalchemy import text
from app.database import engine, AsyncSessionLocal
from app.services.sync_progress_reporter import SyncProgressReporter


# Базовый URL API MOEX
MOEX_BASE_URL = "http://iss.moex.com/iss"

# Конфигурация для фьючерсов
FUTURES_CONFIG = {
    'url': f'{MOEX_BASE_URL}/engines/futures/markets/forts/securities.json',
    'market_url': f'{MOEX_BASE_URL}/engines/futures/markets/forts/securities.json',
    'name': 'Фьючерсы',
    'asset_class': 'FUTURES',
    'engine': 'futures',
    'market': 'forts'
}


async def fetch_json(session, url, retries=3, quiet: bool = False):
    """Загрузка JSON с повторными попытками"""
    for attempt in range(retries):
        try:
            async with session.get(url, timeout=aiohttp.ClientTimeout(total=30)) as response:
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


async def get_futures_list(session, quiet: bool = False):
    """Получение списка фьючерсов"""
    url = FUTURES_CONFIG['url']
    data = await fetch_json(session, url, quiet=quiet)
    
    if not data or 'securities' not in data or 'data' not in data['securities']:
        return []
    
    columns = data['securities'].get('columns', [])
    if not quiet:
        print(f"    Колонки: {columns[:10]}...")
    
    futures = []
    for row in data['securities']['data']:
        sec = {}
        for i, col in enumerate(columns):
            if i < len(row):
                sec[col] = row[i]
        
        if sec.get('SECID'):
            futures.append({
                'ticker': sec.get('SECID'),
                'name': sec.get('SECNAME'),
                'shortname': sec.get('SHORTNAME'),
                'is_tradable': sec.get('IS_TRADABLE', 1),
                'is_primary': sec.get('IS_PRIMARY', 1),
                'type': sec.get('TYPE'),
                'group': sec.get('BOARDID'),
            })
    
    return futures


async def get_futures_market_data(session, tickers, batch_size=50, quiet: bool = False):
    """Получение рыночных данных для фьючерсов"""
    if not tickers:
        return {}
    
    all_data = {}
    
    for i in range(0, len(tickers), batch_size):
        batch = tickers[i:i + batch_size]
        secids = ','.join(batch)
        url = f"{MOEX_BASE_URL}/engines/futures/markets/forts/securities.json?secid={secids}&iss.meta=off"
        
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
                        'volume': int(row_data.get('VOLTODAY') or 0),
                    }
        
        await asyncio.sleep(0.5)
    
    return all_data


async def load_moex_futures(reporter: Optional[SyncProgressReporter] = None):
    """Загрузка данных по фьючерсам с MOEX"""
    quiet = reporter is not None
    if not quiet:
        print("=" * 60)
        print(f"Загрузка данных по {FUTURES_CONFIG['name']} с API Московской биржи (MOEX)")
        print("=" * 60)
    
    all_futures = []
    zero_price_count = 0
    
    async with aiohttp.ClientSession() as session:
        if not quiet:
            print(f"\nЗагрузка {FUTURES_CONFIG['name']}...")
        
        futures = await get_futures_list(session, quiet=quiet)
        if not quiet:
            print(f"  Найдено фьючерсов: {len(futures)}")
        
        for future in futures:
            future['asset_class'] = 'futures'
            future['market'] = 'forts'
        
        all_futures.extend(futures)
        
        if not quiet:
            print(f"\nВсего найдено фьючерсов: {len(all_futures)}")
        
        futures_tickers = [f['ticker'] for f in all_futures]
        
        # Загружаем рыночные данные
        if not quiet:
            print("\nЗагрузка рыночных данных...")
        market_data = await get_futures_market_data(session, futures_tickers, quiet=quiet)
        if not quiet:
            print(f"  Получено данных: {len(market_data)}")
        
        # Сохраняем в базу данных (UPSERT: UPDATE или INSERT)
        if not quiet:
            print("\nСохранение данных в базу (обновление или добавление)...")

        total_to_save = sum(
            1
            for f in all_futures
            if f.get("ticker") and (market_data.get(f["ticker"], {}).get("last_price") or 0) > 0
        )
        if reporter:
            reporter.progress(0, total_to_save, "запись в БД")

        total_count = 0
        async with AsyncSessionLocal() as db:
            try:
                batch = []
                
                for future in all_futures:
                    ticker = future.get('ticker')
                    if not ticker:
                        continue
                    
                    md = market_data.get(ticker, {})
                    last_price = md.get('last_price', 0)
                    
                    # Пропускаем фьючерсы с нулевой ценой
                    if last_price == 0:
                        zero_price_count += 1
                        if not quiet:
                            print(f"  ⚠️  {ticker}: цена = 0, пропускаем")
                        continue
                    
                    batch.append({
                        'ticker': ticker,
                        'name': future.get('name') or future.get('shortname') or ticker,
                        'asset_class': 'FUTURES',
                        'last_price': last_price,
                        'open_price': md.get('open_price', 0),
                        'high_price': md.get('high_price', 0),
                        'low_price': md.get('low_price', 0),
                        'close_price': last_price,
                        'volume': md.get('volume', 0),
                        'currency': 'RUB',
                        'sector': future.get('group', 'Прочее') or 'Прочее',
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
                            print(f"    Обработано {total_count} записей...")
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
                    print(f"\n  ✅ Успешно сохранено записей: {total_count}")
                if zero_price_count > 0 and not quiet:
                    print(f"  ⚠️  Пропущено фьючерсов с ценой 0: {zero_price_count}")

            except Exception as e:
                await db.rollback()
                if not quiet:
                    print(f"  ❌ Ошибка сохранения: {e}")
                raise
    
    if reporter:
        reporter.progress(total_count, total_to_save, "готово")
    elif not quiet:
        print("\n" + "=" * 60)
        print(f"Загрузка {FUTURES_CONFIG['name']} завершена!")
        print("=" * 60)


if __name__ == "__main__":
    asyncio.run(load_moex_futures())
