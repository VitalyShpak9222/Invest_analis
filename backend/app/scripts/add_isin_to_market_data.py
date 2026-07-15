#!/usr/bin/env python
"""
Добавление колонок isin и secid в таблицу market_data

Запуск:
docker exec -e PYTHONPATH=/app investment-backend-1 python app/scripts/add_isin_to_market_data.py
"""
import asyncio
from sqlalchemy import text
from app.database import engine


async def add_isin_columns():
    """Добавление колонок ISIN и SECID"""
    print("Добавление колонок isin и secid в таблицу market_data...")
    
    async with engine.begin() as conn:
        # Добавляем колонку ISIN
        await conn.execute(text("""
            ALTER TABLE market_data 
            ADD COLUMN IF NOT EXISTS isin VARCHAR(12)
        """))
        print("  ✓ Добавлена колонка isin")
        
        # Добавляем индекс на ISIN
        await conn.execute(text("""
            CREATE INDEX IF NOT EXISTS idx_market_data_isin 
            ON market_data(isin)
        """))
        print("  ✓ Создан индекс на isin")
        
        # Добавляем колонку SECID
        await conn.execute(text("""
            ALTER TABLE market_data 
            ADD COLUMN IF NOT EXISTS secid VARCHAR(50)
        """))
        print("  ✓ Добавлена колонка secid")
        
        await conn.commit()
    
    print("\n✅ Колонки добавлены успешно!")
    print("\nТеперь нужно обновить ISIN для существующих инструментов.")
    print("Для этого запустите скрипт заполнения ISIN:")
    print("  docker exec -e PYTHONPATH=/app investment-backend-1 python app/scripts/fill_isin_from_moex.py")


if __name__ == "__main__":
    asyncio.run(add_isin_columns())
