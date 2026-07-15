from app.services.moex_service import MOEXService
from typing import List, Optional
from datetime import datetime, timezone
from fastapi import APIRouter, Depends, HTTPException, status, Query
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from datetime import datetime, timezone

from app.database import get_db
from app.models.user import User
from app.models.portfolio import Portfolio, PortfolioAsset, AssetClass
from app.models.portfolio_free_funds_entry import PortfolioFreeFundsEntry
from app.utils.security import get_current_user
from app.services.market_service import MarketService
from app.schemas.portfolio import (
    PortfolioCreate,
    PortfolioUpdate,
    PortfolioResponse,
    PortfolioWithAssets,
    AssetCreate,
    AssetUpdate,
    AssetResponse,
    FreeFundsEntryCreate,
    FreeFundsEntryResponse,
)
from app.schemas.market import PortfolioSummary, AssetClassSummary

router = APIRouter(prefix="/portfolio", tags=["Portfolio"])


@router.get("", response_model=List[PortfolioResponse])
async def get_portfolios(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db)
):
    result = await db.execute(
        select(Portfolio).where(Portfolio.user_id == current_user.id)
    )
    return result.scalars().all()


@router.post("", response_model=PortfolioResponse, status_code=status.HTTP_201_CREATED)
async def create_portfolio(
    portfolio_data: PortfolioCreate,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db)
):
    portfolio = Portfolio(
        user_id=current_user.id,
        name=portfolio_data.name,
        description=portfolio_data.description,
        is_default=portfolio_data.is_default,
    )

    if portfolio.is_default:
        result = await db.execute(
            select(Portfolio).where(
                Portfolio.user_id == current_user.id,
                Portfolio.is_default == True
            )
        )
        for p in result.scalars().all():
            p.is_default = False

    db.add(portfolio)
    await db.commit()
    await db.refresh(portfolio)

    return portfolio


@router.get("/summary", response_model=PortfolioSummary)
async def get_portfolio_summary(
    portfolio_id: Optional[int] = None,
    period: Optional[str] = Query("all", regex="^(1d|1m|1y|all)$"),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db)
):
    market_service = MarketService(db)
    portfolio_data = await market_service.calculate_portfolio_value(
        current_user.id,
        portfolio_id,
        period
    )

    return {
        "total_value": portfolio_data["total_value"],
        "total_cost": portfolio_data["total_cost"],
        "profit_loss": portfolio_data["profit_loss"],
        "profit_loss_percent": portfolio_data["profit_loss_percent"],
        "change_1d": portfolio_data["change_1d"],
        "change_1m": portfolio_data["change_1m"],
        "change_1y": portfolio_data["change_1y"],
        "change_all": portfolio_data["change_all"],
        "change_1d_value": portfolio_data.get("change_1d_value", 0),
        "change_1m_value": portfolio_data.get("change_1m_value", 0),
        "change_1y_value": portfolio_data.get("change_1y_value", 0),
        "assets_value": portfolio_data.get("assets_value", 0),
        "free_funds": portfolio_data.get("free_funds")
        or {"RUB": 0, "USD": 0, "EUR": 0, "total_rub": 0},
        "free_funds_by_currency": portfolio_data.get("free_funds_by_currency", {}),
        "requested_period": portfolio_data.get("requested_period", period),
        "period_change_value": portfolio_data.get("period_change_value", 0),
        "period_change_percent": portfolio_data.get("period_change_percent", 0),
    }


# Asset by class endpoint
@router.get("/by-class")
async def get_assets_by_class(
    portfolio_id: Optional[int] = None,
    period: Optional[str] = Query("all", regex="^(1d|1m|1y|all)$"),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db)
):
    market_service = MarketService(db)
    assets_by_class = await market_service.get_assets_by_class(
        current_user.id,
        portfolio_id,
        period
    )
    return assets_by_class


@router.get("/{portfolio_id:int}", response_model=PortfolioWithAssets)
async def get_portfolio(
    portfolio_id: int,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db)
):
    result = await db.execute(
        select(Portfolio).where(
            Portfolio.id == portfolio_id,
            Portfolio.user_id == current_user.id
        )
    )
    portfolio = result.scalar_one_or_none()

    if not portfolio:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Portfolio not found"
        )

    market_service = MarketService(db)
    portfolio_data = await market_service.calculate_portfolio_value(
        current_user.id,
        portfolio_id
    )

    return {
        "id": portfolio.id,
        "user_id": portfolio.user_id,
        "name": portfolio.name,
        "description": portfolio.description,
        "is_default": portfolio.is_default,
        "created_at": portfolio.created_at,
        "updated_at": portfolio.updated_at,
        "assets": portfolio_data["assets"],
        "total_value": portfolio_data["total_value"],
    }


@router.put("/{portfolio_id:int}", response_model=PortfolioResponse)
async def update_portfolio(
    portfolio_id: int,
    portfolio_data: PortfolioUpdate,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db)
):
    result = await db.execute(
        select(Portfolio).where(
            Portfolio.id == portfolio_id,
            Portfolio.user_id == current_user.id
        )
    )
    portfolio = result.scalar_one_or_none()

    if not portfolio:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Portfolio not found"
        )

    if portfolio_data.is_default:
        result = await db.execute(
            select(Portfolio).where(
                Portfolio.user_id == current_user.id,
                Portfolio.is_default == True,
                Portfolio.id != portfolio_id
            )
        )
        for p in result.scalars().all():
            p.is_default = False

    update_data = portfolio_data.model_dump(exclude_unset=True)
    for field, value in update_data.items():
        setattr(portfolio, field, value)

    await db.commit()
    await db.refresh(portfolio)

    return portfolio


@router.patch("/{portfolio_id:int}/free-funds", response_model=PortfolioResponse)
async def update_free_funds(
    portfolio_id: int,
    free_funds: dict,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db)
):
    """Update free funds for a portfolio"""
    result = await db.execute(
        select(Portfolio).where(
            Portfolio.id == portfolio_id,
            Portfolio.user_id == current_user.id
        )
    )
    portfolio = result.scalar_one_or_none()

    if not portfolio:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Portfolio not found"
        )

    if "RUB" in free_funds:
        portfolio.free_funds_rub = float(free_funds["RUB"])
    if "USD" in free_funds:
        portfolio.free_funds_usd = float(free_funds["USD"])
    if "EUR" in free_funds:
        portfolio.free_funds_eur = float(free_funds["EUR"])

    await db.commit()
    await db.refresh(portfolio)

    return portfolio


@router.get("/{portfolio_id:int}/free-funds", response_model=List[FreeFundsEntryResponse])
async def get_free_funds_entries(
    portfolio_id: int,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db)
):
    result = await db.execute(
        select(Portfolio).where(
            Portfolio.id == portfolio_id,
            Portfolio.user_id == current_user.id
        )
    )
    if not result.scalar_one_or_none():
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Portfolio not found"
        )

    entries_result = await db.execute(
        select(PortfolioFreeFundsEntry)
        .where(PortfolioFreeFundsEntry.portfolio_id == portfolio_id)
        .order_by(PortfolioFreeFundsEntry.added_at.desc())
    )
    return entries_result.scalars().all()


@router.post("/{portfolio_id:int}/free-funds/entries", response_model=FreeFundsEntryResponse, status_code=status.HTTP_201_CREATED)
async def create_free_funds_entry(
    portfolio_id: int,
    payload: FreeFundsEntryCreate,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db)
):
    result = await db.execute(
        select(Portfolio).where(
            Portfolio.id == portfolio_id,
            Portfolio.user_id == current_user.id
        )
    )
    if not result.scalar_one_or_none():
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Portfolio not found"
        )

    entry = PortfolioFreeFundsEntry(
        portfolio_id=portfolio_id,
        currency=payload.currency.upper(),
        amount=float(payload.amount),
        added_at=payload.added_at or datetime.now(timezone.utc),
    )
    db.add(entry)
    await db.commit()
    await db.refresh(entry)
    return entry


@router.delete("/{portfolio_id:int}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_portfolio(
    portfolio_id: int,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db)
):
    result = await db.execute(
        select(Portfolio).where(
            Portfolio.id == portfolio_id,
            Portfolio.user_id == current_user.id
        )
    )
    portfolio = result.scalar_one_or_none()

    if not portfolio:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Portfolio not found"
        )

    await db.delete(portfolio)
    await db.commit()


# Asset endpoints
@router.get("/assets", response_model=List[AssetResponse])
async def get_assets(
    portfolio_id: Optional[int] = Query(None),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db)
):
    query = select(PortfolioAsset).join(Portfolio).where(
        Portfolio.user_id == current_user.id
    )

    if portfolio_id:
        query = query.where(PortfolioAsset.portfolio_id == portfolio_id)

    result = await db.execute(query)
    assets = result.scalars().all()

    if not assets:
        return []

    # OPTIMIZATION: Batch load all market data in ONE query instead of N queries
    market_service = MarketService(db)
    tickers = [asset.ticker for asset in assets]
    market_data_batch = await market_service.get_batch_market_data(tickers)
    
    asset_responses = []
    for asset in assets:
        market_data = market_data_batch.get(asset.ticker.upper())
        current_price = market_data.get("last_price") if market_data else asset.average_price
        current_value = asset.quantity * (current_price or asset.average_price)
        cost = asset.quantity * asset.average_price
        profit_loss = current_value - cost

        asset_responses.append({
            "id": asset.id,
            "portfolio_id": asset.portfolio_id,
            "ticker": asset.ticker,
            "name": asset.name,
            "asset_class": asset.asset_class.value if asset.asset_class else None,
            "quantity": asset.quantity,
            "average_price": asset.average_price,
            "currency": asset.currency,
            "current_price": current_price,
            "current_value": current_value,
            "profit_loss": profit_loss,
            "profit_loss_percent": (profit_loss / cost * 100) if cost > 0 else 0,
            "created_at": asset.created_at,
            "updated_at": asset.updated_at,
        })

    return asset_responses


@router.post("/assets", response_model=AssetResponse, status_code=status.HTTP_201_CREATED)
async def create_asset(
    asset_data: AssetCreate,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db)
):
    # Verify portfolio belongs to user
    result = await db.execute(
        select(Portfolio).where(
            Portfolio.id == asset_data.portfolio_id,
            Portfolio.user_id == current_user.id
        )
    )
    if not result.scalar_one_or_none():
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Portfolio not found"
        )

    # Определяем тип актива
    ticker_upper = asset_data.ticker.upper()
    moex_service = MOEXService(db)
    asset_class = await moex_service.determine_asset_class(ticker_upper)
    
    asset = PortfolioAsset(
        portfolio_id=asset_data.portfolio_id,
        ticker=ticker_upper,
        name=asset_data.name,
        asset_class=asset_class,
        quantity=asset_data.quantity,
        average_price=asset_data.average_price,
        currency=asset_data.currency,
        created_at=asset_data.added_at.astimezone(timezone.utc) if asset_data.added_at else datetime.now(timezone.utc),
    )

    db.add(asset)
    await db.commit()
    await db.refresh(asset)

    # OPTIMIZATION: Single query for market data
    market_service = MarketService(db)
    market_data_batch = await market_service.get_batch_market_data([ticker_upper])
    market_data = market_data_batch.get(ticker_upper)

    current_price = asset.average_price
    if market_data and market_data.get("last_price"):
        current_price = market_data["last_price"]

    profit = (current_price - asset.average_price) * asset.quantity
    profit_percent = ((current_price - asset.average_price) / asset.average_price * 100) if asset.average_price > 0 else 0

    return {
        "id": asset.id,
        "portfolio_id": asset.portfolio_id,
        "ticker": asset.ticker,
        "name": asset.name,
        "asset_class": asset.asset_class.value,
        "quantity": asset.quantity,
        "average_price": asset.average_price,
        "currency": asset.currency,
        "current_price": current_price,
        "current_value": asset.quantity * current_price,
        "profit_loss": profit,
        "profit_loss_percent": round(profit_percent, 2),
        "created_at": asset.created_at,
        "updated_at": asset.updated_at,
    }


@router.put("/assets/{asset_id:int}", response_model=AssetResponse)
async def update_asset(
    asset_id: int,
    asset_data: AssetUpdate,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db)
):
    result = await db.execute(
        select(PortfolioAsset).join(Portfolio).where(
            PortfolioAsset.id == asset_id,
            Portfolio.user_id == current_user.id
        )
    )
    asset = result.scalar_one_or_none()

    if not asset:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Asset not found"
        )

    update_data = asset_data.model_dump(exclude_unset=True)
    for field, value in update_data.items():
        setattr(asset, field, value)

    await db.commit()
    await db.refresh(asset)

    # OPTIMIZATION: Single query for market data instead of separate call
    market_service = MarketService(db)
    market_data_batch = await market_service.get_batch_market_data([asset.ticker])
    market_data = market_data_batch.get(asset.ticker.upper())
    
    current_price = market_data.get("last_price") if market_data else asset.average_price
    current_value = asset.quantity * (current_price or asset.average_price)
    cost = asset.quantity * asset.average_price
    profit_loss = current_value - cost

    return {
        "id": asset.id,
        "portfolio_id": asset.portfolio_id,
        "ticker": asset.ticker,
        "name": asset.name,
        "asset_class": asset.asset_class.value,
        "quantity": asset.quantity,
        "average_price": asset.average_price,
        "currency": asset.currency,
        "current_price": current_price,
        "current_value": current_value,
        "profit_loss": profit_loss,
        "profit_loss_percent": (profit_loss / cost * 100) if cost > 0 else 0,
        "created_at": asset.created_at,
        "updated_at": asset.updated_at,
    }


@router.delete("/assets/{asset_id:int}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_asset(
    asset_id: int,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db)
):
    result = await db.execute(
        select(PortfolioAsset).join(Portfolio).where(
            PortfolioAsset.id == asset_id,
            Portfolio.user_id == current_user.id
        )
    )
    asset = result.scalar_one_or_none()

    if not asset:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Asset not found"
        )

    await db.delete(asset)
    await db.commit()
