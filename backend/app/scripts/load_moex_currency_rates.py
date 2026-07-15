#!/usr/bin/env python
"""
Загрузка валютных пар и курсов MOEX в таблицу currency_pair_rates.

Запуск:
docker exec -e PYTHONPATH=/app investment-backend-1 python app/scripts/load_moex_currency_rates.py
"""
import asyncio
import re
import sys
from datetime import datetime, timezone

import aiohttp
from sqlalchemy import text

sys.path.insert(0, "/app")

from app.database import AsyncSessionLocal  # noqa: E402
from app.models.currency_pair_rate import CurrencyPairRate  # noqa: E402

MOEX_BASE_URL = "http://iss.moex.com/iss"
CURRENCY_URL = f"{MOEX_BASE_URL}/engines/currency/markets/selt/securities.json"
PAGE_LIMIT = 500
KNOWN_CCY = {"RUB", "USD", "EUR", "CNY", "GBP", "JPY", "CHF", "HKD", "TRY", "BYN", "KZT", "AED"}


def _parse_float(v):
    if v in (None, ""):
        return None
    try:
        return float(v)
    except (ValueError, TypeError):
        return None


def _extract_pair(secid: str, secname: str, shortname: str):
    # 1) Приоритет — явная пара в имени (USD/RUB)
    txt = f"{secname or ''} {shortname or ''}".upper()
    m = re.search(r"([A-Z]{3})\s*/\s*([A-Z]{3})", txt)
    if m:
        return m.group(1), m.group(2)

    # 2) Формат SECID с кодом пары внутри: USDRUB..., EURRUB..., CNYRUB...
    s = (secid or "").upper()
    mm = re.match(r"^([A-Z]{3})([A-Z]{3})", s)
    if mm:
        b, q = mm.group(1), mm.group(2)
        if b in KNOWN_CCY and q in KNOWN_CCY:
            return b, q

    # 3) Частый формат SECID: USD000UTSTOM -> USD/RUB
    if len(s) >= 3:
        base = s[:3]
        if base in KNOWN_CCY:
            return base, "RUB"

    # 4) Попытка из буквенных токенов имени/shortname
    tokens = re.findall(r"[A-Z]{3}", txt)
    for i in range(len(tokens) - 1):
        b, q = tokens[i], tokens[i + 1]
        if b in KNOWN_CCY and q in KNOWN_CCY:
            return b, q

    # 5) Fallback
    return None, None


async def fetch_json(session, url, retries=3):
    for _ in range(retries):
        try:
            async with session.get(url, timeout=aiohttp.ClientTimeout(total=60)) as response:
                if response.status == 200:
                    return await response.json()
        except Exception:
            await asyncio.sleep(1)
    return None


def _row_to_dict(columns, row):
    return {columns[i]: row[i] for i in range(min(len(columns), len(row)))}


async def fetch_all_currency_pages(session):
    """
    Грузим currency/selt pages c securities+marketdata.
    Это минимальное число запросов: O(кол-во страниц), без запроса на каждый SECID.
    """
    all_sec_rows = []
    all_md_rows = []
    sec_cols = []
    md_cols = []
    start = 0
    page_no = 0
    seen_signatures = set()
    while True:
        page_no += 1
        url = (
            f"{CURRENCY_URL}?iss.meta=off"
            f"&iss.only=securities,marketdata"
            f"&start={start}&limit={PAGE_LIMIT}"
        )
        print(f"[MOEX] page {page_no}: start={start}, limit={PAGE_LIMIT}")
        payload = await fetch_json(session, url)
        if not payload:
            print(f"[MOEX] page {page_no}: empty payload, stop")
            break
        sec_block = payload.get("securities", {}) or {}
        md_block = payload.get("marketdata", {}) or {}
        sec_cols = sec_block.get("columns", []) or sec_cols
        md_cols = md_block.get("columns", []) or md_cols
        sec_rows = sec_block.get("data", []) or []
        md_rows = md_block.get("data", []) or []
        # Защита от зацикливания, если MOEX игнорирует start и возвращает ту же страницу
        secid_idx = sec_cols.index("SECID") if "SECID" in sec_cols else 0
        sig = tuple(str(r[secid_idx]) for r in sec_rows[:30]) if sec_rows else ()
        if sig in seen_signatures:
            print(f"[MOEX] page {page_no}: repeated page signature, stop")
            break
        seen_signatures.add(sig)
        all_sec_rows.extend(sec_rows)
        all_md_rows.extend(md_rows)
        print(
            f"[MOEX] page {page_no}: securities={len(sec_rows)}, marketdata={len(md_rows)}, "
            f"accumulated_sec={len(all_sec_rows)}, accumulated_md={len(all_md_rows)}"
        )
        if len(sec_rows) < PAGE_LIMIT:
            print(f"[MOEX] page {page_no}: last page detected")
            break
        start += PAGE_LIMIT
    return sec_cols, all_sec_rows, md_cols, all_md_rows


async def load_moex_currency_rates():
    print("=== MOEX currency pair rates loader ===")
    async with aiohttp.ClientSession() as http:
        print("[STEP] Fetching securities + marketdata pages from MOEX...")
        sec_cols, sec_rows, md_cols, md_rows = await fetch_all_currency_pages(http)
        if not sec_rows:
            print("ERROR: failed to fetch securities list")
            return
        print(
            f"[STEP] Received from MOEX: securities={len(sec_rows)}, marketdata={len(md_rows)}"
        )
        records = []
        now = datetime.now(timezone.utc)
        print("[STEP] Building marketdata maps...")
        md_by_idx = [_row_to_dict(md_cols, row) for row in md_rows]
        md_by_board = {}
        for d in md_by_idx:
            b = str(d.get("BOARDID") or "").upper()
            if b:
                md_by_board[b] = d
        print(
            f"[STEP] marketdata maps: by_idx={len(md_by_idx)}, by_board={len(md_by_board)}"
        )

        print("[STEP] Parsing and filtering currency pairs...")
        processed = 0
        for idx, row in enumerate(sec_rows):
            processed += 1
            sec = _row_to_dict(sec_cols, row)
            secid = str(sec.get("SECID") or "").upper()
            if not secid:
                continue
            sec_board = str(sec.get("BOARDID") or "").upper()
            md = md_by_idx[idx] if idx < len(md_by_idx) else {}
            if not md and sec_board:
                md = md_by_board.get(sec_board, {})
            rate = (
                _parse_float(md.get("LAST"))
                or _parse_float(md.get("MARKETPRICE"))
                or _parse_float(md.get("WAPRICE"))
                or _parse_float(md.get("LCURRENTPRICE"))
                or _parse_float(md.get("LEGALCLOSEPRICE"))
                or _parse_float(md.get("PREVPRICE"))
                or _parse_float(md.get("CLOSE"))
                or _parse_float(md.get("CLOSEPRICE"))
            )
            if rate is None or rate == 0:
                continue
            base, quote = _extract_pair(secid, sec.get("SECNAME"), sec.get("SHORTNAME"))
            if not base or not quote:
                continue
            records.append(
                {
                    "pair_code": f"{base}/{quote}",
                    "secid": secid,
                    "board": md.get("BOARDID") or sec_board,
                    "base_currency": base,
                    "quote_currency": quote,
                    "rate": rate,
                    "source": "MOEX",
                    "traded_at": now,
                }
            )
            if processed % 100 == 0:
                print(
                    f"[PROGRESS] processed={processed}/{len(sec_rows)}, valid_pairs={len(records)}"
                )

        # Убираем дубли по pair_code, оставляя приоритет TOM/CETS
        preferred = {}
        for r in records:
            k = r["pair_code"]
            board = str(r.get("board") or "").upper()
            score = 2 if "TOM" in board else 1 if "CETS" in board else 0
            old = preferred.get(k)
            if not old:
                preferred[k] = (score, r)
                continue
            if score >= old[0]:
                preferred[k] = (score, r)
        records = [v[1] for v in preferred.values()]

        print(
            f"Fetched from MOEX pages: securities={len(sec_rows)}, marketdata={len(md_rows)}, valid_pairs={len(records)}"
        )
        if not records:
            print("[DEBUG] Example SECIDs:", [str(_row_to_dict(sec_cols, r).get("SECID")) for r in sec_rows[:15]])
            if md_rows:
                ex = _row_to_dict(md_cols, md_rows[0])
                print("[DEBUG] marketdata columns sample:", list(ex.keys())[:20])

        async with AsyncSessionLocal() as db:
            # Создать таблицу, если отсутствует
            async with db.bind.begin() as conn:
                await conn.run_sync(CurrencyPairRate.__table__.create, checkfirst=True)

            if not records:
                print("No currency rates to store.")
                return

            print(f"[STEP] Writing {len(records)} records to DB (UPSERT)...")
            await db.execute(
                text(
                    """
                    INSERT INTO currency_pair_rates (
                        pair_code, secid, board, base_currency, quote_currency, rate, source, traded_at
                    ) VALUES (
                        :pair_code, :secid, :board, :base_currency, :quote_currency, :rate, :source, :traded_at
                    )
                    ON CONFLICT (pair_code) DO UPDATE SET
                        secid = EXCLUDED.secid,
                        board = EXCLUDED.board,
                        base_currency = EXCLUDED.base_currency,
                        quote_currency = EXCLUDED.quote_currency,
                        rate = EXCLUDED.rate,
                        source = EXCLUDED.source,
                        traded_at = EXCLUDED.traded_at,
                        updated_at = CURRENT_TIMESTAMP
                    """
                ),
                records,
            )
            await db.commit()
            print("[STEP] DB commit done.")
        print(f"Saved {len(records)} currency pair rates.")


if __name__ == "__main__":
    asyncio.run(load_moex_currency_rates())
