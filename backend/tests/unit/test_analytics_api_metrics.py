import unittest
from datetime import datetime, timezone
from types import SimpleNamespace
from unittest.mock import patch

from app.models.portfolio import AssetClass, PortfolioAsset
import app.routers.analytics as analytics_router


class FakeResult:
    def __init__(self, rows=None, scalars=None):
        self.rows = [] if rows is None else rows
        self.scalar_rows = [] if scalars is None else scalars

    def all(self):
        return self.rows

    def scalars(self):
        return FakeScalarResult(self.scalar_rows)


class FakeScalarResult:
    def __init__(self, rows):
        self.rows = rows

    def all(self):
        return self.rows


class FakeDB:
    def __init__(self, *results):
        self.results = list(results)

    async def execute(self, _query):
        if not self.results:
            return FakeResult()
        return self.results.pop(0)


class FakeMarketService:
    batch_data = {}
    single_data = {}
    fx_rates = {"USD": 90.0, "EUR": 100.0}

    def __init__(self, _db):
        pass

    async def get_batch_market_data(self, tickers):
        return {
            ticker.upper(): self.batch_data.get(ticker.upper(), {})
            for ticker in tickers
        }

    async def get_market_data(self, ticker):
        return self.single_data.get(ticker.upper(), self.batch_data.get(ticker.upper(), {}))

    async def get_fx_rates_to_rub(self, currencies):
        return {currency: self.fx_rates.get(currency, 0.0) for currency in currencies}


class FixedDateTime:
    @classmethod
    def now(cls, tz=None):
        return datetime(2026, 5, 19, tzinfo=tz or timezone.utc)


def make_asset(**overrides):
    data = {
        "id": 1,
        "portfolio_id": 10,
        "ticker": "SBER",
        "name": "Sberbank",
        "asset_class": AssetClass.STOCK,
        "quantity": 10,
        "average_price": 250,
        "currency": "RUB",
        "created_at": datetime.now(timezone.utc),
    }
    data.update(overrides)
    return PortfolioAsset(**data)


class AnalyticsApiMetricsTest(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.user = SimpleNamespace(id=7)
        self.portfolio = SimpleNamespace(
            id=10,
            user_id=7,
            name="Main",
            free_funds_rub=1000,
            free_funds_usd=10,
            free_funds_eur=5,
        )
        self.stock = make_asset(
            id=1,
            ticker="SBER",
            asset_class=AssetClass.STOCK,
            quantity=10,
            average_price=250,
            currency="RUB",
        )
        self.bond = make_asset(
            id=2,
            ticker="RU000A105EX7",
            name="Bond",
            asset_class=AssetClass.BOND,
            quantity=3,
            average_price=1000,
            currency="RUB",
        )
        self.etf = make_asset(
            id=3,
            ticker="FXUS",
            name="ETF",
            asset_class=AssetClass.ETF,
            quantity=5,
            average_price=100,
            currency="USD",
        )
        FakeMarketService.batch_data = {
            "SBER": {"last_price": 320, "prev_close": 315, "volume": 2_500_000},
            "RU000A105EX7": {"last_price": 1000, "prev_close": 998, "volume": 80_000},
            "FXUS": {"last_price": 110, "prev_close": 108, "volume": 250_000},
        }
        FakeMarketService.single_data = dict(FakeMarketService.batch_data)

    async def test_risk_analysis_calculates_volatility_var_and_concentration_scores(self):
        db = FakeDB(FakeResult(rows=[(self.stock, self.portfolio), (self.bond, self.portfolio), (self.etf, self.portfolio)]))

        with patch.object(analytics_router, "MarketService", FakeMarketService):
            result = await analytics_router.get_risk_analysis(
                portfolio_id=10,
                current_user=self.user,
                db=db,
            )

        metrics = result["portfolio_metrics"]
        self.assertGreater(metrics["volatility"], 0)
        self.assertGreater(metrics["var_95"], 0)
        self.assertEqual(metrics["max_loss_95"], metrics["var_95"])
        self.assertGreater(result["criteria_scores"]["concentration"], 0)
        self.assertAlmostEqual(sum(result["risk_distribution"].values()), 100, places=6)
        self.assertEqual(result["top_risk_positions"][0]["criteria"]["total"], max(
            row["criteria"]["total"] for row in result["asset_risks"]
        ))

    async def test_diversification_analysis_calculates_weights_hhi_and_rebalance_hints(self):
        db = FakeDB(FakeResult(rows=[(self.stock, self.portfolio), (self.bond, self.portfolio), (self.etf, self.portfolio)]))

        with patch.object(analytics_router, "MarketService", FakeMarketService):
            result = await analytics_router.get_diversification_analysis(
                portfolio_id=10,
                current_user=self.user,
                db=db,
            )

        total_weight = sum(row["weight"] for row in result["top_positions"])
        self.assertAlmostEqual(total_weight, 100, places=6)
        self.assertEqual(result["overall"]["total_positions"], 3)
        self.assertGreater(result["overall"]["hhi"], 0)
        self.assertGreater(result["overall"]["effective_positions"], 0)
        self.assertGreater(result["overall"]["diversification_score"], 0)
        self.assertTrue(result["concentration_curve"])
        self.assertTrue(result["rebalance_hints"])
        self.assertIn("by_asset_class", result)
        self.assertIn("by_currency", result)

    async def test_income_analysis_reacts_to_assets_and_free_funds(self):
        portfolio_result = FakeResult(scalars=[self.portfolio])
        db = FakeDB(
            FakeResult(scalars=[self.stock, self.bond]),
            portfolio_result,
        )

        with patch.object(analytics_router, "MarketService", FakeMarketService), patch.object(
            analytics_router, "datetime", FixedDateTime
        ):
            result = await analytics_router.get_income_analysis(
                portfolio_id=10,
                current_user=self.user,
                db=db,
            )

        self.assertGreater(result["dividends"]["total_annual"], 0)
        self.assertGreater(result["coupons"]["total_annual"], 0)
        self.assertEqual(
            result["total_income"]["annual"],
            round(result["dividends"]["total_annual"] + result["coupons"]["total_annual"], 2),
        )
        self.assertGreater(result["total_income"]["portfolio_yield"], 0)

    async def test_portfolio_history_returns_timeline_and_metrics_for_chart(self):
        db = FakeDB(FakeResult(scalars=[self.stock, self.bond]))

        with patch.object(analytics_router, "MarketService", FakeMarketService):
            result = await analytics_router.get_portfolio_history(
                portfolio_id=10,
                period="1M",
                current_user=self.user,
                db=db,
            )

        self.assertEqual(result["period"], "1M")
        self.assertEqual(len(result["history"]), 31)
        self.assertIn("start_value", result["metrics"])
        self.assertIn("end_value", result["metrics"])
        self.assertIn("volatility", result["metrics"])
        self.assertIn("max_drawdown", result["metrics"])
