import httpx
import json
import asyncio
from datetime import datetime, timedelta, timezone
from typing import Optional, List, Dict, Any

from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select

from app.models.market_data import MarketData, DataSource
from app.models.portfolio import AssetClass
from app.config import settings


def _moex_securities_row_dict(columns: List[Any], row: List[Any]) -> Dict[str, Any]:
    """Строка таблицы securities ISS → словарь по именам колонок."""
    out: Dict[str, Any] = {}
    if not columns or not row:
        return out
    for i, col in enumerate(columns):
        if i < len(row):
            out[str(col)] = row[i]
    return out


def _pick_float(d: Dict[str, Any], *keys: str) -> Optional[float]:
    for k in keys:
        v = d.get(k)
        if v is None or v == "":
            continue
        try:
            f = float(v)
        except (TypeError, ValueError):
            continue
        if f != 0.0:
            return f
    return None


def _price_dict_from_moex_row(d: Dict[str, Any]) -> Optional[Dict[str, Any]]:
    """
    Котировки из строки marketdata по именам полей MOEX (порядок колонок в ISS не фиксирован).
    Приоритет last: LAST → LCURRENTPRICE → MARKETPRICE → WAPRICE → PREVPRICE.
    """
    if not d:
        return None
    last = _pick_float(d, "LAST", "LCURRENTPRICE", "MARKETPRICE", "WAPRICE", "PREVPRICE")
    prev = _pick_float(d, "PREVPRICE", "PREVLEGALCLOSEPRICE")
    open_p = _pick_float(d, "OPEN")
    high = _pick_float(d, "HIGH")
    low = _pick_float(d, "LOW")
    close = _pick_float(d, "CLOSE") or last
    vol_raw = d.get("VOLTODAY")
    volume: Optional[int] = None
    if vol_raw is not None and vol_raw != "":
        try:
            volume = int(float(vol_raw))
        except (TypeError, ValueError):
            volume = None
    if last is None and prev is None and close is None:
        return None
    return {
        "last_price": last,
        "open_price": open_p,
        "prev_close": prev or close,
        "high_price": high,
        "low_price": low,
        "close_price": close,
        "volume": volume,
        "last_updated": datetime.now(timezone.utc),
    }


def _security_info_from_iss_row(d: Dict[str, Any]) -> Optional[Dict[str, Any]]:
    """Имя для БД/карточки: SECNAME (полное), краткое — SHORTNAME."""
    tid = d.get("SECID")
    if not tid:
        return None
    secname = d.get("SECNAME")
    short = d.get("SHORTNAME")
    full_name = (secname or short or tid)
    short_name = (short or secname or tid)
    it = d.get("IS_TRADABLE")
    if it is None:
        is_tradable = True
    else:
        try:
            is_tradable = int(it) == 1
        except (TypeError, ValueError):
            is_tradable = bool(it)
    return {
        "ticker": tid,
        "name": str(full_name).strip()[:512],
        "short_name": str(short_name).strip()[:255],
        "is_tradable": is_tradable,
    }


class MOEXService:
    def __init__(self, db: AsyncSession):
        self.db = db
        self.base_url = settings.MOEX_BASE_URL
        self.timeout = settings.MOEX_TIMEOUT
    
    async def get_security_info(self, ticker: str) -> Optional[Dict[str, Any]]:
        """Get security info from MOEX API"""
        async with httpx.AsyncClient(timeout=self.timeout) as client:
            try:
                # Get engine data - shares
                response = await client.get(
                    f"{self.base_url}/engines/stock/markets/shares/securities.json",
                    params={"q": ticker.upper(), "limit": 1}
                )
                
                if response.status_code == 200:
                    data = response.json()
                    block = data.get("securities") or {}
                    columns = block.get("columns") or []
                    for row in block.get("data") or []:
                        d = _moex_securities_row_dict(columns, row)
                        if str(d.get("SECID", "")).upper() == ticker.upper():
                            info = _security_info_from_iss_row(d)
                            if info:
                                return info
                
                # Try bonds
                response = await client.get(
                    f"{self.base_url}/engines/stock/markets/bonds/securities.json",
                    params={"q": ticker.upper(), "limit": 1}
                )
                
                if response.status_code == 200:
                    data = response.json()
                    block = data.get("securities") or {}
                    columns = block.get("columns") or []
                    for row in block.get("data") or []:
                        d = _moex_securities_row_dict(columns, row)
                        if str(d.get("SECID", "")).upper() == ticker.upper():
                            info = _security_info_from_iss_row(d)
                            if info:
                                return info
                            
            except Exception as e:
                print(f"Error fetching security info from MOEX: {e}")
            
            return None
    
    async def search_securities(
        self, 
        query: str, 
        limit: int = 20,
        asset_class: str = "stock",
        market: str = "shares"
    ) -> List[Dict[str, Any]]:
        """Search securities on MOEX"""
        market_map = {
            ("stock", "shares"): "stock/markets/shares",
            ("stock", "bonds"): "stock/markets/bonds",
            ("bond", "bonds"): "stock/markets/bonds",
            ("etf", "shares"): "stock/markets/shares",
            ("futures", "forts"): "futures/markets/forts",
        }
        
        path = market_map.get((asset_class, market), "stock/markets/shares")
        
        async with httpx.AsyncClient(timeout=self.timeout) as client:
            try:
                response = await client.get(
                    f"{self.base_url}/engines/{path}/securities.json",
                    params={"q": query.upper(), "limit": limit}
                )
                
                if response.status_code == 200:
                    data = response.json()
                    block = data.get("securities") or {}
                    columns = block.get("columns") or []
                    out: List[Dict[str, Any]] = []
                    for row in block.get("data") or []:
                        d = _moex_securities_row_dict(columns, row)
                        info = _security_info_from_iss_row(d)
                        if info:
                            out.append(info)
                    return out
                    
            except Exception as e:
                print(f"Error searching securities on MOEX: {e}")
            
            return []
    
    async def get_securities_list(
        self,
        engine: str = "stock", 
        market: str = "shares",
        limit: int = 50
    ) -> List[Dict[str, Any]]:
        """Get list of securities from MOEX"""
        async with httpx.AsyncClient(timeout=self.timeout) as client:
            try:
                response = await client.get(
                    f"{self.base_url}/engines/{engine}/markets/{market}/securities.json",
                    params={"limit": limit}
                )
                
                if response.status_code == 200:
                    data = response.json()
                    block = data.get("securities") or {}
                    columns = block.get("columns") or []
                    result = []
                    for row in (block.get("data") or [])[:limit]:
                        d = _moex_securities_row_dict(columns, row)
                        info = _security_info_from_iss_row(d)
                        if info:
                            result.append(info)
                    return result
                    
            except Exception as e:
                print(f"Error fetching securities list from MOEX: {e}")
            
            return []
    
    async def get_market_data(self, ticker: str) -> Optional[Dict[str, Any]]:
        """Текущие котировки MOEX: разбор по именам колонок ISS (индексы marketdata нестабильны)."""
        ticker_upper = ticker.upper()
        urls = [
            f"{self.base_url}/engines/stock/markets/shares/securities/{ticker_upper}.json",
            f"{self.base_url}/engines/stock/markets/bonds/securities/{ticker_upper}.json",
        ]
        async with httpx.AsyncClient(timeout=self.timeout) as client:
            for url in urls:
                try:
                    response = await client.get(url)
                    if response.status_code != 200:
                        continue
                    data = response.json()
                    block = data.get("marketdata") or {}
                    columns = block.get("columns") or []
                    rows = block.get("data") or []
                    if not columns or not rows:
                        continue
                    chosen: Optional[Dict[str, Any]] = None
                    for row in rows:
                        d = _moex_securities_row_dict(columns, row)
                        if str(d.get("SECID", "")).upper() != ticker_upper:
                            continue
                        bid = str(d.get("BOARDID") or "").upper()
                        if bid == "TQBR":
                            chosen = d
                            break
                        if chosen is None:
                            chosen = d
                    if chosen is None:
                        chosen = _moex_securities_row_dict(columns, rows[0])
                    parsed = _price_dict_from_moex_row(chosen)
                    if parsed:
                        return parsed
                except Exception as e:
                    print(f"Error fetching market data from MOEX ({url}): {e}")
        return None
    
    async def get_historical_prices(
        self, 
        ticker: str, 
        from_date: Optional[str] = None,
        to_date: Optional[str] = None
    ) -> List[Dict[str, Any]]:
        """Get historical prices from MOEX"""
        if not from_date:
            from_date = (datetime.utcnow() - timedelta(days=365)).strftime("%Y-%m-%d")
        if not to_date:
            to_date = datetime.utcnow().strftime("%Y-%m-%d")
        
        async with httpx.AsyncClient(timeout=self.timeout) as client:
            try:
                response = await client.get(
                    f"{self.base_url}/history/engines/stock/markets/shares/securities/{ticker.upper()}.json",
                    params={
                        "from": from_date,
                        "to": to_date,
                        "limit": 100,
                    }
                )
                
                if response.status_code == 200:
                    data = response.json()
                    history = data.get("history", {}).get("data", [])
                    
                    return [
                        {
                            "date": item[0],
                            "open": self._parse_float(item[2]),
                            "high": self._parse_float(item[3]),
                            "low": self._parse_float(item[4]),
                            "close": self._parse_float(item[5]),
                            "volume": item[6],
                        }
                        for item in history
                    ]
                    
            except Exception as e:
                print(f"Error fetching historical prices from MOEX: {e}")
            
            return []
    
    async def get_candles(
        self,
        ticker: str,
        interval: str = "day",
        from_date: Optional[str] = None,
        to_date: Optional[str] = None
    ) -> List[Dict[str, Any]]:
        """Get candles from MOEX"""
        if not from_date:
            from_date = (datetime.utcnow() - timedelta(days=30)).strftime("%Y-%m-%d")
        if not to_date:
            to_date = datetime.utcnow().strftime("%Y-%m-%d")
        
        interval_map = {"day": 24, "hour": 1}
        
        async with httpx.AsyncClient(timeout=self.timeout) as client:
            try:
                response = await client.get(
                    f"{self.base_url}/candles/engines/stock/markets/shares/securities/{ticker.upper()}",
                    params={
                        "from": from_date,
                        "to": to_date,
                        "interval": interval_map.get(interval, 24),
                    }
                )
                
                if response.status_code == 200:
                    data = response.json()
                    candles = data.get("candles", {}).get("data", [])
                    
                    return [
                        {
                            "datetime": item[0],
                            "open": self._parse_float(item[1]),
                            "high": self._parse_float(item[2]),
                            "low": self._parse_float(item[3]),
                            "close": self._parse_float(item[4]),
                            "volume": item[5],
                        }
                        for item in candles
                    ]
                    
            except Exception as e:
                print(f"Error fetching candles from MOEX: {e}")
            
            return []
    
    def _parse_float(self, value) -> Optional[float]:
        if value is None or value == "":
            return None
        try:
            return float(value)
        except (ValueError, TypeError):
            return None

    async def determine_asset_class(self, ticker: str) -> AssetClass:
        """Determine asset class from MOEX"""
        ticker_upper = ticker.upper()
        
        import re
        
        # 1. Сначала проверяем API FORTS - это самый надёжный способ для опционов и фьючерсов
        async with httpx.AsyncClient(timeout=self.timeout) as client:
            try:
                # Проверяем фьючерсы и опционы на FORTS
                futures_response = await client.get(
                    f"{self.base_url}/engines/futures/markets/forts/securities.json",
                    params={"q": ticker_upper, "limit": 100}
                )
                
                if futures_response.status_code == 200:
                    futures_data = futures_response.json()
                    futures_securities = futures_data.get("securities", {}).get("data", [])
                    
                    fut_cols = futures_data.get("securities", {}).get("columns") or []
                    for sec in futures_securities:
                        fd = _moex_securities_row_dict(fut_cols, sec)
                        sec_ticker = str(fd.get("SECID", "")).upper()
                        # Точное совпадение тикера
                        if sec_ticker == ticker_upper:
                            blob = " ".join(
                                str(fd.get(k) or "")
                                for k in ("SHORTNAME", "SECNAME", "LATNAME", "NAME")
                            ).lower()
                            sec_name = blob
                            sec_title = blob
                            
                            # Проверяем по названию - если есть "опцион" - это опцион
                            if "опцион" in sec_name or "option" in sec_name or "call" in sec_name or "put" in sec_name or "call" in sec_title or "put" in sec_title:
                                return AssetClass.OPTIONS
                            # Если найдено в FORTS и не опцион - это фьючерс
                            return AssetClass.FUTURES
                
                # Проверяем акции и ETF на бирже
                response = await client.get(
                    f"{self.base_url}/engines/stock/markets/shares/securities.json",
                    params={"q": ticker_upper, "limit": 50}
                )
                
                if response.status_code == 200:
                    data = response.json()
                    block = data.get("securities") or {}
                    columns = block.get("columns") or []
                    for row in block.get("data") or []:
                        d = _moex_securities_row_dict(columns, row)
                        sec_ticker = str(d.get("SECID", "")).upper()
                        # Точное совпадение тикера
                        if sec_ticker == ticker_upper:
                            name = (
                                str(d.get("SECNAME") or d.get("SHORTNAME") or "")
                            ).lower()
                            
                            # Определяем тип по названию
                            if "пИФ" in name or "пиф" in name or "фонд" in name:
                                return AssetClass.FUND
                            elif "етф" in name or "etf" in name:
                                return AssetClass.ETF
                            else:
                                return AssetClass.STOCK
                
                # Проверяем облигации
                response = await client.get(
                    f"{self.base_url}/engines/stock/markets/bonds/securities.json",
                    params={"q": ticker_upper, "limit": 50}
                )
                
                if response.status_code == 200:
                    data = response.json()
                    block = data.get("securities") or {}
                    columns = block.get("columns") or []
                    for row in block.get("data") or []:
                        d = _moex_securities_row_dict(columns, row)
                        sec_ticker = str(d.get("SECID", "")).upper()
                        if sec_ticker == ticker_upper:
                            return AssetClass.BOND
                
            except Exception as e:
                print(f"Error determining asset class from API: {e}")
        
        # 2. Если API не ответил, проверяем по формату тикера (фоллбэк)
        
        # Опционы Мосбиржи: ключевой признак - буквы C (Call), P (Put) или O (Put) в конце
        # Примеры: AL30CC0, AL35CD6B, AL3000BF6, AL32.5CD6, CR10.5BO7
        
        # Паттерн 1: с дробным страйком (AL32.5CD6, CR10.5BO7)
        if re.match(r'^[A-Z]{2,4}\d+\.\d+[A-Z]{1,2}\d{1,2}[A-Z]?$', ticker_upper):
            return AssetClass.OPTIONS
        
        # Паттерн 2: с целым страйком (AL30CC0, AL3000BF6)
        if re.match(r'^[A-Z]{2,4}\d+[A-Z]{1,2}\d{1,2}[A-Z]?$', ticker_upper):
            return AssetClass.OPTIONS
        
        # Фьючерсы: формат BR-6.24, SBRF-3.25, GAZP-12.23
        if re.match(r'^[A-Z]{2,5}-\d\.\d{2}$', ticker_upper):
            return AssetClass.FUTURES
        # Фьючерсы без дефиса: SiZ5, RIZ5
        if re.match(r'^[A-Z]{2,4}[A-Z]\d{1,2}$', ticker_upper):
            return AssetClass.FUTURES
        
        # Облигации: ISIN начинается с RU000
        if ticker_upper.startswith('RU000') and len(ticker_upper) >= 12:
            return AssetClass.BOND
        
        return AssetClass.STOCK  # По умолчанию акции