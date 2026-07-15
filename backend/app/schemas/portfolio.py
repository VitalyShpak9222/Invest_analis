from pydantic import BaseModel, Field
from typing import Optional, List
from datetime import datetime
from enum import Enum

# AssetClassEnum - локальный enum для схем (не зависит от models)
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


# Portfolio schemas
class PortfolioBase(BaseModel):
    name: str = Field(..., min_length=1, max_length=255)
    description: Optional[str] = None
    is_default: bool = False
    free_funds_rub: float = 0
    free_funds_usd: float = 0
    free_funds_eur: float = 0


class PortfolioCreate(PortfolioBase):
    pass


class PortfolioUpdate(BaseModel):
    name: Optional[str] = Field(None, min_length=1, max_length=255)
    description: Optional[str] = None
    is_default: Optional[bool] = None
    free_funds_rub: Optional[float] = None
    free_funds_usd: Optional[float] = None
    free_funds_eur: Optional[float] = None


class PortfolioResponse(PortfolioBase):
    id: int
    user_id: int
    created_at: datetime
    updated_at: Optional[datetime]
    
    class Config:
        from_attributes = True


class FreeFundsEntryCreate(BaseModel):
    currency: str = Field(..., min_length=3, max_length=3)
    amount: float = Field(..., ge=0)
    added_at: Optional[datetime] = None


class FreeFundsEntryResponse(BaseModel):
    id: int
    portfolio_id: int
    currency: str
    amount: float
    added_at: datetime
    created_at: datetime

    class Config:
        from_attributes = True


class PortfolioWithAssets(PortfolioResponse):
    assets: List["AssetResponse"] = []
    total_value: float = 0


# Asset schemas
class AssetBase(BaseModel):
    ticker: str = Field(..., min_length=1, max_length=20)
    name: str = Field(..., min_length=1, max_length=255)
    asset_class: Optional[str] = "stock"  # Изменил на строку
    quantity: float = Field(..., ge=0)
    average_price: float = Field(..., ge=0)
    currency: str = Field(default="RUB", min_length=3, max_length=3)


class AssetCreate(AssetBase):
    portfolio_id: int
    added_at: Optional[datetime] = None


class AssetUpdate(BaseModel):
    quantity: Optional[float] = Field(None, ge=0)
    average_price: Optional[float] = Field(None, ge=0)
    currency: Optional[str] = Field(None, min_length=3, max_length=3)


class AssetResponse(AssetBase):
    id: int
    portfolio_id: int
    created_at: datetime
    updated_at: Optional[datetime]
    
    # Calculated fields
    current_price: Optional[float] = None
    current_value: Optional[float] = None
    profit_loss: Optional[float] = None
    profit_loss_percent: Optional[float] = None
    change_1d: Optional[float] = 0
    change_1m: Optional[float] = 0
    change_1y: Optional[float] = 0
    
    class Config:
        from_attributes = True


# Update forward reference
PortfolioWithAssets.model_rebuild()