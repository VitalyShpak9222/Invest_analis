#!/usr/bin/env python
"""
Скрипт для загрузки дивидендов по акциям с API MOEX
Получает список акций из БД и загружает дивиденды для каждой

Запуск: docker exec -e PYTHONPATH=/app investment-backend-1 python app/scripts/load_dividends.py

Источник: http://iss.moex.com/iss/securities/{SECID}/dividends.json
"""
import asyncio
import sys
import json
import urllib.request
import urllib.error
from datetime import datetime
sys.path.insert(0, '/app')

from sqlalchemy import text, select
from sqlalchemy.orm import Session
from app.database import AsyncSessionLocal, engine
from app.models.payments import Currency, Payment, PaymentType
from app.models.market_data import MarketData, DataSource
from app.models.portfolio import AssetClass


# Базовый URL API MOEX
MOEX_BASE_URL = "http://iss.moex.com/iss"

HEADERS = {
    'User-Agent': 'Mozilla/5.0'
}


def fetch_json(url, retries=3):
    """Загрузка JSON с повторными попытками"""
    for attempt in range(retries):
        try:
            req = urllib.request.Request(url, headers=HEADERS)
            with urllib.request.urlopen(req, timeout=30) as response:
                if response.status == 200:
                    return json.loads(response.read().decode('utf-8'))
                else:
                    print(f"HTTP {response.status}", end=" ")
                    return None
        except urllib.error.HTTPError as e:
            print(f"HTTPError {e.code} {e.reason}", end=" ")
            return None
        except urllib.error.URLError as e:
            print(f"URLError {e.reason}", end=" ")
            asyncio.run(asyncio.sleep(2))
        except Exception as e:
            print(f"Exception {type(e).__name__}", end=" ")
            asyncio.run(asyncio.sleep(2))
    return None


def get_stocks_from_db():
    """Получить список всех акций из БД"""
    with Session(engine) as session:
        result = session.execute(
            select(MarketData.ticker, MarketData.name, MarketData.currency)
            .where(MarketData.asset_class == AssetClass.STOCK)
            .order_by(MarketData.ticker)
        )
        return result.all()


def parse_date(date_str):
    """Парсинг даты из строки"""
    if not date_str:
        return None
    try:
        if ' ' in date_str:
            return datetime.strptime(date_str, "%Y-%m-%d %H:%M:%S")
        else:
            return datetime.strptime(date_str, "%Y-%m-%d")
    except ValueError:
        return None


async def ensure_currency(session, currency_code):
    """Гарантирует наличие валюты в БД"""
    if not currency_code:
        currency_code = 'RUB'
    
    result = await session.execute(
        select(Currency).where(Currency.code == currency_code)
    )
    currency = result.scalar_one_or_none()
    
    if not currency:
        currency = Currency(
            code=currency_code,
            name=currency_code,
            symbol=currency_code
        )
        session.add(currency)
        await session.flush()
    
    return currency


async def ensure_currency(session, currency_code):
    """Гарантирует наличие валюты в БД"""
    if not currency_code:
        currency_code = 'RUB'
    
    result = await session.execute(
        select(Currency).where(Currency.code == currency_code)
    )
    currency = result.scalar_one_or_none()
    
    if not currency:
        currency = Currency(
            code=currency_code,
            name=currency_code,
            symbol=currency_code
        )
        session.add(currency)
        await session.flush()
    
    return currency


async def load_dividends():
    """Загрузка дивидендов по акциям из БД"""
    print("=" * 70)
    print("Загрузка дивидендов по акциям с API MOEX")
    print("=" * 70)
    
    # Получаем все акции из БД
    print("\nПолучение списка акций из базы данных...")
    stocks = get_stocks_from_db()
    print(f"  Найдено акций: {len(stocks)}")
    
    if not stocks:
        print("  ❌ В базе данных нет акций!")
        return
    
    total = 0
    inserted = 0
    updated = 0
    skipped = 0
    no_data = 0
    
    async with AsyncSessionLocal() as db:
        # Гарантируем наличие валют
        await ensure_currency(db, 'RUB')
        await ensure_currency(db, 'USD')
        await ensure_currency(db, 'EUR')
        
        for i, (ticker, name, currency) in enumerate(stocks, 1):
            print(f"[{i}/{len(stocks)}] {ticker}...", end=" ")
            
            try:
                url = f"{MOEX_BASE_URL}/iss/securities/{ticker}/dividends.json?iss.meta=off"
                data = fetch_json(url)
                
                if not data or 'dividends' not in data or not data['dividends'].get('data'):
                    print("нет данных")
                    no_data += 1
                    continue
                
                columns = data['dividends'].get('columns', [])
                print(f" ({len(data['dividends']['data'])} записей)", end="")
                
                for row in data['dividends']['data']:
                    row_dict = dict(zip(columns, row))
                    
                    # Маппинг полей API MOEX
                    record_date = parse_date(row_dict.get('registryclosedate'))
                    value = row_dict.get('value')
                    currency = row_dict.get('currencyid', 'RUB')
                    
                    if not value or value == 0:
                        skipped += 1
                        continue
                    
                    # Проверяем наличие такой выплаты
                    result = await db.execute(
                        select(Payment).where(
                            Payment.payment_type == PaymentType.DIVIDEND,
                            Payment.ticker == ticker,
                            Payment.record_date == record_date
                        )
                    )
                    existing = result.scalar_one_or_none()
                    
                    # Сохраняем все дополнительные данные из API
                    extra_data = json.dumps({k: v for k, v in row_dict.items() 
                                           if k not in ['registryclosedate', 'value', 'currencyid']})
                    
                    if existing:
                        # Обновляем существующую запись
                        existing.value = float(value)
                        existing.currency = currency
                        existing.extra_data = extra_data
                        updated += 1
                    else:
                        # Создаём новую запись
                        payment = Payment(
                            payment_type=PaymentType.DIVIDEND,
                            ticker=ticker,
                            record_date=record_date,
                            value=float(value),
                            currency=currency,
                            extra_data=extra_data,
                            instrument_name=name or ticker
                        )
                        db.add(payment)
                        inserted += 1
                    
                    total += 1
                
                await db.commit()
                print(" ✓")
                
            except Exception as e:
                print(f" ✗ ошибка: {e}")
                await db.rollback()
            
            await asyncio.sleep(0.3)
    
    print("\n" + "=" * 70)
    print(f"Загрузка дивидендов завершена!")
    print(f"  Всего акций: {len(stocks)}")
    print(f"  С данными: {len(stocks) - no_data}")
    print(f"  Без данных: {no_data}")
    print(f"  Всего выплат: {total}")
    print(f"  Добавлено: {inserted}")
    print(f"  Обновлено: {updated}")
    print(f"  Пропущено (нулевые): {skipped}")
    print("=" * 70)


if __name__ == "__main__":
    asyncio.run(load_dividends())
