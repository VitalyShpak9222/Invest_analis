#!/usr/bin/env python
"""
Скрипт для загрузки всех выплат с API MOEX в единую таблицу payments
Запуск: docker exec -e PYTHONPATH=/app investment-backend-1 python app/scripts/load_all_payments.py

Источники:
- Дивиденды: http://iss.moex.com/iss/securities/{SECID}/dividends.json
- Купоны: https://iss.moex.com/iss/statistics/engines/stock/markets/bonds/bondization/{SECID}.json
"""
import asyncio
import aiohttp
import sys
import json
from datetime import datetime
sys.path.insert(0, '/app')

from sqlalchemy import text, select
from app.database import AsyncSessionLocal
from app.models.payments import Currency, Payment, PaymentType


# Базовый URL API MOEX
MOEX_BASE_URL = "http://iss.moex.com/iss"

# Тикеры акций для дивидендов
DIVIDEND_STOCKS = [
    'SBER', 'GAZP', 'LKOH', 'ROSN', 'NVTK', 'MTSS', 'SNGS', 'SNGSP',
    'HYDR', 'FEES', 'MOEX', 'AFKS', 'RTKM', 'RTKMP', 'VTBR', 'BSPB',
    'MAGN', 'CHMF', 'NLMK', 'TATN', 'TATNP', 'RUAL', 'PIKK', 'VKCO',
    'OZON', 'TCSG', 'T', 'YNDX', 'POLY', 'SELG'
]

# Тикеры облигаций для купонов
COUPON_BONDS = [
    'SU26209RMFS5', 'SU26218RMFS4', 'SU26229RMFS1', 'SU26235RMFS8',
    'SU25084RMFS0', 'SU25087RMFS3', 'SU25088RMFS1', 'SU25089RMFS9',
    'SU29014RMFS2', 'SU29027RMFS9', 'SU29032RMFS6', 'SU29036RMFS7',
    'SU24025RMFS1', 'SU24026RMFS8', 'SU24027RMFS6', 'SU24028RMFS4',
    'RU000A1034W4', 'RU000A1035B7', 'RU000A1035M3', 'RU000A1035N1'
]

# Тикеры фондов для выплат
FUND_ETF = [
    'TMOS', 'SBGB', 'SBCP', 'LQDT', 'VTBX', 'EQMX', 'RUSA',
    'RGBIT', 'BITF', 'USDB', 'EURS', 'TUSD', 'TEUR', 'TCNY',
    'TGLD', 'TSLV', 'TMAG'
]


async def fetch_json(session, url, retries=3):
    """Загрузка JSON с повторными попытками"""
    for attempt in range(retries):
        try:
            async with session.get(url, timeout=aiohttp.ClientTimeout(total=30)) as response:
                if response.status == 200:
                    return await response.json()
                elif response.status >= 500:
                    await asyncio.sleep(2)
                else:
                    return None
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


async def load_dividends(session, session_http, tickers):
    """Загрузка дивидендов по акциям"""
    print("\n" + "=" * 70)
    print("Загрузка дивидендов по акциям...")
    print("=" * 70)
    
    total = 0
    inserted = 0
    updated = 0
    skipped = 0
    
    for i, ticker in enumerate(tickers, 1):
        print(f"[{i}/{len(tickers)}] {ticker}...", end=" ")
        
        try:
            url = f"{MOEX_BASE_URL}/iss/securities/{ticker}/dividends.json?iss.meta=off"
            data = await fetch_json(session_http, url)
            
            if not data or 'dividends' not in data or not data['dividends'].get('data'):
                print("нет данных")
                continue
            
            columns = data['dividends'].get('columns', [])
            
            for row in data['dividends']['data']:
                row_dict = dict(zip(columns, row))
                
                # Маппинг полей API MOEX
                record_date = parse_date(row_dict.get('registryclosedate'))
                value = row_dict.get('value')
                currency = row_dict.get('currencyid', 'RUB')
                
                if not value or value == 0:
                    skipped += 1
                    continue
                
                # Проверяем наличие
                result = await session.execute(
                    select(Payment).where(
                        Payment.payment_type == PaymentType.DIVIDEND,
                        Payment.ticker == ticker,
                        Payment.record_date == record_date
                    )
                )
                existing = result.scalar_one_or_none()
                
                extra_data = json.dumps({k: v for k, v in row_dict.items() if k not in ['registryclosedate', 'value', 'currencyid']})
                
                if existing:
                    existing.value = float(value)
                    existing.currency = currency
                    existing.extra_data = extra_data
                    updated += 1
                else:
                    payment = Payment(
                        payment_type=PaymentType.DIVIDEND,
                        ticker=ticker,
                        record_date=record_date,
                        value=float(value),
                        currency=currency,
                        extra_data=extra_data,
                        instrument_name=ticker
                    )
                    session.add(payment)
                    inserted += 1
                
                total += 1
            
            await session.commit()
            print(f"✓ {len(data['dividends']['data'])} записей")
            
        except Exception as e:
            print(f"✗ ошибка: {e}")
            await session.rollback()
        
        await asyncio.sleep(0.3)
    
    return total, inserted, updated, skipped


async def load_coupons(session, session_http, tickers):
    """Загрузка купонов и амортизации по облигациям"""
    print("\n" + "=" * 70)
    print("Загрузка купонов и амортизации по облигациям...")
    print("=" * 70)
    
    total_coupons = 0
    total_amort = 0
    inserted = 0
    updated = 0
    skipped = 0
    
    for i, ticker in enumerate(tickers, 1):
        print(f"[{i}/{len(tickers)}] {ticker}...", end=" ")
        
        try:
            url = f"{MOEX_BASE_URL}/iss/statistics/engines/stock/markets/bonds/bondization/{ticker}.json?from=2020-01-01&iss.only=coupons,amortizations&iss.meta=off"
            data = await fetch_json(session_http, url)
            
            if not data:
                print("нет данных")
                continue
            
            # Купоны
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
                    
                    result = await session.execute(
                        select(Payment).where(
                            Payment.payment_type == PaymentType.COUPON,
                            Payment.ticker == ticker,
                            Payment.payment_date == coupon_date
                        )
                    )
                    existing = result.scalar_one_or_none()
                    
                    extra_data = json.dumps(row_dict)
                    
                    if existing:
                        existing.value = float(value)
                        existing.value_percent = float(row_dict.get('VALUEPRC') or 0)
                        existing.coupon_period = row_dict.get('COUPONPERIOD')
                        existing.currency = currency
                        existing.extra_data = extra_data
                        updated += 1
                    else:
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
                        session.add(payment)
                        inserted += 1
                    
                    total_coupons += 1
            
            # Амортизации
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
                    
                    result = await session.execute(
                        select(Payment).where(
                            Payment.payment_type == PaymentType.AMORTIZATION,
                            Payment.ticker == ticker,
                            Payment.payment_date == coupon_date
                        )
                    )
                    existing = result.scalar_one_or_none()
                    
                    extra_data = json.dumps(row_dict)
                    
                    if existing:
                        existing.value = float(value)
                        existing.amortization_size = float(row_dict.get('AMORTIZATIONSIZE') or 0)
                        existing.remaining_nominal = float(row_dict.get('NOMINAL') or 0)
                        existing.currency = currency
                        existing.extra_data = extra_data
                        updated += 1
                    else:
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
                        session.add(payment)
                        inserted += 1
                    
                    total_amort += 1
            
            await session.commit()
            print(f"✓ купонов: {len(data.get('coupons', {}).get('data', []))}, амортизаций: {len(data.get('amortizations', {}).get('data', []))}")
            
        except Exception as e:
            print(f"✗ ошибка: {e}")
            await session.rollback()
        
        await asyncio.sleep(0.3)
    
    return total_coupons + total_amort, inserted, updated, skipped


async def load_fund_payments(session, session_http, tickers):
    """Загрузка выплат по фондам"""
    print("\n" + "=" * 70)
    print("Загрузка выплат по фондам (ETF, БПИФ)...")
    print("=" * 70)
    
    total = 0
    inserted = 0
    updated = 0
    skipped = 0
    
    for i, ticker in enumerate(tickers, 1):
        print(f"[{i}/{len(tickers)}] {ticker}...", end=" ")
        
        try:
            url = f"{MOEX_BASE_URL}/iss/securities/{ticker}/dividends.json?iss.meta=off"
            data = await fetch_json(session_http, url)
            
            if not data or 'dividends' not in data or not data['dividends'].get('data'):
                print("нет данных")
                continue
            
            columns = data['dividends'].get('columns', [])
            
            for row in data['dividends']['data']:
                row_dict = dict(zip(columns, row))
                
                record_date = parse_date(row_dict.get('registryclosedate'))
                value = row_dict.get('value')
                currency = row_dict.get('currencyid', 'RUB')
                
                if not value or value == 0:
                    skipped += 1
                    continue
                
                result = await session.execute(
                    select(Payment).where(
                        Payment.payment_type == PaymentType.FUND_DISTRIBUTION,
                        Payment.ticker == ticker,
                        Payment.record_date == record_date
                    )
                )
                existing = result.scalar_one_or_none()
                
                extra_data = json.dumps(row_dict)
                
                if existing:
                    existing.value = float(value)
                    existing.currency = currency
                    existing.extra_data = extra_data
                    updated += 1
                else:
                    payment = Payment(
                        payment_type=PaymentType.FUND_DISTRIBUTION,
                        ticker=ticker,
                        record_date=record_date,
                        value=float(value),
                        currency=currency,
                        extra_data=extra_data,
                        instrument_name=ticker
                    )
                    session.add(payment)
                    inserted += 1
                
                total += 1
            
            await session.commit()
            print(f"✓ {len(data['dividends']['data'])} записей")
            
        except Exception as e:
            print(f"✗ ошибка: {e}")
            await session.rollback()
        
        await asyncio.sleep(0.3)
    
    return total, inserted, updated, skipped


async def main():
    """Основная функция"""
    print("=" * 70)
    print("ЗАГРУЗКА ВСЕХ ВЫПЛАТ С API MOEX")
    print("=" * 70)
    
    async with AsyncSessionLocal() as db:
        async with aiohttp.ClientSession() as session:
            # Гарантируем наличие RUB
            await ensure_currency(db, 'RUB')
            await ensure_currency(db, 'USD')
            await ensure_currency(db, 'EUR')
            
            # Загружаем дивиденды
            div_stats = await load_dividends(db, session, DIVIDEND_STOCKS)
            
            # Загружаем купоны
            coupon_stats = await load_coupons(db, session, COUPON_BONDS)
            
            # Загружаем выплаты по фондам
            fund_stats = await load_fund_payments(db, session, FUND_ETF)
    
    print("\n" + "=" * 70)
    print("ИТОГИ ЗАГРУЗКИ")
    print("=" * 70)
    print(f"Дивиденды:       {div_stats[0]} всего, {div_stats[1]} добавлено, {div_stats[2]} обновлено")
    print(f"Купоны:          {coupon_stats[0]} всего, {coupon_stats[1]} добавлено, {coupon_stats[2]} обновлено")
    print(f"Выплаты фондов:  {fund_stats[0]} всего, {fund_stats[1]} добавлено, {fund_stats[2]} обновлено")
    print(f"\nВСЕГО: {div_stats[0] + coupon_stats[0] + fund_stats[0]} выплат")
    print("=" * 70)


if __name__ == "__main__":
    asyncio.run(main())
