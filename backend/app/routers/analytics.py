from typing import List, Optional, Dict, Any, Tuple
from datetime import datetime, timedelta, timezone
from collections import OrderedDict
from fastapi import APIRouter, Depends, HTTPException, status, Query
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import and_, func, select

from app.database import get_db
from app.models.user import User
from app.models.portfolio import Portfolio, PortfolioAsset, AssetClass
from app.models.market_data import MarketData
from app.models.security_daily_price import SecurityDailyPrice
from app.utils.security import get_current_user
from app.services.market_service import MarketService
from app.services.portfolio_optimization_service import PortfolioOptimizationService
from app.services.mock_payments_service import (
    aggregate_payment_assets,
    build_mock_coupon_payments,
    build_mock_dividend_payments,
    summarize_income_assets,
)

router = APIRouter(prefix="/analytics", tags=["Analytics"])


@router.get("/optimization/strategies")
async def get_optimization_strategies() -> Dict[str, Any]:
    svc = PortfolioOptimizationService(db=None)  # no DB needed for static list
    return {"items": svc.available_strategies()}


@router.get("/optimization/run")
async def run_optimization_strategy(
    strategy: str = Query(
        ...,
        pattern="^(markowitz_max_sharpe|markowitz_min_vol|markowitz_target_risk|black_litterman|risk_parity|hrp)$",
    ),
    portfolio_id: Optional[int] = None,
    lookback_days: int = Query(365, ge=90, le=3650),
    target_volatility: Optional[float] = Query(None, ge=0.01, le=1.0),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> Dict[str, Any]:
    svc = PortfolioOptimizationService(db)
    payload = await svc.build_input_data(
        user_id=current_user.id,
        portfolio_id=portfolio_id,
        lookback_days=lookback_days,
    )
    result = svc.run_strategy(
        strategy=strategy,
        payload=payload,
        target_volatility=target_volatility,
    )
    return {
        "portfolio_id": portfolio_id,
        "lookback_days": lookback_days,
        "tickers": payload.tickers,
        "current_weights": payload.current_weights,
        "optimized": result,
    }


@router.get("/optimization/compare")
async def compare_optimization_strategies(
    strategies: str = Query(
        "markowitz_max_sharpe,markowitz_min_vol,risk_parity,hrp,black_litterman",
        description="Comma-separated strategy list",
    ),
    portfolio_id: Optional[int] = None,
    lookback_days: int = Query(365, ge=90, le=3650),
    target_volatility: Optional[float] = Query(None, ge=0.01, le=1.0),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> Dict[str, Any]:
    strategy_list = [s.strip() for s in strategies.split(",") if s.strip()]
    if not strategy_list:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="At least one strategy is required",
        )
    svc = PortfolioOptimizationService(db)
    payload = await svc.build_input_data(
        user_id=current_user.id,
        portfolio_id=portfolio_id,
        lookback_days=lookback_days,
    )
    comparison = svc.compare_strategies(
        strategies=strategy_list,
        payload=payload,
        target_volatility=target_volatility,
    )
    return {
        "portfolio_id": portfolio_id,
        "lookback_days": lookback_days,
        "tickers": comparison["tickers"],
        "current_weights": comparison["current_weights"],
        "items": comparison["items"],
    }


def _aggregate_performance_assets_by_ticker(
    items: List[Dict[str, Any]],
) -> List[Dict[str, Any]]:
    """Одна строка на тикер в пределах портфеля: суммарное количество и средняя цена входа."""
    groups: "OrderedDict[Tuple[int, str], List[Dict[str, Any]]]" = OrderedDict()
    for a in items:
        pid = int(a.get("portfolio_id") or 0)
        tk = str(a.get("ticker") or "").strip().upper()
        if not tk:
            continue
        key = (pid, tk)
        groups.setdefault(key, []).append(a)

    out: List[Dict[str, Any]] = []
    for (_pid, _tk), rows in groups.items():
        if len(rows) == 1:
            row = {k: v for k, v in rows[0].items() if k != "id"}
            out.append(row)
            continue

        total_qty = sum(float(r["quantity"] or 0) for r in rows)
        total_cost = sum(float(r["cost"] or 0) for r in rows)
        total_curr = sum(float(r["current_value"] or 0) for r in rows)
        avg_price = (total_cost / total_qty) if total_qty > 0 else 0.0
        pl = total_curr - total_cost
        name_row = max(rows, key=lambda r: len(str(r.get("name") or "")))

        out.append(
            {
                "portfolio_id": rows[0].get("portfolio_id"),
                "ticker": rows[0]["ticker"],
                "name": name_row.get("name") or rows[0].get("name") or rows[0]["ticker"],
                "asset_class": rows[0].get("asset_class"),
                "quantity": total_qty,
                "average_price": round(avg_price, 6),
                "current_price": rows[0].get("current_price"),
                "current_value": total_curr,
                "cost": total_cost,
                "profit_loss": pl,
                "profit_loss_percent": ((pl / total_cost) * 100) if total_cost > 0 else 0.0,
                "price_change": rows[0].get("price_change"),
                "price_change_percent": rows[0].get("price_change_percent"),
            }
        )
    return out


# Portfolio Overview - Main analytics dashboard
@router.get("/overview")
async def get_portfolio_overview(
    portfolio_id: Optional[int] = None,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db)
) -> Dict[str, Any]:
    """Обзор аналитики: те же цифры, что у /portfolio/summary (слияние тикеров, база доходности с кэшем)."""

    def _empty_overview_payload() -> Dict[str, Any]:
        return {
            "summary": {
                "total_value": 0,
                "assets_value": 0,
                "free_funds": 0,
                "total_cost": 0,
                "profit_loss": 0,
                "profit_loss_percent": 0,
                "positions_count": 0,
            },
            "returns": {"daily": 0, "weekly": 0, "monthly": 0, "ytd": 0, "yearly": 0},
            "risk": {"volatility": 0, "diversification_score": 0, "Herfindahl_index": 0, "risk_level": "low"},
            "allocation": {"by_class": [], "by_asset": []},
            "positions": {"stocks": 0, "bonds": 0, "etfs": 0, "other": 0},
            "free_funds_breakdown": {"RUB": 0, "USD": 0, "EUR": 0},
        }

    market_service = MarketService(db)
    pv = await market_service.calculate_portfolio_value(
        current_user.id, portfolio_id, "all"
    )

    ff_block = pv.get("free_funds") or {}
    ff_total = float(ff_block.get("total_rub") or 0)
    if (
        float(pv.get("total_value") or 0) == 0
        and not pv.get("assets")
        and ff_total == 0
    ):
        return _empty_overview_payload()

    free_funds_rub = float(ff_block.get("RUB") or 0)
    free_funds_usd = float(ff_block.get("USD") or 0)
    free_funds_eur = float(ff_block.get("EUR") or 0)
    free_funds_total = ff_total

    assets_value = float(pv.get("assets_value") or 0)
    total_value_nav = float(pv.get("total_value") or 0)
    total_cost = float(pv.get("total_cost") or 0)
    profit_loss = float(pv.get("profit_loss") or 0)
    profit_loss_percent = float(pv.get("profit_loss_percent") or 0)

    merged_assets = pv.get("assets") or []
    asset_details: List[Dict[str, Any]] = []
    by_class: Dict[str, Dict[str, Any]] = {}

    for a in merged_assets:
        ac = a.get("asset_class") or "other"
        cv = float(a.get("current_value") or 0)
        cost = float(a.get("cost") or 0)
        pl = float(a.get("profit_loss") or 0)
        pl_pct = float(a.get("profit_loss_percent") or 0)

        asset_details.append(
            {
                "id": a.get("id"),
                "ticker": a.get("ticker"),
                "name": a.get("name"),
                "asset_class": ac,
                "currency": a.get("currency") or "RUB",
                "quantity": a.get("quantity"),
                "average_price": a.get("average_price"),
                "current_price": a.get("current_price"),
                "current_value": cv,
                "cost": cost,
                "profit_loss": pl,
                "profit_loss_percent": pl_pct,
                "weight": 0,
            }
        )

        if ac not in by_class:
            by_class[ac] = {
                "asset_class": ac,
                "count": 0,
                "total_value": 0.0,
                "total_cost": 0.0,
                "assets": [],
            }
        by_class[ac]["count"] += 1
        by_class[ac]["total_value"] += cv
        by_class[ac]["total_cost"] += cost
        by_class[ac]["assets"].append(a.get("ticker"))

    for asset in asset_details:
        asset["weight"] = (
            (asset["current_value"] / assets_value * 100) if assets_value > 0 else 0
        )

    by_currency: Dict[str, Dict[str, Any]] = {}
    for asset in asset_details:
        cur = str(asset.get("currency") or "RUB").upper()
        if cur not in by_currency:
            by_currency[cur] = {"currency": cur, "value": 0.0, "count": 0}
        by_currency[cur]["value"] += float(asset.get("current_value") or 0)
        by_currency[cur]["count"] += 1
    for c in by_currency.values():
        c["weight"] = (c["value"] / assets_value * 100) if assets_value > 0 else 0

    for _cn, class_data in by_class.items():
        tv = float(class_data["total_value"])
        tc = float(class_data["total_cost"])
        class_data["weight"] = (tv / assets_value * 100) if assets_value > 0 else 0
        class_data["profit_loss"] = tv - tc
        class_data["profit_loss_percent"] = (
            ((tv - tc) / tc * 100) if tc > 0 else 0
        )

    # Calculate diversification metrics
    Herfindahl_index = sum((a["weight"] / 100) ** 2 for a in asset_details) if asset_details else 0
    diversification_score = (1 - Herfindahl_index) * 100  # 0-100, higher is more diversified
    effective_positions = (1 / Herfindahl_index) if Herfindahl_index > 0 else 0
    top_weights = sorted([float(a.get("weight") or 0) for a in asset_details], reverse=True)
    top_1_concentration = top_weights[0] if top_weights else 0
    top_3_concentration = sum(top_weights[:3]) if top_weights else 0
    top_5_concentration = sum(top_weights[:5]) if top_weights else 0
    
    # Count positions
    stock_count = sum(1 for a in asset_details if a["asset_class"] == "stock")
    bond_count = sum(1 for a in asset_details if a["asset_class"] == "bond")
    etf_count = sum(1 for a in asset_details if a["asset_class"] == "etf")
    other_count = len(asset_details) - stock_count - bond_count - etf_count
    
    # Calculate risk metrics (simplified)
    avg_volatility = 15.0  # Mock default
    if asset_details:
        # Weighted average volatility estimate
        weights = [a["weight"] for a in asset_details]
        volatilities = [20.0 if a["asset_class"] == "stock" else 
                       8.0 if a["asset_class"] == "bond" else 
                       12.0 for a in asset_details]
        avg_volatility = sum(w * v for w, v in zip(weights, volatilities)) / 100 if weights else 15.0
    
    # Calculate returns (mock for now)
    daily_return = profit_loss_percent / 365 if profit_loss_percent else 0
    weekly_return = daily_return * 7
    monthly_return = daily_return * 30
    yearly_return = profit_loss_percent
    
    return {
        "summary": {
            "total_value": round(total_value_nav, 2),
            "assets_value": round(assets_value, 2),
            "free_funds": round(free_funds_total, 2),
            "total_cost": round(total_cost, 2),
            "profit_loss": round(profit_loss, 2),
            "profit_loss_percent": round(profit_loss_percent, 2),
            "positions_count": len(asset_details),
        },
        "returns": {
            "daily": round(daily_return, 4),
            "weekly": round(weekly_return, 2),
            "monthly": round(monthly_return, 2),
            "ytd": round(yearly_return, 2),
            "yearly": round(yearly_return, 2),
        },
        "risk": {
            "volatility": round(avg_volatility, 2),
            "diversification_score": round(diversification_score, 1),
            "Herfindahl_index": round(Herfindahl_index, 4),
            "effective_positions": round(effective_positions, 2),
            "top_1_concentration": round(top_1_concentration, 2),
            "top_3_concentration": round(top_3_concentration, 2),
            "top_5_concentration": round(top_5_concentration, 2),
            "risk_level": "low" if avg_volatility < 10 else "medium" if avg_volatility < 20 else "high",
        },
        "allocation": {
            "by_class": list(by_class.values()),
            "by_asset": asset_details,
            "by_currency": list(by_currency.values()),
        },
        "positions": {
            "stocks": stock_count,
            "bonds": bond_count,
            "etfs": etf_count,
            "other": other_count,
        },
        "free_funds_breakdown": {
            "RUB": round(free_funds_rub, 2),
            "USD": round(free_funds_usd, 2),
            "EUR": round(free_funds_eur, 2),
        },
    }


# Asset Performance / Heatmap Data
@router.get("/performance")
async def get_portfolio_performance(
    portfolio_id: Optional[int] = None,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db)
) -> Dict[str, Any]:
    """Get asset performance data for heatmap visualization - OPTIMIZED"""
    
    # Single query to get all assets
    query = select(PortfolioAsset, Portfolio).join(Portfolio).where(
        Portfolio.user_id == current_user.id
    )
    
    if portfolio_id:
        query = query.where(PortfolioAsset.portfolio_id == portfolio_id)
    
    result = await db.execute(query)
    rows = result.all()
    
    if not rows:
        return {"assets": [], "total_assets": 0, "portfolio_value": 0, "total_profit_loss": 0}
    
    assets = [row[0] for row in rows]
    
    # OPTIMIZATION: Batch load all market data in ONE query
    market_service = MarketService(db)
    tickers = [asset.ticker for asset in assets]
    market_data_batch = await market_service.get_batch_market_data(tickers)
    
    performance_data = []
    
    for asset in assets:
        market_data = market_data_batch.get(asset.ticker.upper())
        
        current_price = market_data.get("last_price") if market_data else asset.average_price
        current_value = asset.quantity * (current_price or asset.average_price)
        cost = asset.quantity * asset.average_price
        profit_loss = current_value - cost
        profit_loss_percent = ((current_value - cost) / cost * 100) if cost > 0 else 0
        
        # Get price change data
        prev_price = market_data.get("prev_close") if market_data else current_price
        if not prev_price:
            prev_price = current_price
        price_change = current_price - prev_price if current_price and prev_price else 0
        price_change_percent = (price_change / prev_price * 100) if prev_price else 0
        
        performance_data.append({
            "id": asset.id,
            "portfolio_id": asset.portfolio_id,
            "ticker": asset.ticker,
            "name": asset.name,
            "asset_class": asset.asset_class.value if asset.asset_class else None,
            "quantity": asset.quantity,
            "average_price": asset.average_price,
            "current_price": current_price,
            "current_value": current_value,
            "cost": cost,
            "profit_loss": profit_loss,
            "profit_loss_percent": profit_loss_percent,
            "price_change": price_change,
            "price_change_percent": price_change_percent,
        })

    performance_data = _aggregate_performance_assets_by_ticker(performance_data)
    
    # Sort by profit/loss percentage
    performance_data.sort(key=lambda x: x["profit_loss_percent"], reverse=True)
    
    return {
        "assets": performance_data,
        "total_assets": len(performance_data),
        "portfolio_value": sum(a["current_value"] for a in performance_data),
        "total_profit_loss": sum(a["profit_loss"] for a in performance_data),
    }


# Detailed Risk Analysis
@router.get("/risk-analysis")
async def get_risk_analysis(
    portfolio_id: Optional[int] = None,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db)
) -> Dict[str, Any]:
    """Get detailed risk analysis of the portfolio - OPTIMIZED"""
    
    query = select(PortfolioAsset, Portfolio).join(Portfolio).where(
        Portfolio.user_id == current_user.id
    )
    
    if portfolio_id:
        query = query.where(PortfolioAsset.portfolio_id == portfolio_id)
    
    result = await db.execute(query)
    rows = result.all()
    
    if not rows:
        return {
            "portfolio_metrics": {"volatility": 0, "beta": 0, "var_95": 0, "max_loss_95": 0, "risk_score": 0},
            "risk_distribution": {"very_high": 0, "high": 0, "medium": 0, "low": 0},
            "criteria_scores": {
                "market": 0,
                "concentration": 0,
                "liquidity": 0,
                "currency": 0,
                "credit": 0,
                "total": 0,
            },
            "asset_risks": [],
            "top_risk_positions": [],
            "recommendations": ["✅ Портфель пуст."]
        }
    
    assets = [row[0] for row in rows]
    
    # OPTIMIZATION: Batch load all market data in ONE query
    market_service = MarketService(db)
    tickers = [asset.ticker for asset in assets]
    market_data_batch = await market_service.get_batch_market_data(tickers)
    
    total_value = 0
    asset_risks = []
    
    # Asset class risk profiles (simplified)
    class_profiles = {
        "stock": {"volatility": 25.0, "beta": 1.0, "risk_level": "high"},
        "bond": {"volatility": 8.0, "beta": 0.2, "risk_level": "low"},
        "etf": {"volatility": 15.0, "beta": 0.8, "risk_level": "medium"},
        "fund": {"volatility": 12.0, "beta": 0.6, "risk_level": "medium"},
        "futures": {"volatility": 40.0, "beta": 1.5, "risk_level": "very_high"},
        "options": {"volatility": 35.0, "beta": 1.2, "risk_level": "very_high"},
        "currency": {"volatility": 10.0, "beta": 0.3, "risk_level": "low"},
        "crypto": {"volatility": 60.0, "beta": 2.0, "risk_level": "very_high"},
    }
    
    for asset in assets:
        market_data = market_data_batch.get(asset.ticker.upper())
        current_price = market_data.get("last_price") if market_data else asset.average_price
        current_value = asset.quantity * (current_price or asset.average_price)
        
        total_value += current_value
        
        asset_class = asset.asset_class.value if asset.asset_class else "other"
        profile = class_profiles.get(asset_class, {"volatility": 15.0, "beta": 1.0, "risk_level": "medium"})
        
        # Calculate position risk contribution
        weight = current_value  # Will normalize later
        risk_contribution = weight * profile["volatility"]
        
        asset_risks.append({
            "ticker": asset.ticker,
            "name": asset.name,
            "asset_class": asset_class,
            "currency": asset.currency,
            "value": current_value,
            "volatility": profile["volatility"],
            "beta": profile["beta"],
            "risk_level": profile["risk_level"],
            "daily_volume": float((market_data or {}).get("volume") or 0),
            "risk_contribution": 0,  # Will calculate after
        })
    
    # Normalize weights and risk contributions
    for ar in asset_risks:
        ar["weight"] = (ar["value"] / total_value * 100) if total_value > 0 else 0
        ar["risk_contribution"] = (ar["weight"] * ar["volatility"] / 100)
        # Многофакторная декомпозиция риска по позиции
        market_risk = min(100.0, ar["volatility"] * 2.0)
        concentration_risk = min(100.0, ar["weight"] * 2.0)
        liquidity_risk = 70.0
        if ar["daily_volume"] >= 1_000_000:
            liquidity_risk = 20.0
        elif ar["daily_volume"] >= 200_000:
            liquidity_risk = 35.0
        elif ar["daily_volume"] >= 50_000:
            liquidity_risk = 50.0
        currency_risk = 20.0 if str(ar.get("currency") or "RUB").upper() == "RUB" else 45.0
        credit_risk = 55.0 if ar["asset_class"] == "bond" else 25.0
        total_position_risk = (
            0.35 * market_risk
            + 0.25 * concentration_risk
            + 0.15 * liquidity_risk
            + 0.15 * currency_risk
            + 0.10 * credit_risk
        )
        ar["criteria"] = {
            "market": round(market_risk, 2),
            "concentration": round(concentration_risk, 2),
            "liquidity": round(liquidity_risk, 2),
            "currency": round(currency_risk, 2),
            "credit": round(credit_risk, 2),
            "total": round(total_position_risk, 2),
        }
    
    # Calculate portfolio-level metrics
    portfolio_volatility = sum(ar["risk_contribution"] for ar in asset_risks)
    portfolio_beta = sum(ar["weight"] * ar["beta"] for ar in asset_risks) / 100
    hhi = sum((ar["weight"] / 100) ** 2 for ar in asset_risks) if asset_risks else 0
    concentration_score = min(100.0, hhi * 400)
    weighted_liquidity = sum(ar["weight"] * ar["criteria"]["liquidity"] for ar in asset_risks) / 100 if asset_risks else 0
    fx_weight = sum(ar["weight"] for ar in asset_risks if str(ar.get("currency") or "RUB").upper() != "RUB")
    currency_score = min(100.0, fx_weight)
    credit_weight = sum(ar["weight"] for ar in asset_risks if ar["asset_class"] == "bond")
    credit_score = min(100.0, credit_weight * 0.8 + 15.0 if credit_weight > 0 else 10.0)
    market_score = min(100.0, portfolio_volatility * 2.2)
    total_score = (
        0.35 * market_score
        + 0.25 * concentration_score
        + 0.15 * weighted_liquidity
        + 0.15 * currency_score
        + 0.10 * credit_score
    )
    
    # Value at Risk (95% confidence, simplified)
    var_95 = total_value * portfolio_volatility * 1.645 / 100
    
    # Maximum loss at 95% confidence
    max_loss_95 = var_95
    
    # Risk distribution
    risk_distribution = {
        "very_high": sum(ar["value"] for ar in asset_risks if ar["risk_level"] == "very_high"),
        "high": sum(ar["value"] for ar in asset_risks if ar["risk_level"] == "high"),
        "medium": sum(ar["value"] for ar in asset_risks if ar["risk_level"] == "medium"),
        "low": sum(ar["value"] for ar in asset_risks if ar["risk_level"] == "low"),
    }
    
    # Normalize risk distribution to percentages
    for key in risk_distribution:
        risk_distribution[key] = (risk_distribution[key] / total_value * 100) if total_value > 0 else 0
    
    return {
        "portfolio_metrics": {
            "volatility": round(portfolio_volatility, 2),
            "beta": round(portfolio_beta, 2),
            "var_95": round(var_95, 2),
            "max_loss_95": round(max_loss_95, 2),
            "risk_score": round(portfolio_volatility / 50 * 100, 1),  # 0-100 scale
        },
        "risk_distribution": risk_distribution,
        "criteria_scores": {
            "market": round(market_score, 1),
            "concentration": round(concentration_score, 1),
            "liquidity": round(weighted_liquidity, 1),
            "currency": round(currency_score, 1),
            "credit": round(credit_score, 1),
            "total": round(total_score, 1),
        },
        "asset_risks": asset_risks,
        "top_risk_positions": sorted(
            asset_risks, key=lambda x: x.get("criteria", {}).get("total", 0), reverse=True
        )[:8],
        "recommendations": _generate_risk_recommendations(risk_distribution, portfolio_volatility),
    }

@router.get("/risk-comparison")
async def get_risk_comparison(
    portfolio_ids: List[int] = Query(default=[]),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> Dict[str, Any]:
    """Сравнение рисков по нескольким портфелям + агрегат All по тем же критериям."""
    portfolios_q = await db.execute(
        select(Portfolio).where(Portfolio.user_id == current_user.id)
    )
    user_portfolios = portfolios_q.scalars().all()
    names = {int(p.id): (p.name or f"Портфель {p.id}") for p in user_portfolios}

    selected_ids = [pid for pid in portfolio_ids if pid in names]
    if not selected_ids:
        selected_ids = list(names.keys())[:2]

    rows: List[Dict[str, Any]] = []
    # All portfolios aggregate
    all_risk = await get_risk_analysis(
        portfolio_id=None,
        current_user=current_user,
        db=db,
    )
    rows.append(
        {
            "portfolio_id": None,
            "portfolio_name": "All",
            "criteria_scores": all_risk.get("criteria_scores", {}),
            "portfolio_metrics": all_risk.get("portfolio_metrics", {}),
        }
    )

    for pid in selected_ids:
        risk = await get_risk_analysis(
            portfolio_id=pid,
            current_user=current_user,
            db=db,
        )
        rows.append(
            {
                "portfolio_id": pid,
                "portfolio_name": names.get(pid, f"Портфель {pid}"),
                "criteria_scores": risk.get("criteria_scores", {}),
                "portfolio_metrics": risk.get("portfolio_metrics", {}),
            }
        )

    return {
        "items": rows,
        "selected_portfolio_ids": selected_ids,
        "available_portfolios": [
            {"id": int(p.id), "name": p.name or f"Портфель {p.id}"} for p in user_portfolios
        ],
    }


def _generate_risk_recommendations(risk_dist: dict, volatility: float) -> List[str]:
    """Generate risk management recommendations"""
    recommendations = []
    
    if risk_dist.get("very_high", 0) > 30:
        recommendations.append("⚠️ Высокая доля высокорисковых активов. Рассмотрите снижение доли криптовалют и деривативов.")
    
    if risk_dist.get("high", 0) > 50:
        recommendations.append("📊 Портфель имеет повышенный риск из-за высокой доли акций. Диверсифицируйте облигациями.")
    
    if volatility > 25:
        recommendations.append("🔴 Высокая волатильность портфеля. Рекомендуется снизить риск или увеличить горизонт инвестирования.")
    
    if risk_dist.get("low", 0) < 20:
        recommendations.append("💡 Низкая доля низкорисковых активов. Рассмотрите добавление облигаций для стабилизации.")
    
    if not recommendations:
        recommendations.append("✅ Риск-профиль портфеля сбалансирован.")
    
    return recommendations


# Diversification Analysis
@router.get("/diversification")
async def get_diversification_analysis(
    portfolio_id: Optional[int] = None,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db)
) -> Dict[str, Any]:
    """Analyze portfolio diversification across multiple dimensions - OPTIMIZED"""
    
    query = select(PortfolioAsset, Portfolio).join(Portfolio).where(
        Portfolio.user_id == current_user.id
    )
    
    if portfolio_id:
        query = query.where(PortfolioAsset.portfolio_id == portfolio_id)
    
    result = await db.execute(query)
    rows = result.all()
    
    if not rows:
        return {
            "overall": {"total_positions": 0, "effective_positions": 0, "hhi": 0, "entropy": 0, 
                       "top_1_concentration": 0, "top_3_concentration": 0, "top_5_concentration": 0,
                       "top_10_concentration": 0, "is_concentrated": False, "diversification_score": 0},
            "by_asset_class": [],
            "by_currency": [],
            "top_positions": [],
            "concentration_curve": [],
            "rebalance_hints": [],
            "recommendations": ["✅ Портфель пуст."]
        }
    
    assets = [row[0] for row in rows]
    
    # OPTIMIZATION: Batch load all market data in ONE query
    market_service = MarketService(db)
    tickers = [asset.ticker for asset in assets]
    market_data_batch = await market_service.get_batch_market_data(tickers)
    
    total_value = 0
    assets_data = []
    
    for asset in assets:
        market_data = market_data_batch.get(asset.ticker.upper())
        current_price = market_data.get("last_price") if market_data else asset.average_price
        current_value = asset.quantity * (current_price or asset.average_price)
        
        total_value += current_value
        
        assets_data.append({
            "ticker": asset.ticker,
            "name": asset.name,
            "asset_class": asset.asset_class.value if asset.asset_class else "other",
            "value": current_value,
            "currency": asset.currency,
        })
    
    # Calculate weights
    for a in assets_data:
        a["weight"] = (a["value"] / total_value * 100) if total_value > 0 else 0
    
    # Diversification by asset class
    by_class = {}
    for a in assets_data:
        ac = a["asset_class"]
        if ac not in by_class:
            by_class[ac] = {"value": 0, "count": 0, "weight": 0}
        by_class[ac]["value"] += a["value"]
        by_class[ac]["count"] += 1
    
    for bc in by_class.values():
        bc["weight"] = (bc["value"] / total_value * 100) if total_value > 0 else 0
    
    # Diversification by currency
    by_currency = {}
    for a in assets_data:
        cur = a["currency"]
        if cur not in by_currency:
            by_currency[cur] = {"value": 0, "count": 0, "weight": 0}
        by_currency[cur]["value"] += a["value"]
        by_currency[cur]["count"] += 1
    
    for bc in by_currency.values():
        bc["weight"] = (bc["value"] / total_value * 100) if total_value > 0 else 0
    
    # Calculate diversification indices
    # Herfindahl-Hirschman Index (lower is better)
    hhi = sum((a["weight"] / 100) ** 2 for a in assets_data) if assets_data else 0
    
    # Number of effective positions (1/HHI)
    effective_positions = 1 / hhi if hhi > 0 else 0
    
    # Entropy-based measure
    import math
    entropy = -sum((a["weight"] / 100) * (math.log(a["weight"] / 100) / math.log(len(assets_data))) 
                   for a in assets_data if a["weight"] > 0) if assets_data else 0
    
    # Concentration check
    weights_sorted = sorted([a["weight"] for a in assets_data], reverse=True)
    top_1_weight = sum(weights_sorted[:1])
    top_3_weight = sum(weights_sorted[:3])
    top_5_weight = sum(weights_sorted[:5])
    top_10_weight = sum(sorted([a["weight"] for a in assets_data], reverse=True)[:10])
    is_concentrated = hhi > 0.25  # HHIndex > 0.25 indicates high concentration

    top_positions = sorted(assets_data, key=lambda x: x["weight"], reverse=True)[:10]
    concentration_curve = []
    acc = 0.0
    for i, w in enumerate(weights_sorted, 1):
        acc += w
        concentration_curve.append({"n": i, "cum_weight": round(acc, 2)})

    # Простые целевые доли для подсказок ребалансировки
    target_by_class = {
        "stock": 45.0,
        "bond": 25.0,
        "etf": 20.0,
        "fund": 10.0,
    }
    rebalance_hints: List[Dict[str, Any]] = []
    for cls_name, cls_data in by_class.items():
        cur_w = float(cls_data.get("weight") or 0)
        tgt_w = float(target_by_class.get(cls_name, 5.0))
        diff = cur_w - tgt_w
        if abs(diff) < 2:
            continue
        rub_diff = total_value * (abs(diff) / 100)
        rebalance_hints.append(
            {
                "asset_class": cls_name,
                "current_weight": round(cur_w, 2),
                "target_weight": round(tgt_w, 2),
                "delta_percent": round(diff, 2),
                "action": "reduce" if diff > 0 else "increase",
                "estimated_amount_rub": round(rub_diff, 2),
            }
        )
    
    return {
        "overall": {
            "total_positions": len(assets_data),
            "effective_positions": round(effective_positions, 1),
            "hhi": round(hhi, 4),
            "entropy": round(entropy, 3),
            "top_1_concentration": round(top_1_weight, 2),
            "top_3_concentration": round(top_3_weight, 2),
            "top_5_concentration": round(top_5_weight, 2),
            "top_10_concentration": round(top_10_weight, 2),
            "is_concentrated": is_concentrated,
            "diversification_score": round((1 - hhi) * 100, 1),
        },
        "by_asset_class": [
            {"asset_class": k, **v} for k, v in by_class.items()
        ],
        "by_currency": [
            {"currency": k, **v} for k, v in by_currency.items()
        ],
        "top_positions": top_positions,
        "concentration_curve": concentration_curve,
        "rebalance_hints": sorted(rebalance_hints, key=lambda x: abs(x["delta_percent"]), reverse=True),
        "recommendations": _generate_diversification_recommendations(hhi, by_class, by_currency),
    }


import math

def _generate_diversification_recommendations(hhi: float, by_class: dict, by_currency: dict) -> List[str]:
    """Generate diversification recommendations"""
    recommendations = []
    
    if hhi > 0.25:
        recommendations.append("⚠️ Портфель сильно концентрирован. Рекомендуется добавить больше позиций.")
    
    if len(by_class) < 3:
        recommendations.append("📊 Ограниченная диверсификация по классам активов. Добавьте облигации или ETF.")
    
    if len(by_currency) < 2 and any(v["value"] > 0 for v in by_currency.values()):
        recommendations.append("💱 Портфель не диверсифицирован по валютам. Рассмотрите валютное хеджирование.")
    
    # Check for over-concentration in single asset
    for class_data in by_class.values():
        if class_data.get("weight", 0) > 50:
            recommendations.append(f"⚠️ Класс активов составляет более 50% портфеля. Рассмотрите ребалансировку.")
            break
    
    if not recommendations:
        recommendations.append("✅ Хорошая диверсификация портфеля.")
    
    return recommendations


# Sector/Industry Analysis (for stocks)
@router.get("/sectors")
async def get_sector_analysis(
    portfolio_id: Optional[int] = None,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db)
) -> Dict[str, Any]:
    """Analyze portfolio by sectors/industries"""
    
    query = select(PortfolioAsset).join(Portfolio).where(
        and_(
            Portfolio.user_id == current_user.id,
            PortfolioAsset.asset_class == AssetClass.STOCK
        )
    )
    
    if portfolio_id:
        query = query.where(PortfolioAsset.portfolio_id == portfolio_id)
    
    result = await db.execute(query)
    assets = result.scalars().all()
    
    market_service = MarketService(db)
    
    # Mock sector mapping (in production would use external API)
    sector_mapping = {
        "SBER": "Финансы",
        "GAZP": "Энергетика",
        "LKOH": "Энергетика",
        "YNDX": "Технологии",
        "MAIL": "Технологии",
        "TCS": "Финансы",
        "MTSS": "Технологии",
        "SNGS": "Энергетика",
        "NVTK": "Энергетика",
        "PLZL": "Добыча",
        "RUAL": "Добыча",
        "MAGN": "Промышленность",
        "NLMK": "Промышленность",
        "CHMF": "Промышленность",
    }
    
    sector_data = {}
    total_value = 0
    
    for asset in assets:
        market_data = await market_service.get_market_data(asset.ticker)
        current_price = market_data.get("last_price") if market_data else asset.average_price
        current_value = asset.quantity * (current_price or asset.average_price)
        
        total_value += current_value
        
        sector = sector_mapping.get(asset.ticker, "Другие")
        
        if sector not in sector_data:
            sector_data[sector] = {
                "sector": sector,
                "count": 0,
                "value": 0,
                "assets": [],
            }
        
        sector_data[sector]["count"] += 1
        sector_data[sector]["value"] += current_value
        sector_data[sector]["assets"].append({
            "ticker": asset.ticker,
            "name": asset.name,
            "value": current_value,
        })
    
    # Calculate weights
    for sd in sector_data.values():
        sd["weight"] = (sd["value"] / total_value * 100) if total_value > 0 else 0
        sd["assets"].sort(key=lambda x: x["value"], reverse=True)
    
    return {
        "sectors": list(sector_data.values()),
        "total_value": total_value,
        "sector_count": len(sector_data),
    }


# Income Analysis (dividends + coupons)
@router.get("/income")
async def get_income_analysis(
    portfolio_id: Optional[int] = None,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db)
) -> Dict[str, Any]:
    """Analyze expected income from portfolio (dividends, coupons)"""
    
    # Get stocks and bonds
    query = select(PortfolioAsset).join(Portfolio).where(
        Portfolio.user_id == current_user.id
    )
    
    if portfolio_id:
        query = query.where(PortfolioAsset.portfolio_id == portfolio_id)
    
    result = await db.execute(query)
    assets = result.scalars().all()
    
    market_service = MarketService(db)
    
    stocks = []
    bonds = []
    
    for asset in assets:
        market_data = await market_service.get_market_data(asset.ticker)
        current_price = market_data.get("last_price") if market_data else asset.average_price
        current_value = asset.quantity * (current_price or asset.average_price)
        
        asset_info = {
            "ticker": asset.ticker,
            "name": asset.name,
            "quantity": asset.quantity,
            "current_price": current_price or asset.average_price,
            "current_value": current_value,
        }
        
        if asset.asset_class == AssetClass.STOCK:
            stocks.append(asset_info)
        elif asset.asset_class == AssetClass.BOND:
            bonds.append(asset_info)
    
    as_of = datetime.now(timezone.utc)
    income_year = as_of.year
    stocks = aggregate_payment_assets(stocks)
    bonds = aggregate_payment_assets(bonds)

    dividend_rows = build_mock_dividend_payments(stocks, income_year, as_of)
    coupon_rows = build_mock_coupon_payments(bonds, income_year, as_of)

    expected_dividends = summarize_income_assets(dividend_rows)
    expected_coupons = summarize_income_assets(coupon_rows)
    total_dividend_income = sum(float(d["annual_income"] or 0) for d in expected_dividends)
    total_coupon_income = sum(float(c["annual_income"] or 0) for c in expected_coupons)

    total_invested = sum(s["current_value"] for s in stocks) + sum(b["current_value"] for b in bonds)

    pq_inc = select(Portfolio).where(Portfolio.user_id == current_user.id)
    if portfolio_id:
        pq_inc = pq_inc.where(Portfolio.id == portfolio_id)
    pr_inc = await db.execute(pq_inc)
    plist_inc = list(pr_inc.scalars().all())
    fx = await market_service.get_fx_rates_to_rub(["USD", "EUR"])
    usd_r = fx.get("USD", 0.0)
    eur_r = fx.get("EUR", 0.0)
    ff_rub_sum = sum(p.free_funds_rub or 0 for p in plist_inc)
    ff_usd_sum = sum(p.free_funds_usd or 0 for p in plist_inc)
    ff_eur_sum = sum(p.free_funds_eur or 0 for p in plist_inc)
    free_funds_rub_total = ff_rub_sum + (ff_usd_sum * usd_r) + (ff_eur_sum * eur_r)
    nav_for_yield = total_invested + free_funds_rub_total

    # Доходность к полной базе (бумаги + свободные средства), как на портфеле
    portfolio_yield = (
        ((total_dividend_income + total_coupon_income) / nav_for_yield * 100)
        if nav_for_yield > 0
        else 0
    )
    
    return {
        "dividends": {
            "assets": expected_dividends,
            "total_annual": round(total_dividend_income, 2),
            "yield": round(total_dividend_income / total_invested * 100, 2) if total_invested > 0 else 0,
            "count": len(expected_dividends),
        },
        "coupons": {
            "assets": expected_coupons,
            "total_annual": round(total_coupon_income, 2),
            "yield": round(total_coupon_income / total_invested * 100, 2) if total_invested > 0 else 0,
            "count": len(expected_coupons),
        },
        "total_income": {
            "annual": round(total_dividend_income + total_coupon_income, 2),
            "monthly": round((total_dividend_income + total_coupon_income) / 12, 2),
            "portfolio_yield": round(portfolio_yield, 2),
        },
    }


# Historical Performance
@router.get("/history")
async def get_portfolio_history(
    portfolio_id: Optional[int] = None,
    period: str = Query("1M", regex="^(1W|1M|3M|6M|1Y)$"),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db)
) -> Dict[str, Any]:
    """Get historical portfolio performance"""
    
    period_days = {
        "1W": 7,
        "1M": 30,
        "3M": 90,
        "6M": 180,
        "1Y": 365,
    }
    
    days = period_days.get(period, 30)
    now = datetime.now()
    
    import random
    random.seed(42)
    
    # Get current portfolio value
    query = select(PortfolioAsset).join(Portfolio).where(
        Portfolio.user_id == current_user.id
    )
    
    if portfolio_id:
        query = query.where(PortfolioAsset.portfolio_id == portfolio_id)
    
    result = await db.execute(query)
    assets = result.scalars().all()
    
    market_service = MarketService(db)
    current_value = 0
    
    for asset in assets:
        market_data = await market_service.get_market_data(asset.ticker)
        current_price = market_data.get("last_price") if market_data else asset.average_price
        current_value += asset.quantity * (current_price or asset.average_price)
    
    # Generate historical data (mock)
    history = []
    value = current_value
    
    for i in range(days, -1, -1):
        date = now - timedelta(days=i)
        
        # Random walk
        daily_change = random.uniform(-0.015, 0.02)
        value = value / (1 + daily_change)
        
        history.append({
            "date": date.strftime("%Y-%m-%d"),
            "value": round(value, 2),
        })
    
    # Calculate metrics
    start_value = history[0]["value"] if history else current_value
    end_value = history[-1]["value"] if history else current_value
    
    total_return = ((end_value - start_value) / start_value * 100) if start_value > 0 else 0
    
    # Calculate max drawdown
    peak = start_value
    max_drawdown = 0
    for h in history:
        if h["value"] > peak:
            peak = h["value"]
        drawdown = ((peak - h["value"]) / peak * 100) if peak > 0 else 0
        if drawdown > max_drawdown:
            max_drawdown = drawdown
    
    # Calculate volatility
    returns = []
    for i in range(1, len(history)):
        previous_value = history[i - 1]["value"]
        if previous_value <= 0:
            continue
        ret = (history[i]["value"] - previous_value) / previous_value * 100
        returns.append(ret)
    
    volatility = (sum(r ** 2 for r in returns) / len(returns)) ** 0.5 if returns else 0
    
    return {
        "period": period,
        "history": history,
        "metrics": {
            "start_value": round(start_value, 2),
            "end_value": round(end_value, 2),
            "total_return": round(total_return, 2),
            "volatility": round(volatility, 2),
            "max_drawdown": round(max_drawdown, 2),
            "best_day": round(max(returns) if returns else 0, 2),
            "worst_day": round(min(returns) if returns else 0, 2),
        }
    }


async def _build_payment_asset_infos(
    assets: List[PortfolioAsset],
    db: AsyncSession,
) -> List[Dict[str, Any]]:
    market_service = MarketService(db)
    tickers = [a.ticker for a in assets if a.ticker]
    market_data_batch = await market_service.get_batch_market_data(tickers)

    out: List[Dict[str, Any]] = []
    for asset in assets:
        ticker = (asset.ticker or "").upper()
        market_data = market_data_batch.get(ticker)
        current_price = market_data.get("last_price") if market_data else asset.average_price
        if not current_price:
            current_price = asset.average_price
        current_value = float(asset.quantity or 0) * float(current_price or 0)
        out.append(
            {
                "ticker": ticker,
                "name": asset.name or ticker,
                "quantity": float(asset.quantity or 0),
                "current_price": float(current_price or 0),
                "current_value": current_value,
            }
        )

    return aggregate_payment_assets(out)


# Dividends: demo calendar for user's stock positions
@router.get("/dividends")
async def get_dividends(
    portfolio_id: Optional[int] = None,
    year: Optional[int] = None,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db)
) -> Dict[str, Any]:
    """Предстоящие дивиденды по акциям из портфеля (таблица payments, MOEX)."""

    query = select(PortfolioAsset).join(Portfolio).where(
        and_(
            Portfolio.user_id == current_user.id,
            PortfolioAsset.asset_class == AssetClass.STOCK,
        )
    )

    if portfolio_id:
        query = query.where(PortfolioAsset.portfolio_id == portfolio_id)

    result = await db.execute(query)
    assets = result.scalars().all()

    now = datetime.now(timezone.utc)
    current_year = year or now.year

    if not assets:
        return {
            "dividends": [],
            "total_dividends": 0.0,
            "year": current_year,
            "count": 0,
        }

    asset_infos = await _build_payment_asset_infos(list(assets), db)
    dividends = build_mock_dividend_payments(asset_infos, current_year, now)

    total_dividends = round(sum(d["total_amount"] for d in dividends), 2)

    return {
        "dividends": dividends,
        "total_dividends": total_dividends,
        "year": current_year,
        "count": len(dividends),
    }


# Coupons: demo calendar for user's bond positions
@router.get("/coupons")
async def get_coupon_payments(
    portfolio_id: Optional[int] = None,
    year: Optional[int] = None,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db)
) -> Dict[str, Any]:
    """Предстоящие купоны по облигациям из портфеля (таблица payments, MOEX)."""

    query = select(PortfolioAsset).join(Portfolio).where(
        and_(
            Portfolio.user_id == current_user.id,
            PortfolioAsset.asset_class == AssetClass.BOND,
        )
    )

    if portfolio_id:
        query = query.where(PortfolioAsset.portfolio_id == portfolio_id)

    result = await db.execute(query)
    assets = result.scalars().all()

    now = datetime.now(timezone.utc)
    current_year = year or now.year

    if not assets:
        return {
            "coupons": [],
            "total_coupons": 0.0,
            "year": current_year,
            "count": 0,
        }

    asset_infos = await _build_payment_asset_infos(list(assets), db)
    coupons = build_mock_coupon_payments(asset_infos, current_year, now)

    total_coupons = round(sum(c["total_amount"] for c in coupons), 2)

    return {
        "coupons": coupons,
        "total_coupons": total_coupons,
        "year": current_year,
        "count": len(coupons),
    }


# Asset historical data for charts
@router.get("/asset/{ticker}/history")
async def get_asset_history(
    ticker: str,
    period: str = Query("1M", regex="^(1D|1W|1M|3M|6M|1Y|All)$"),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db)
) -> Dict[str, Any]:
    """Get historical price data for an asset from persisted daily prices."""

    ticker_upper = ticker.strip().upper()

    period_days = {
        "1D": 1,
        "1W": 7,
        "1M": 30,
        "3M": 90,
        "6M": 180,
        "1Y": 365,
        "All": 730,
    }

    market_result = await db.execute(
        select(MarketData).where(func.upper(MarketData.ticker) == ticker_upper)
    )
    market_row = market_result.scalar_one_or_none()

    if not market_row:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Asset {ticker_upper} not found",
        )

    history_query = (
        select(SecurityDailyPrice)
        .where(
            SecurityDailyPrice.market_data_id == market_row.id,
            SecurityDailyPrice.close_price.isnot(None),
        )
        .order_by(SecurityDailyPrice.trade_date.asc())
    )

    if period != "All":
        days = period_days.get(period, 30)
        start_date = datetime.now(timezone.utc).date() - timedelta(days=days)
        history_query = history_query.where(SecurityDailyPrice.trade_date >= start_date)

    history_result = await db.execute(history_query)
    daily_rows = list(history_result.scalars().all())

    history: List[Dict[str, Any]] = []
    for row in daily_rows:
        close = float(row.close_price or 0)
        open_price = float(row.open_price if row.open_price is not None else close)
        high = float(row.high_price if row.high_price is not None else max(open_price, close))
        low = float(row.low_price if row.low_price is not None else min(open_price, close))
        history.append({
            "date": row.trade_date.isoformat(),
            "open": round(open_price, 2),
            "high": round(high, 2),
            "low": round(low, 2),
            "close": round(close, 2),
            "volume": int(row.volume or 0),
        })

    current_price = (
        float(market_row.last_price)
        if market_row.last_price is not None
        else float(history[-1]["close"])
        if history
        else 0.0
    )

    if not history and current_price:
        open_price = float(market_row.open_price if market_row.open_price is not None else current_price)
        high = float(market_row.high_price if market_row.high_price is not None else max(open_price, current_price))
        low = float(market_row.low_price if market_row.low_price is not None else min(open_price, current_price))
        history.append({
            "date": datetime.now(timezone.utc).date().isoformat(),
            "open": round(open_price, 2),
            "high": round(high, 2),
            "low": round(low, 2),
            "close": round(current_price, 2),
            "volume": int(market_row.volume or 0),
        })

    # Calculate metrics
    if len(history) >= 2:
        start_price = history[0]["close"]
        end_price = history[-1]["close"]
        total_change = end_price - start_price
        total_change_percent = (total_change / start_price * 100) if start_price else 0
        
        # Calculate volatility
        prices = [h["close"] for h in history]
        avg_price = sum(prices) / len(prices)
        variance = sum((p - avg_price) ** 2 for p in prices) / len(prices)
        volatility = (variance ** 0.5 / avg_price * 100) if avg_price else 0
        
        # Calculate max drawdown
        peak = prices[0]
        max_drawdown = 0
        for price in prices:
            if price > peak:
                peak = price
            drawdown = (peak - price) / peak * 100 if peak else 0
            if drawdown > max_drawdown:
                max_drawdown = drawdown
    else:
        total_change = 0
        total_change_percent = 0
        volatility = 0
        max_drawdown = 0
    
    return {
        "ticker": ticker_upper,
        "period": period,
        "current_price": round(current_price, 2),
        "history": history,
        "metrics": {
            "change": round(total_change, 2),
            "change_percent": round(total_change_percent, 2),
            "volatility": round(volatility, 2),
            "max_drawdown": round(max_drawdown, 2),
            "high": max(h["high"] for h in history) if history else 0,
            "low": min(h["low"] for h in history) if history else 0,
            "avg_volume": sum(h["volume"] for h in history) // len(history) if history else 0,
        },
        "source": "security_daily_prices",
    }


# Portfolio comparison with benchmarks
@router.get("/comparison")
async def get_portfolio_comparison(
    portfolio_id: Optional[int] = None,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db)
) -> Dict[str, Any]:
    """Get portfolio comparison with benchmarks"""
    
    # Get portfolio value history (mock)
    now = datetime.now()
    days = 30
    
    portfolio_history = []
    benchmark_history = []
    
    import random
    random.seed(42)
    
    base_value = 1000000  # 1M RUB
    
    for i in range(days, -1, -1):
        date = now - timedelta(days=i)
        
        # Portfolio - random walk
        change = random.uniform(-0.01, 0.015)
        base_value = base_value * (1 + change)
        
        portfolio_history.append({
            "date": date.strftime("%Y-%m-%d"),
            "value": round(base_value, 2),
        })
        
        # Benchmark (MOEX Index) - slightly different
        benchmark_value = 100 + random.uniform(-0.5, 0.8) * (days - i) / 10
        benchmark_history.append({
            "date": date.strftime("%Y-%m-%d"),
            "value": round(benchmark_value, 2),
        })
    
    # Calculate performance metrics
    portfolio_start = portfolio_history[0]["value"]
    portfolio_end = portfolio_history[-1]["value"]
    portfolio_return = ((portfolio_end - portfolio_start) / portfolio_start * 100) if portfolio_start else 0
    
    benchmark_start = benchmark_history[0]["value"]
    benchmark_end = benchmark_history[-1]["value"]
    benchmark_return = ((benchmark_end - benchmark_start) / benchmark_start * 100) if benchmark_start else 0
    
    return {
        "portfolio": {
            "history": portfolio_history,
            "return": round(portfolio_return, 2),
            "current_value": round(portfolio_end, 2),
        },
        "benchmark": {
            "name": "MOEX Index",
            "history": benchmark_history,
            "return": round(benchmark_return, 2),
        },
        "alpha": round(portfolio_return - benchmark_return, 2),
    }
