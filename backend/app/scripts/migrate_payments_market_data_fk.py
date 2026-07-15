#!/usr/bin/env python
"""
Добавляет связь payments -> market_data через внешний ключ market_data_id.

Что делает:
1) Добавляет колонку payments.market_data_id (если её нет)
2) Заполняет market_data_id по совпадению ticker
3) Добавляет FK constraint на market_data(id)
4) Добавляет индекс на payments.market_data_id

Запуск:
docker exec -e PYTHONPATH=/app investment-backend-1 python app/scripts/migrate_payments_market_data_fk.py
"""

import asyncio

from sqlalchemy import text

from app.database import engine


SQL_ADD_COLUMN = """
ALTER TABLE payments
ADD COLUMN IF NOT EXISTS market_data_id INTEGER;
"""

SQL_BACKFILL = """
UPDATE payments p
SET market_data_id = md.id
FROM market_data md
WHERE p.market_data_id IS NULL
  AND p.ticker = md.ticker;
"""

SQL_ADD_FK = """
DO $$
BEGIN
    IF NOT EXISTS (
        SELECT 1
        FROM pg_constraint
        WHERE conname = 'fk_payments_market_data_id'
    ) THEN
        ALTER TABLE payments
        ADD CONSTRAINT fk_payments_market_data_id
        FOREIGN KEY (market_data_id) REFERENCES market_data(id)
        ON UPDATE CASCADE
        ON DELETE SET NULL;
    END IF;
END $$;
"""

SQL_ADD_INDEX = """
CREATE INDEX IF NOT EXISTS ix_payments_market_data_id
ON payments (market_data_id);
"""


async def migrate() -> None:
    async with engine.begin() as conn:
        await conn.execute(text(SQL_ADD_COLUMN))
        await conn.execute(text(SQL_BACKFILL))
        await conn.execute(text(SQL_ADD_FK))
        await conn.execute(text(SQL_ADD_INDEX))
    print("Migration done: payments.market_data_id linked to market_data.id")


if __name__ == "__main__":
    asyncio.run(migrate())
