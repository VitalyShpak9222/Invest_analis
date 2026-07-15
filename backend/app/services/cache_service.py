from datetime import datetime, timedelta, timezone
from typing import Optional, Dict, Any
import json

from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, and_

from app.models.market_data import MarketData
from app.config import settings


def _merge_price_scalar(new_val: Any, old_val: Any) -> Any:
    """
    Не затирать сохранённую котировку нулём/None из частичного ответа MOEX.
    Ноль в ответе при ненулевой старой цене считаем «нет данных», а не реальной ценой.
    """
    if new_val is None:
        return old_val
    try:
        n = float(new_val)
    except (TypeError, ValueError):
        return old_val
    if n == 0.0 and old_val is not None:
        try:
            if float(old_val) != 0.0:
                return old_val
        except (TypeError, ValueError):
            return old_val
    return n


def _merge_optional_int(new_val: Any, old_val: Any) -> Any:
    if new_val is None:
        return old_val
    try:
        return int(float(new_val))
    except (TypeError, ValueError):
        return old_val


class CacheService:
    def __init__(self, db: AsyncSession):
        self.db = db
        self.cache_ttl = settings.CACHE_TTL_SECONDS
    
    async def get_cached_data(self, ticker: str) -> Optional[Dict[str, Any]]:
        """Get cached market data if not expired"""
        result = await self.db.execute(
            select(MarketData).where(MarketData.ticker == ticker.upper())
        )
        market_data = result.scalar_one_or_none()
        
        if not market_data:
            return None
        
        # Check if cache is expired
        if market_data.last_updated:
            cache_age = (datetime.now(timezone.utc) - market_data.last_updated.replace(tzinfo=timezone.utc)).total_seconds()
            if cache_age > self.cache_ttl:
                return None
        
        return self._market_data_to_dict(market_data)
    
    async def set_cached_data(
        self,
        ticker: str,
        name: str,
        asset_class: str,
        price_data: Dict[str, Any],
        description: Optional[str] = None,
        company_description: Optional[str] = None,
    ) -> MarketData:
        """Сохранение котировок в market_data; company_description — развёрнутое описание (3–4 предложения)."""
        ticker_upper = ticker.upper()
        
        result = await self.db.execute(
            select(MarketData).where(MarketData.ticker == ticker_upper)
        )
        market_data = result.scalar_one_or_none()
        
        now = datetime.now(timezone.utc)
        
        if market_data:
            # Update existing
            market_data.name = name
            market_data.asset_class = asset_class
            market_data.last_price = _merge_price_scalar(
                price_data.get("last_price"), market_data.last_price
            )
            market_data.open_price = _merge_price_scalar(
                price_data.get("open_price"), market_data.open_price
            )
            market_data.prev_close = _merge_price_scalar(
                price_data.get("prev_close"), market_data.prev_close
            )
            market_data.high_price = _merge_price_scalar(
                price_data.get("high_price"), market_data.high_price
            )
            market_data.low_price = _merge_price_scalar(
                price_data.get("low_price"), market_data.low_price
            )
            market_data.close_price = _merge_price_scalar(
                price_data.get("close_price"), market_data.close_price
            )
            market_data.volume = _merge_optional_int(
                price_data.get("volume"), market_data.volume
            )
            market_data.last_updated = now
            market_data.cache_expires = now + timedelta(seconds=self.cache_ttl)
            
            if description:
                market_data.description = description
            if company_description:
                market_data.company_description = company_description
        else:
            # Create new
            market_data = MarketData(
                ticker=ticker_upper,
                name=name,
                asset_class=asset_class,
                last_price=price_data.get("last_price"),
                open_price=price_data.get("open_price"),
                prev_close=price_data.get("prev_close"),
                high_price=price_data.get("high_price"),
                low_price=price_data.get("low_price"),
                close_price=price_data.get("close_price"),
                volume=price_data.get("volume"),
                last_updated=now,
                cache_expires=now + timedelta(seconds=self.cache_ttl),
                description=description,
                company_description=company_description,
            )
            self.db.add(market_data)
        
        await self.db.commit()
        await self.db.refresh(market_data)
        
        return market_data
    
    async def update_price_only(self, ticker: str, price_data: Dict[str, Any]) -> Optional[MarketData]:
        """Update only price data, keep description"""
        result = await self.db.execute(
            select(MarketData).where(MarketData.ticker == ticker.upper())
        )
        market_data = result.scalar_one_or_none()
        
        if not market_data:
            return None
        
        now = datetime.now(timezone.utc)
        market_data.last_price = _merge_price_scalar(
            price_data.get("last_price"), market_data.last_price
        )
        market_data.open_price = _merge_price_scalar(
            price_data.get("open_price"), market_data.open_price
        )
        market_data.prev_close = _merge_price_scalar(
            price_data.get("prev_close"), market_data.prev_close
        )
        market_data.high_price = _merge_price_scalar(
            price_data.get("high_price"), market_data.high_price
        )
        market_data.low_price = _merge_price_scalar(
            price_data.get("low_price"), market_data.low_price
        )
        market_data.close_price = _merge_price_scalar(
            price_data.get("close_price"), market_data.close_price
        )
        market_data.volume = _merge_optional_int(
            price_data.get("volume"), market_data.volume
        )
        market_data.last_updated = now
        market_data.cache_expires = now + timedelta(seconds=self.cache_ttl)
        
        await self.db.commit()
        await self.db.refresh(market_data)
        
        return market_data
    
    def _market_data_to_dict(self, market_data: MarketData) -> Dict[str, Any]:
        """Convert MarketData to dictionary with calculated fields"""
        return {
            "id": market_data.id,
            "ticker": market_data.ticker,
            "name": market_data.name,
            "asset_class": market_data.asset_class.value if market_data.asset_class else None,
            "last_price": market_data.last_price,
            "open_price": market_data.open_price,
            "prev_close": market_data.prev_close,
            "high_price": market_data.high_price,
            "low_price": market_data.low_price,
            "close_price": market_data.close_price,
            "volume": market_data.volume,
            "currency": market_data.currency,
            "source": market_data.source.value if market_data.source else "moex",
            "is_tradable": market_data.is_tradable,
            "description": market_data.description,
            "company_description": market_data.company_description,
            "sector": market_data.sector,
            "country": market_data.country,
            "last_updated": market_data.last_updated,
            "cache_expires": market_data.cache_expires,
            # Calculated fields: дневное изменение от цены открытия к текущей (last)
            "change_percent": market_data.change_percent,
            "change_absolute": market_data.change_absolute,
            # alias для карточек рынка (исторически использовали `change`)
            "change": market_data.change_percent,
            "price_history": market_data.price_history,
        }