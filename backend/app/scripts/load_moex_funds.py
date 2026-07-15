#!/usr/bin/env python
"""
Скрипт для загрузки данных по фондам с API Московской биржи (MOEX)
Запускать: docker exec -e PYTHONPATH=/app investment-backend-1 python app/scripts/load_moex_funds.py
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


async def get_pifs_list(session, quiet: bool = False):
    """Получение списка ПИФов"""
    url = f"{MOEX_BASE_URL}/securities.json?group_by=funds&limit=500"
    data = await fetch_json(session, url, quiet=quiet)
    
    if not data or 'securities' not in data or 'data' not in data['securities']:
        return []
    
    columns = data['securities'].get('columns', [])
    if not quiet:
        print(f"    Колонки ПИФов: {columns[:10]}...")
    
    securities = []
    for row in data['securities']['data']:
        sec = {}
        for i, col in enumerate(columns):
            if i < len(row):
                sec[col] = row[i]
        
        if sec.get('secid'):
            securities.append({
                'ticker': sec.get('secid'),
                'name': sec.get('name') or sec.get('shortname') or sec.get('secid'),
                'shortname': sec.get('shortname'),
                'type': 'ПИФ',
            })
    
    return securities


async def get_etf_list(session, quiet: bool = False):
    """Получение списка ETF (биржевых фондов)"""
    url = f"{MOEX_BASE_URL}/engines/stock/markets/shares/boards/TQTF/securities.json"
    data = await fetch_json(session, url, quiet=quiet)
    
    if not data or 'securities' not in data or 'data' not in data['securities']:
        return []
    
    columns = data['securities'].get('columns', [])
    if not quiet:
        print(f"    Колонки ETF: {columns[:10]}...")
    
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
                'type': 'ETF',
                'prev_price': sec.get('PREVPRICE'),
            })
    
    return securities


async def get_etf_market_data(session, tickers, quiet: bool = False):
    """Получение рыночных данных для ETF"""
    if not tickers:
        return {}
    
    all_data = {}
    
    # Загружаем пакетами по 50
    for i in range(0, len(tickers), 50):
        batch = tickers[i:i + 50]
        secids = ','.join(batch)
        url = f"{MOEX_BASE_URL}/engines/stock/markets/shares/boards/TQTF/securities.json?secid={secids}&iss.meta=off"
        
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
                    last_price = row_data.get('LAST') or row_data.get('PREVPRICE') or 0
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


async def load_moex_funds(reporter: Optional[SyncProgressReporter] = None):
    """Загрузка данных по фондам с MOEX"""
    quiet = reporter is not None
    if not quiet:
        print("=" * 60)
        print("Загрузка фондов и ETF с MOEX")
        print("=" * 60)
    
    all_securities = []
    
    async with aiohttp.ClientSession() as session:
        # Загружаем ПИФы
        if not quiet:
            print("\nЗагрузка ПИФов...")
        pifs = await get_pifs_list(session, quiet=quiet)
        if not quiet:
            print(f"  Найдено ПИФов: {len(pifs)}")
        all_securities.extend(pifs)
        
        # Загружаем ETF
        if not quiet:
            print("\nЗагрузка ETF...")
        etfs = await get_etf_list(session, quiet=quiet)
        if not quiet:
            print(f"  Найдено ETF: {len(etfs)}")
        
        # Получаем рыночные данные для ETF
        if not quiet:
            print("  Загрузка рыночных данных для ETF...")
        etf_tickers = [e['ticker'] for e in etfs]
        etf_market_data = await get_etf_market_data(session, etf_tickers, quiet=quiet)
        if not quiet:
            print(f"  Получено рыночных данных: {len(etf_market_data)}")
        
        # Добавляем цены к ETF
        for etf in etfs:
            md = etf_market_data.get(etf['ticker'], {})
            etf['last_price'] = md.get('last_price', etf.get('prev_price', 0))
            etf['open_price'] = md.get('open_price', 0)
            etf['high_price'] = md.get('high_price', 0)
            etf['low_price'] = md.get('low_price', 0)
            etf['volume'] = md.get('volume', 0)
        
        all_securities.extend(etfs)
        
        if not quiet:
            print(f"\nВсего найдено фондов: {len(all_securities)}")
        
        # Сохраняем в базу
        if not quiet:
            print("  Сохранение в базу...")

        total_to_save = sum(1 for s in all_securities if s.get("ticker"))
        insert_count = 0
        if reporter:
            reporter.progress(0, total_to_save, "запись в БД")
        
        async with AsyncSessionLocal() as db:
            try:
                # Удаляем старые данные для фондов и ETF
                await db.execute(text("DELETE FROM market_data WHERE asset_class IN ('FUND', 'ETF')"))
                await db.commit()
                if not quiet:
                    print("    Удалены старые данные фондов")
                
                # Вставляем пакетами
                batch = []
                
                for sec in all_securities:
                    ticker = sec.get('ticker')
                    if not ticker:
                        continue
                    
                    asset_class = 'ETF' if sec.get('type') == 'ETF' else 'FUND'
                    
                    batch.append({
                        'ticker': ticker,
                        'name': sec.get('name') or ticker,
                        'asset_class': asset_class,
                        'last_price': float(sec.get('last_price', 0) or 0),
                        'open_price': float(sec.get('open_price', 0) or 0),
                        'high_price': float(sec.get('high_price', 0) or 0),
                        'low_price': float(sec.get('low_price', 0) or 0),
                        'close_price': float(sec.get('last_price', 0) or 0),
                        'volume': int(sec.get('volume', 0) or 0),
                        'currency': 'RUB',
                        'sector': 'ETF' if asset_class == 'ETF' else 'ПИФ',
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
                            reporter.progress(insert_count, total_to_save, "")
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
                    reporter.progress(insert_count, total_to_save, "сохранено")
                elif not quiet:
                    print(f"  Успешно сохранено: {insert_count}")

            except Exception as e:
                await db.rollback()
                if not quiet:
                    print(f"  Ошибка сохранения: {e}")
                raise
    
    if reporter:
        reporter.progress(insert_count, total_to_save, "готово")
    elif not quiet:
        print("\n" + "=" * 60)
        print("Загрузка фондов завершена!")
        print("=" * 60)


if __name__ == "__main__":
    asyncio.run(load_moex_funds())
