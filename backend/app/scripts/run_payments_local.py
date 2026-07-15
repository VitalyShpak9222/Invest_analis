#!/usr/bin/env python
"""
Скрипт для загрузки всех выплат с API MOEX
Запуск на локальной машине (не в Docker):

1. Установите зависимости:
   pip install sqlalchemy aiohttp psycopg2-binary asyncpg

2. Настройте DATABASE_URL:
   export DATABASE_URL="postgresql+asyncpg://user:password@host:5432/dbname"

3. Запустите:
   python run_payments_local.py
"""
import asyncio
import sys
import os

# Добавляем backend в path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from scripts.load_dividends import load_dividends
from scripts.load_coupons import load_coupons
from scripts.load_fund_payments import load_fund_payments


async def main():
    """Загрузка всех выплат"""
    print("=" * 70)
    print("ЗАГРУЗКА ВСЕХ ВЫПЛАТ С API MOEX")
    print("=" * 70)
    print()
    
    # Проверяем DATABASE_URL
    if not os.getenv('DATABASE_URL'):
        print("❌ Ошибка: DATABASE_URL не установлен!")
        print("Установите переменную окружения:")
        print('  export DATABASE_URL="postgresql+asyncpg://user:pass@host:5432/db"')
        return
    
    try:
        # 1. Дивиденды
        await load_dividends()
        print()
        
        # 2. Купоны
        await load_coupons()
        print()
        
        # 3. Выплаты фондов
        await load_fund_payments()
        
        print("\n" + "=" * 70)
        print("✅ ВСЕ ВЫПЛАТЫ ЗАГРУЖЕНЫ УСПЕШНО!")
        print("=" * 70)
        
    except Exception as e:
        print(f"\n❌ Ошибка: {e}")
        import traceback
        traceback.print_exc()


if __name__ == "__main__":
    asyncio.run(main())
