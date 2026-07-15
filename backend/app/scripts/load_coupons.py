#!/usr/bin/env python
"""
Скрипт для загрузки купонов и амортизации по облигациям с API MOEX
Запуск: docker exec -e PYTHONPATH=/app investment-backend-1 python app/scripts/load_coupons.py

Источник: https://iss.moex.com/iss/statistics/engines/stock/markets/bonds/bondization/{SECID}.json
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
from app.models.market_data import MarketData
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


def get_bonds_from_db():
    """Получить список всех облигаций из БД"""
    with Session(engine) as session:
        result = session.execute(
            select(MarketData.ticker, MarketData.name)
            .where(MarketData.asset_class == AssetClass.BOND)
            .order_by(MarketData.ticker)
        )
        return result.all()
        except Exception:
            await asyncio.sleep(2)
    return None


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


async def load_coupons():
    """Загрузка купонов и амортизации по облигациям из БД"""
    print("=" * 70)
    print("Загрузка купонов и амортизации по облигациям с API MOEX")
    print("=" * 70)
    
    # Получаем все облигации из БД
    print("\nПолучение списка облигаций из базы данных...")
    bonds = get_bonds_from_db()
    print(f"  Найдено облигаций: {len(bonds)}")
    
    if not bonds:
        print("  ❌ В базе данных нет облигаций!")
        return
    
    total_coupons = 0
    total_amort = 0
    inserted = 0
    updated = 0
    skipped = 0
    no_data = 0
    
    async with AsyncSessionLocal() as db:
        # Гарантируем наличие валют
        await ensure_currency(db, 'RUB')
        await ensure_currency(db, 'USD')
        await ensure_currency(db, 'EUR')
        
        for i, (ticker, name) in enumerate(bonds, 1):
            print(f"[{i}/{len(bonds)}] {ticker}...", end=" ")
            
            try:
                url = f"{MOEX_BASE_URL}/iss/statistics/engines/stock/markets/bonds/bondization/{ticker}.json?from=2020-01-01&iss.only=coupons,amortizations&iss.meta=off"
                data = fetch_json(url)
                
                if not data:
                    print("нет данных")
                    no_data += 1
                    continue
                    
                    # Загружаем купоны
                    if 'coupons' in data and data['coupons'].get('data'):
                        columns = data['coupons'].get('columns', [])
                        
                        for row in data['coupons']['data']:
                            row_dict = dict(zip(columns, row))
                            
                            coupon_date = parse_date(row_dict.get('COUPONDATE'))
                            value = row_dict.get('VALUE')
                            currency = row_dict.get('FACEUNIT', 'RUB')
                            
                            if not value or value == 0:
                                skipped += 1
                                continue
                            
                            # Проверяем наличие такого купона
                            result = await db.execute(
                                select(Payment).where(
                                    Payment.payment_type == PaymentType.COUPON,
                                    Payment.ticker == ticker,
                                    Payment.payment_date == coupon_date
                                )
                            )
                            existing = result.scalar_one_or_none()
                            
                            # Сохраняем все данные из API
                            extra_data = json.dumps(row_dict)
                            
                            if existing:
                                # Обновляем
                                existing.value = float(value)
                                existing.value_percent = float(row_dict.get('VALUEPRC') or 0)
                                existing.coupon_period = row_dict.get('COUPONPERIOD')
                                existing.currency = currency
                                existing.extra_data = extra_data
                                updated += 1
                            else:
                                # Создаём
                                payment = Payment(
                                    payment_type=PaymentType.COUPON,
                                    ticker=ticker,
                                    payment_date=coupon_date,
                                    value=float(value),
                                    value_percent=float(row_dict.get('VALUEPRC') or 0),
                                    coupon_period=row_dict.get('COUPONPERIOD'),
                                    currency=currency,
                                    extra_data=extra_data,
                                    instrument_name=ticker
                                )
                                db.add(payment)
                                inserted += 1
                            
                            total_coupons += 1
                    
                    # Загружаем амортизации
                    if 'amortizations' in data and data['amortizations'].get('data'):
                        columns = data['amortizations'].get('columns', [])
                        
                        for row in data['amortizations']['data']:
                            row_dict = dict(zip(columns, row))
                            
                            coupon_date = parse_date(row_dict.get('COUPONDATE'))
                            value = row_dict.get('VALUE')
                            currency = row_dict.get('FACEUNIT', 'RUB')
                            
                            if not value or value == 0:
                                skipped += 1
                                continue
                            
                            # Проверяем наличие
                            result = await db.execute(
                                select(Payment).where(
                                    Payment.payment_type == PaymentType.AMORTIZATION,
                                    Payment.ticker == ticker,
                                    Payment.payment_date == coupon_date
                                )
                            )
                            existing = result.scalar_one_or_none()
                            
                            # Сохраняем все данные из API
                            extra_data = json.dumps(row_dict)
                            
                            if existing:
                                # Обновляем
                                existing.value = float(value)
                                existing.amortization_size = float(row_dict.get('AMORTIZATIONSIZE') or 0)
                                existing.remaining_nominal = float(row_dict.get('NOMINAL') or 0)
                                existing.currency = currency
                                existing.extra_data = extra_data
                                updated += 1
                            else:
                                # Создаём
                                payment = Payment(
                                    payment_type=PaymentType.AMORTIZATION,
                                    ticker=ticker,
                                    payment_date=coupon_date,
                                    value=float(value),
                                    amortization_size=float(row_dict.get('AMORTIZATIONSIZE') or 0),
                                    remaining_nominal=float(row_dict.get('NOMINAL') or 0),
                                    currency=currency,
                                    extra_data=extra_data,
                                    instrument_name=ticker
                                )
                                db.add(payment)
                                inserted += 1
                            
                            total_amort += 1
                    
                    await db.commit()
                    
                    coupon_count = len(data.get('coupons', {}).get('data', []))
                    amort_count = len(data.get('amortizations', {}).get('data', []))
                    print(f"✓ купонов: {coupon_count}, амортизаций: {amort_count}")
                    
                except Exception as e:
                    print(f"✗ ошибка: {e}")
                    await db.rollback()
                
                await asyncio.sleep(0.3)
    
    print("\n" + "=" * 70)
    print(f"Загрузка купонов и амортизации завершена!")
    print(f"  Всего облигаций: {len(bonds)}")
    print(f"  С данными: {len(bonds) - no_data}")
    print(f"  Без данных: {no_data}")
    print(f"  Купонов всего: {total_coupons}")
    print(f"  Амортизаций всего: {total_amort}")
    print(f"  Добавлено: {inserted}")
    print(f"  Обновлено: {updated}")
    print(f"  Пропущено: {skipped}")
    print("=" * 70)


if __name__ == "__main__":
    asyncio.run(load_coupons())
