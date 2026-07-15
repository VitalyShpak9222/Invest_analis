#!/usr/bin/env bash
# Скрипт для обновления всех рыночных данных с MOEX
# Запуск: docker exec -e PYTHONPATH=/app investment-backend-1 bash app/scripts/update_all_moex.sh

set -e

echo "============================================================"
echo "  ОБНОВЛЕНИЕ ВСЕХ РЫНОЧНЫХ ДАННЫХ С MOEX"
echo "  Время начала: $(date '+%Y-%m-%d %H:%M:%S')"
echo "============================================================"

cd /app/app/scripts

echo ""
echo "▶️  Загрузка акций..."
python load_moex_stocks.py

echo ""
echo "▶️  Загрузка облигаций..."
python load_moex_bonds.py

echo ""
echo "▶️  Загрузка ETF..."
python load_moex_etf.py

echo ""
echo "▶️  Загрузка фьючерсов..."
python load_moex_futures.py

echo ""
echo "▶️  Загрузка опционов..."
python load_moex_options.py

echo ""
echo "▶️  Загрузка валют..."
python load_moex_currency.py

echo ""
echo "============================================================"
echo "  ОБНОВЛЕНИЕ ЗАВЕРШЕНО"
echo "  Время окончания: $(date '+%Y-%m-%d %H:%M:%S')"
echo "============================================================"
