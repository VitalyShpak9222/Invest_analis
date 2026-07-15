"""
Создание таблиц для выплат: currencies, payments

Запуск:
docker exec -e PYTHONPATH=/app investment-backend-1 python app/scripts/create_payments_tables.py
"""

import asyncio
from app.database import engine, Base
from app.models.payments import Currency, Payment


async def create_payment_tables():
    """Создание таблиц для выплат"""
    print("Создание таблиц для выплат...")
    
    async with engine.begin() as conn:
        # Создаём все таблицы
        await conn.run_sync(Base.metadata.create_all)
    
    print("✅ Таблицы созданы успешно:")
    print("  - currencies (валюты)")
    print("  - payments (единая таблица для всех выплат)")
    print("    Типы выплат: dividend, coupon, amortization, fund_distribution")


if __name__ == "__main__":
    asyncio.run(create_payment_tables())
