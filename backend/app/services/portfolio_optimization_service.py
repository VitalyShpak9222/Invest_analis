from __future__ import annotations

from dataclasses import dataclass
from datetime import date, timedelta
from typing import Any, Dict, List, Optional, Sequence, Tuple
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.market_data import MarketData
from app.models.portfolio import Portfolio, PortfolioAsset
from app.models.security_daily_price import SecurityDailyPrice

try:
    import numpy as np
except Exception:  # pragma: no cover
    np = None

try:
    import pandas as pd
except Exception:  # pragma: no cover
    pd = None

try:
    from pypfopt import expected_returns, risk_models
    from pypfopt.black_litterman import BlackLittermanModel
    from pypfopt.efficient_frontier import EfficientFrontier
except Exception:  # pragma: no cover
    expected_returns = None
    risk_models = None
    BlackLittermanModel = None
    EfficientFrontier = None

try:
    import riskfolio as rp
except Exception:  # pragma: no cover
    rp = None


@dataclass
class OptimizationInput:
    tickers: List[str]
    latest_prices: Dict[str, float]
    prices_df: pd.DataFrame
    current_weights: Dict[str, float]
    total_value: float


class PortfolioOptimizationService:
    def __init__(self, db: AsyncSession):
        self.db = db

    def available_strategies(self) -> List[Dict[str, str]]:
        return [
            {"id": "markowitz_max_sharpe", "name": "Markowitz: Max Sharpe (PyPortfolioOpt)"},
            {"id": "markowitz_min_vol", "name": "Markowitz: Min Volatility (PyPortfolioOpt)"},
            {"id": "markowitz_target_risk", "name": "Markowitz: Target Risk (PyPortfolioOpt)"},
            {"id": "black_litterman", "name": "Black-Litterman (PyPortfolioOpt)"},
            {"id": "risk_parity", "name": "Risk Parity (Riskfolio-Lib)"},
            {"id": "hrp", "name": "Hierarchical Risk Parity / HRP (Riskfolio-Lib)"},
        ]

    async def build_input_data(
        self,
        user_id: int,
        portfolio_id: Optional[int] = None,
        lookback_days: int = 365,
    ) -> OptimizationInput:
        self._ensure_base_numerics()
        query = select(PortfolioAsset, Portfolio).join(Portfolio).where(Portfolio.user_id == user_id)
        if portfolio_id:
            query = query.where(PortfolioAsset.portfolio_id == portfolio_id)
        rows = (await self.db.execute(query)).all()
        if not rows:
            raise ValueError("No assets in portfolio")

        assets = [row[0] for row in rows]
        tickers = sorted({(a.ticker or "").upper() for a in assets if (a.ticker or "").strip()})
        if len(tickers) < 2:
            raise ValueError("Need at least 2 unique tickers for optimization")

        md_rows = (
            await self.db.execute(select(MarketData).where(MarketData.ticker.in_(tickers)))
        ).scalars().all()
        latest_prices: Dict[str, float] = {}
        for md in md_rows:
            p = float(md.last_price or 0)
            if p > 0:
                latest_prices[md.ticker.upper()] = p

        end_date = date.today()
        start_date = end_date - timedelta(days=max(lookback_days, 90))
        price_rows = (
            await self.db.execute(
                select(SecurityDailyPrice, MarketData.ticker)
                .join(MarketData, SecurityDailyPrice.market_data_id == MarketData.id)
                .where(
                    MarketData.ticker.in_(tickers),
                    SecurityDailyPrice.trade_date >= start_date,
                    SecurityDailyPrice.trade_date <= end_date,
                )
                .order_by(SecurityDailyPrice.trade_date.asc())
            )
        ).all()

        matrix: Dict[str, Dict[date, float]] = {t: {} for t in tickers}
        for daily_price, ticker in price_rows:
            close_price = float(daily_price.close_price or 0)
            if close_price > 0:
                matrix[ticker.upper()][daily_price.trade_date] = close_price

        common_dates = None
        for t in tickers:
            dates = set(matrix[t].keys())
            common_dates = dates if common_dates is None else common_dates & dates
        if not common_dates or len(common_dates) < 30:
            raise ValueError("Not enough synchronized historical price data for optimization")

        sorted_dates = sorted(common_dates)
        prices_df = pd.DataFrame(
            {t: [matrix[t][d] for d in sorted_dates] for t in tickers},
            index=pd.to_datetime(sorted_dates),
        )
        prices_df = prices_df.replace([np.inf, -np.inf], np.nan).dropna(axis=0, how="any")
        if prices_df.shape[0] < 30:
            raise ValueError("Price history after cleanup is too short")

        ticker_values: Dict[str, float] = {t: 0.0 for t in tickers}
        for a in assets:
            t = (a.ticker or "").upper()
            px = latest_prices.get(t, float(a.average_price or 0))
            if px > 0:
                ticker_values[t] += float(a.quantity or 0) * px
        total_value = float(sum(ticker_values.values()))
        if total_value <= 0:
            raise ValueError("Current portfolio value must be positive")
        current_weights = {t: (v / total_value) for t, v in ticker_values.items()}

        return OptimizationInput(
            tickers=tickers,
            latest_prices=latest_prices,
            prices_df=prices_df,
            current_weights=current_weights,
            total_value=total_value,
        )

    def run_strategy(
        self,
        strategy: str,
        payload: OptimizationInput,
        target_volatility: Optional[float] = None,
        views: Optional[Dict[str, float]] = None,
    ) -> Dict[str, Any]:
        if strategy in {"markowitz_max_sharpe", "markowitz_min_vol", "markowitz_target_risk", "black_litterman"}:
            if not (expected_returns and risk_models and EfficientFrontier):
                raise ValueError("PyPortfolioOpt is not installed")
            return self._run_pypfopt(strategy, payload, target_volatility=target_volatility, views=views)
        if strategy in {"risk_parity", "hrp"}:
            if rp is None:
                raise ValueError("riskfolio-lib is not installed")
            return self._run_riskfolio(strategy, payload)
        raise ValueError(f"Unknown strategy: {strategy}")

    def _run_pypfopt(
        self,
        strategy: str,
        payload: OptimizationInput,
        target_volatility: Optional[float] = None,
        views: Optional[Dict[str, float]] = None,
    ) -> Dict[str, Any]:
        self._ensure_base_numerics()
        mu = expected_returns.mean_historical_return(payload.prices_df)
        cov = risk_models.sample_cov(payload.prices_df)

        if strategy == "black_litterman":
            if BlackLittermanModel is None:
                raise ValueError("PyPortfolioOpt Black-Litterman is unavailable")
            market_prior = risk_models.sample_cov(payload.prices_df)
            raw_views = views or {}
            abs_views = {t.upper(): float(v) for t, v in raw_views.items() if t.upper() in payload.tickers}
            if not abs_views:
                # default weak views = historical mean
                abs_views = {t: float(mu.loc[t]) for t in payload.tickers}
            bl = BlackLittermanModel(market_prior, absolute_views=abs_views)
            mu = bl.bl_returns()
            cov = bl.bl_cov()

        ef = EfficientFrontier(mu, cov, weight_bounds=(0, 1))
        if strategy == "markowitz_max_sharpe":
            ef.max_sharpe()
        elif strategy == "markowitz_min_vol":
            ef.min_volatility()
        elif strategy == "markowitz_target_risk":
            ef.efficient_risk(target_volatility or 0.18)
        elif strategy == "black_litterman":
            ef.max_sharpe()

        cleaned = ef.clean_weights()
        perf = ef.portfolio_performance(verbose=False)

        return {
            "strategy": strategy,
            "weights": self._normalized_weights(cleaned, payload.tickers),
            "expected_return": float(perf[0]),
            "volatility": float(perf[1]),
            "sharpe_ratio": float(perf[2]),
        }

    def _run_riskfolio(self, strategy: str, payload: OptimizationInput) -> Dict[str, Any]:
        self._ensure_base_numerics()
        returns = payload.prices_df.pct_change().dropna(how="any")
        if returns.empty:
            raise ValueError("Not enough returns history")

        if strategy == "risk_parity":
            port = rp.Portfolio(returns=returns)
            port.assets_stats(method_mu="hist", method_cov="hist")
            w = port.rp_optimization(model="Classic", rm="MV", rf=0, b=None, hist=True)
            weights_map = self._weights_from_riskfolio_output(w)
        else:
            w = rp.HCPortfolio(returns=returns).optimization(model="HRP", codependence="pearson", rm="MV")
            weights_map = self._weights_from_riskfolio_output(w)

        weights = self._normalized_weights(weights_map, payload.tickers)
        m = returns.mean().values
        c = returns.cov().values
        wv = np.array([weights[t] for t in payload.tickers], dtype=float)
        expected_return = float(np.dot(wv, m) * 252)
        volatility = float(np.sqrt(np.dot(wv.T, np.dot(c * 252, wv))))
        sharpe = float(expected_return / volatility) if volatility > 0 else 0.0

        return {
            "strategy": strategy,
            "weights": weights,
            "expected_return": expected_return,
            "volatility": volatility,
            "sharpe_ratio": sharpe,
        }

    def compare_strategies(
        self,
        strategies: Sequence[str],
        payload: OptimizationInput,
        target_volatility: Optional[float] = None,
        views: Optional[Dict[str, float]] = None,
    ) -> Dict[str, Any]:
        rows: List[Dict[str, Any]] = []
        for strategy in strategies:
            try:
                res = self.run_strategy(
                    strategy,
                    payload,
                    target_volatility=target_volatility,
                    views=views,
                )
                rows.append(res)
            except Exception as exc:
                rows.append({"strategy": strategy, "error": str(exc)})
        return {"items": rows, "tickers": payload.tickers, "current_weights": payload.current_weights}

    @staticmethod
    def _normalized_weights(weights: Dict[str, float], tickers: Sequence[str]) -> Dict[str, float]:
        filtered = {t: max(0.0, float(weights.get(t, 0.0))) for t in tickers}
        s = float(sum(filtered.values()))
        if s <= 0:
            eq = 1.0 / len(tickers)
            return {t: eq for t in tickers}
        return {t: v / s for t, v in filtered.items()}

    @staticmethod
    def _weights_from_riskfolio_output(raw_weights: Any) -> Dict[str, float]:
        if hasattr(raw_weights, "to_dict") and hasattr(raw_weights, "index"):
            if getattr(raw_weights, "ndim", 1) == 2:
                out: Dict[str, float] = {}
                for idx in raw_weights.index:
                    row = raw_weights.loc[idx]
                    try:
                        out[str(idx)] = float(row.iloc[0])
                    except Exception:
                        out[str(idx)] = float(row.values[0])
                return out
            return {str(k): float(v) for k, v in raw_weights.to_dict().items()}
        if isinstance(raw_weights, dict):
            return {str(k): float(v) for k, v in raw_weights.items()}
        raise ValueError("Unsupported riskfolio weights format")

    @staticmethod
    def _ensure_base_numerics() -> None:
        if np is None or pd is None:
            raise ValueError("Missing dependencies: numpy and pandas are required for portfolio optimization")
