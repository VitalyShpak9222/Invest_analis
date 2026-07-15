from pydantic import BaseModel, Field, ConfigDict
from typing import Optional, List, Dict
from datetime import datetime, date
from enum import Enum


class DataSourceEnum(str, Enum):
    MOEX = "moex"
    MANUAL = "manual"


class AssetClassEnum(str, Enum):
    STOCK = "stock"
    BOND = "bond"
    ETF = "etf"
    FUND = "fund"
    FUTURES = "futures"
    OPTIONS = "options"
    CURRENCY = "currency"
    CRYPTO = "crypto"
    COMMODITY = "commodity"


class MarketDataBase(BaseModel):
    ticker: str
    name: str
    asset_class: AssetClassEnum
    currency: str = "RUB"


class MarketDataResponse(MarketDataBase):
    id: int
    last_price: Optional[float] = None
    open_price: Optional[float] = None
    prev_close: Optional[float] = None
    high_price: Optional[float] = None
    low_price: Optional[float] = None
    close_price: Optional[float] = None
    volume: Optional[int] = None
    source: Optional[DataSourceEnum] = DataSourceEnum.MOEX
    is_tradable: bool = True
    description: Optional[str] = None
    company_description: Optional[str] = None
    sector: Optional[str] = None
    country: Optional[str] = None
    last_updated: Optional[datetime] = None
    # Calculated fields (от цены открытия к текущей last за сессию)
    change_percent: Optional[float] = None
    change_absolute: Optional[float] = None
    change: Optional[float] = None  # дублирует change_percent для совместимости с карточками

    class Config:
        from_attributes = True


class MarketDataWithHistory(MarketDataResponse):
    price_history: Optional[List[dict]] = None


class DailyPriceBar(BaseModel):
    """Одна дневная свеча из таблицы security_daily_prices."""

    date: date
    open: Optional[float] = None
    high: Optional[float] = None
    low: Optional[float] = None
    close: Optional[float] = None
    volume: Optional[int] = None


class FreeFundsBreakdown(BaseModel):
    """Свободные средства портфеля (в ответе summary)."""

    model_config = ConfigDict(extra="ignore")

    RUB: float = 0
    USD: float = 0
    EUR: float = 0
    total_rub: float = 0


class PortfolioSummary(BaseModel):
    """Сводка портфеля: total_cost — только вложения в бумаги; доходность считается к базе (бумаги + кэш по номиналу)."""

    total_value: float
    total_cost: float
    profit_loss: float
    profit_loss_percent: float
    change_1d: float = 0
    change_1d_value: float = 0
    change_1m: float = 0
    change_1m_value: float = 0
    change_1y: float = 0
    change_1y_value: float = 0
    change_all: float = 0
    assets_value: float = 0
    free_funds: Optional[FreeFundsBreakdown] = None
    free_funds_by_currency: Dict[str, float] = {}
    # Доходность именно за период из query `period` (1d|1m|1y|all)
    requested_period: str = "all"
    period_change_value: float = 0
    period_change_percent: float = 0


class AssetClassSummary(BaseModel):
    asset_class: AssetClassEnum
    total_value: float
    total_cost: float
    profit_loss: float
    profit_loss_percent: float
    avg_yield: float
    assets: List["AssetResponse"]


class AssetResponse(BaseModel):
    ticker: str
    name: str
    asset_class: AssetClassEnum
    quantity: float
    average_price: float
    current_price: Optional[float] = None
    current_value: Optional[float] = None
    profit_loss: Optional[float] = None
    profit_loss_percent: Optional[float] = None


class SecurityPaymentItem(BaseModel):
    """Одна выплата по инструменту (из таблицы payments)."""

    id: int
    payment_type: str
    payment_date: Optional[datetime] = None
    record_date: Optional[datetime] = None
    value: float
    currency: str
    value_percent: Optional[float] = None
    coupon_period: Optional[int] = None


class SecurityPaymentsPage(BaseModel):
    items: List[SecurityPaymentItem]
    total: int
    limit: int
    offset: int


# Import from portfolio schemas for forward reference
from app.schemas.portfolio import AssetResponse as PortfolioAssetResponse