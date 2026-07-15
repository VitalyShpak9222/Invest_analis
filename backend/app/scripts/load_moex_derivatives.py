#!/usr/bin/env python
"""
Скрипт для загрузки данных по ETF, фьючерсам и опционам с API Московской биржи (MOEX)
Запускать: docker exec -e PYTHONPATH=/app investment-backend-1 python app/scripts/load_moex_derivatives.py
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

# Конфигурация для загрузки
DERIVATIVES_CONFIG = {
    'etf': {
        'url': 'http://iss.moex.com/iss/engines/stock/markets/etf/securities.json',
        'market_url': 'http://iss.moex.com/iss/engines/stock/markets/etf/securities.json',
        'name': 'ETF',
        'asset_class': 'ETF'
    },
    'futures': {
        'url': 'http://iss.moex.com/iss/engines/futures/markets/forts/securities.json',
        'market_url': 'http://iss.moex.com/iss/engines/futures/markets/forts/securities.json',
        'name': 'Фьючерсы',
        'asset_class': 'FUTURES'
    },
    'options': {
        'url': 'http://iss.moex.com/iss/engines/futures/markets/options/securities.json',
        'market_url': 'http://iss.moex.com/iss/engines/futures/markets/options/securities.json',
        'name': 'Опционы',
        'asset_class': 'OPTIONS'
    }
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


async def get_securities_list(session, config, quiet: bool = False):
    """Получение списка ценных бумаг"""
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
        
        if sec.get('SECID') or sec.get('secid'):
            ticker = sec.get('SECID') or sec.get('secid')
            securities.append({
                'ticker': ticker,
                'name': sec.get('SECNAME') or sec.get('SHORTNAME') or ticker,
                'shortname': sec.get('SHORTNAME'),
                'board': sec.get('BOARDID') or sec.get('boardid'),
                'prev_price': sec.get('PREVSETTLEPRICE') or sec.get('PREVPRICE'),
            })
    
    return securities


async def get_market_data(session, tickers, market_url, batch_size=50, quiet: bool = False):
    """Получение рыночных данных"""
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
                    # Используем LAST или SETTLEPRICE для деривативов
                    last_price = row_data.get('LAST') or row_data.get('SETTLEPRICE') or 0
                    open_price = row_data.get('OPEN') or 0
                    high_price = row_data.get('HIGH') or 0
                    low_price = row_data.get('LOW') or 0
                    volume = row_data.get('VOLTODAY') or row_data.get('QUANTITY') or 0
                    
                    all_data[ticker] = {
                        'last_price': float(last_price) if last_price else 0,
                        'open_price': float(open_price) if open_price else 0,
                        'high_price': float(high_price) if high_price else 0,
                        'low_price': float(low_price) if low_price else 0,
                        'volume': int(volume) if volume else 0,
                    }
        
        await asyncio.sleep(0.5)
    
    return all_data


async def load_derivatives(reporter: Optional[SyncProgressReporter] = None):
    """Загрузка данных по ETF, фьючерсам и опционам"""
    quiet = reporter is not None
    if not quiet:
        print("=" * 60)
        print("Загрузка ETF, фьючерсов и опционов с MOEX")
        print("=" * 60)
    
    async with aiohttp.ClientSession() as session:
        for deriv_type, config in DERIVATIVES_CONFIG.items():
            if not quiet:
                print(f"\nЗагрузка {config['name']}...")
            
            # Получаем список ценных бумаг
            securities = await get_securities_list(session, config, quiet=quiet)
            if not quiet:
                print(f"  Найдено: {len(securities)}")
            
            if not securities:
                if not quiet:
                    print(f"  Нет данных для {config['name']}, пропускаем...")
                continue
            
            tickers = [s['ticker'] for s in securities]
            
            # Получаем рыночные данные
            if not quiet:
                print("  Загрузка рыночных данных...")
            market_data = await get_market_data(session, tickers, config['market_url'], quiet=quiet)
            if not quiet:
                print(f"  Получено рыночных данных: {len(market_data)}")
            
            # Сохраняем в базу
            if not quiet:
                print("  Сохранение в базу...")

            total_to_save = sum(1 for s in securities if s.get("ticker"))
            insert_count = 0
            if reporter:
                reporter.progress(0, total_to_save, config["name"][:28])
            
            async with AsyncSessionLocal() as db:
                try:
                    # Удаляем старые данные для этого типа
                    await db.execute(text(f"DELETE FROM market_data WHERE asset_class = '{config['asset_class']}'"))
                    await db.commit()
                    if not quiet:
                        print(f"    Удалены старые данные {config['name']}")
                    
                    # Вставляем пакетами
                    batch = []
                    
                    for sec in securities:
                        ticker = sec.get('ticker')
                        if not ticker:
                            continue
                        
                        md = market_data.get(ticker, {})
                        
                        # Если нет рыночных данных, используем цену из списка
                        last_price = md.get('last_price', 0)
                        if not last_price and sec.get('prev_price'):
                            last_price = float(sec.get('prev_price', 0))
                        
                        batch.append({
                            'ticker': ticker,
                            'name': sec.get('name') or ticker,
                            'asset_class': config['asset_class'],
                            'last_price': float(last_price) if last_price else 0,
                            'open_price': float(md.get('open_price', 0) or 0),
                            'high_price': float(md.get('high_price', 0) or 0),
                            'low_price': float(md.get('low_price', 0) or 0),
                            'close_price': float(md.get('last_price', 0) or 0),
                            'volume': int(md.get('volume', 0) or 0),
                            'currency': 'RUB',
                            'sector': sec.get('board', 'Прочее') or 'Прочее',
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
                                        volume = EXCLUDED.volume
                                """),
                                batch
                            )
                            insert_count += len(batch)
                            if reporter:
                                reporter.progress(insert_count, total_to_save, config["name"][:20])
                            elif not quiet:
                                print(f"    Сохранено {insert_count}...")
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
                                    volume = EXCLUDED.volume
                            """),
                            batch
                        )
                        insert_count += len(batch)
                    
                    await db.commit()
                    if reporter:
                        reporter.progress(insert_count, total_to_save, config["name"][:20])
                    elif not quiet:
                        print(f"  Успешно сохранено: {insert_count}")
                    
                except Exception as e:
                    await db.rollback()
                    if not quiet:
                        print(f"  Ошибка сохранения: {e}")
                    raise
            
            await asyncio.sleep(1)
    
    if not quiet:
        print("\n" + "=" * 60)
        print("Загрузка деривативов завершена!")
        print("=" * 60)


if __name__ == "__main__":
    asyncio.run(load_derivatives())
