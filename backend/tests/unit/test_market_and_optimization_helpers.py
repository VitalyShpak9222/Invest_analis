import unittest
from datetime import date
from types import SimpleNamespace

from app.services.market_service import (
    _aggregate_portfolio_assets_by_ticker,
    _close_on_or_before,
    _normalize_history_prices,
    _period_change_for_request,
)
from app.services.portfolio_optimization_service import PortfolioOptimizationService


class MarketCalculationHelpersTest(unittest.TestCase):
    def test_portfolio_assets_are_aggregated_by_ticker_inside_same_portfolio(self):
        rows = _aggregate_portfolio_assets_by_ticker(
            [
                {
                    "id": 1,
                    "portfolio_id": 10,
                    "ticker": "SBER",
                    "name": "Sber",
                    "quantity": 2,
                    "average_price": 250,
                    "current_price": 320,
                    "current_value": 640,
                    "cost": 500,
                    "profit_loss": 140,
                    "asset_class": "stock",
                },
                {
                    "id": 2,
                    "portfolio_id": 10,
                    "ticker": "sber",
                    "name": "Sberbank",
                    "quantity": 3,
                    "average_price": 300,
                    "current_price": 320,
                    "current_value": 960,
                    "cost": 900,
                    "profit_loss": 60,
                    "asset_class": "stock",
                },
            ]
        )

        self.assertEqual(len(rows), 1)
        row = rows[0]
        self.assertTrue(row["merged"])
        self.assertEqual(row["source_ids"], [1, 2])
        self.assertEqual(row["quantity"], 5)
        self.assertEqual(row["average_price"], 280)
        self.assertEqual(row["current_value"], 1600)
        self.assertEqual(row["cost"], 1400)
        self.assertEqual(row["profit_loss"], 200)
        self.assertAlmostEqual(row["profit_loss_percent"], 14.2857142857)

    def test_same_ticker_from_different_portfolios_is_not_aggregated(self):
        rows = _aggregate_portfolio_assets_by_ticker(
            [
                {
                    "id": 1,
                    "portfolio_id": 10,
                    "ticker": "SBER",
                    "quantity": 1,
                    "current_value": 300,
                    "cost": 250,
                },
                {
                    "id": 2,
                    "portfolio_id": 20,
                    "ticker": "SBER",
                    "quantity": 1,
                    "current_value": 300,
                    "cost": 250,
                },
            ]
        )

        self.assertEqual(len(rows), 2)
        self.assertEqual([row["portfolio_id"] for row in rows], [10, 20])
        self.assertFalse(any(row["merged"] for row in rows))

    def test_zero_cost_asset_does_not_break_profit_percent(self):
        rows = _aggregate_portfolio_assets_by_ticker(
            [
                {
                    "id": 1,
                    "portfolio_id": 10,
                    "ticker": "BONUS",
                    "quantity": 1,
                    "current_value": 100,
                    "cost": 0,
                },
                {
                    "id": 2,
                    "portfolio_id": 10,
                    "ticker": "BONUS",
                    "quantity": 2,
                    "current_value": 200,
                    "cost": 0,
                },
            ]
        )

        self.assertEqual(rows[0]["average_price"], 0)
        self.assertEqual(rows[0]["profit_loss"], 300)
        self.assertEqual(rows[0]["profit_loss_percent"], 0)

    def test_history_prices_are_normalized_sorted_and_deduplicated(self):
        rows = _normalize_history_prices(
            [
                {"date": "2026-01-03", "close": 105},
                {"date": "2026-01-01", "price": 100},
                {"datetime": "2026-01-02T10:00:00+00:00", "close": 102},
                {"date": "2026-01-03", "close": 106},
                {"date": "bad", "close": 999},
                {"date": "2026-01-04", "close": 0},
            ]
        )

        self.assertEqual(rows, [(date(2026, 1, 1), 100.0), (date(2026, 1, 2), 102.0), (date(2026, 1, 3), 106.0)])

    def test_close_on_or_before_uses_last_available_market_day(self):
        bars = [
            (date(2026, 1, 10), 100.0),
            (date(2026, 1, 15), 110.0),
            (date(2026, 1, 20), 120.0),
        ]

        self.assertEqual(_close_on_or_before(bars, date(2026, 1, 16), 1), 110.0)
        self.assertEqual(_close_on_or_before(bars, date(2026, 1, 1), 99), 99)

    def test_period_change_selects_requested_metric(self):
        args = {
            "profit_loss_amount": 1000,
            "profit_loss_percent_val": 10,
            "change_1d_value": 100,
            "change_1d_pct": 1,
            "change_1m_value": 300,
            "change_1m_pct": 3,
            "change_1y_value": 800,
            "change_1y_pct": 8,
        }

        self.assertEqual(_period_change_for_request("1d", **args), (100.0, 1.0))
        self.assertEqual(_period_change_for_request("1m", **args), (300.0, 3.0))
        self.assertEqual(_period_change_for_request("1y", **args), (800.0, 8.0))
        self.assertEqual(_period_change_for_request("all", **args), (1000.0, 10.0))


class PortfolioOptimizationHelpersTest(unittest.TestCase):
    def test_available_strategies_cover_expected_optimization_methods(self):
        ids = {item["id"] for item in PortfolioOptimizationService(db=None).available_strategies()}

        self.assertIn("markowitz_max_sharpe", ids)
        self.assertIn("markowitz_min_vol", ids)
        self.assertIn("markowitz_target_risk", ids)
        self.assertIn("black_litterman", ids)
        self.assertIn("risk_parity", ids)
        self.assertIn("hrp", ids)

    def test_weights_are_normalized_and_negative_values_are_ignored(self):
        weights = PortfolioOptimizationService._normalized_weights(
            {"SBER": 0.6, "GAZP": 0.6, "LKOH": -0.2},
            ["SBER", "GAZP", "LKOH"],
        )

        self.assertAlmostEqual(sum(weights.values()), 1.0)
        self.assertEqual(weights["LKOH"], 0.0)
        self.assertAlmostEqual(weights["SBER"], 0.5)
        self.assertAlmostEqual(weights["GAZP"], 0.5)

    def test_zero_weight_payload_falls_back_to_equal_weights(self):
        weights = PortfolioOptimizationService._normalized_weights(
            {},
            ["SBER", "GAZP", "LKOH"],
        )

        self.assertAlmostEqual(sum(weights.values()), 1.0)
        self.assertTrue(all(abs(value - (1 / 3)) < 1e-9 for value in weights.values()))

    def test_riskfolio_dict_weights_are_parsed(self):
        weights = PortfolioOptimizationService._weights_from_riskfolio_output(
            {"SBER": 0.7, "GAZP": 0.3}
        )

        self.assertEqual(weights, {"SBER": 0.7, "GAZP": 0.3})

    def test_compare_strategies_keeps_error_rows_for_failed_strategy(self):
        service = PortfolioOptimizationService(db=None)
        payload = SimpleNamespace(tickers=["SBER", "GAZP"], current_weights={"SBER": 0.5, "GAZP": 0.5})

        result = service.compare_strategies(["unknown_strategy"], payload)

        self.assertEqual(result["tickers"], payload.tickers)
        self.assertEqual(result["current_weights"], payload.current_weights)
        self.assertEqual(result["items"][0]["strategy"], "unknown_strategy")
        self.assertIn("error", result["items"][0])


if __name__ == "__main__":
    unittest.main()
