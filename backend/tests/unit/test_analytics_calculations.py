import unittest

from app.routers.analytics import (
    _aggregate_performance_assets_by_ticker,
    _generate_diversification_recommendations,
)


class AnalyticsCalculationsTest(unittest.TestCase):
    def test_performance_rows_for_same_ticker_are_aggregated_correctly(self):
        rows = _aggregate_performance_assets_by_ticker(
            [
                {
                    "id": 1,
                    "portfolio_id": 10,
                    "ticker": "SBER",
                    "name": "Sber",
                    "asset_class": "stock",
                    "quantity": 2,
                    "average_price": 250,
                    "current_price": 320,
                    "current_value": 640,
                    "cost": 500,
                    "profit_loss": 140,
                    "profit_loss_percent": 28,
                    "price_change": 4,
                    "price_change_percent": 1.25,
                },
                {
                    "id": 2,
                    "portfolio_id": 10,
                    "ticker": "SBER",
                    "name": "Сбербанк",
                    "asset_class": "stock",
                    "quantity": 3,
                    "average_price": 300,
                    "current_price": 320,
                    "current_value": 960,
                    "cost": 900,
                    "profit_loss": 60,
                    "profit_loss_percent": 6.67,
                    "price_change": 4,
                    "price_change_percent": 1.25,
                },
            ]
        )

        self.assertEqual(len(rows), 1)
        row = rows[0]
        self.assertNotIn("id", row)
        self.assertEqual(row["ticker"], "SBER")
        self.assertEqual(row["name"], "Сбербанк")
        self.assertEqual(row["quantity"], 5)
        self.assertEqual(row["cost"], 1400)
        self.assertEqual(row["current_value"], 1600)
        self.assertEqual(row["average_price"], 280)
        self.assertEqual(row["profit_loss"], 200)
        self.assertAlmostEqual(row["profit_loss_percent"], 14.2857142857)

    def test_same_ticker_from_different_portfolios_is_not_merged(self):
        rows = _aggregate_performance_assets_by_ticker(
            [
                {
                    "id": 1,
                    "portfolio_id": 10,
                    "ticker": "SBER",
                    "name": "Sber",
                    "asset_class": "stock",
                    "quantity": 2,
                    "average_price": 250,
                    "current_price": 320,
                    "current_value": 640,
                    "cost": 500,
                    "profit_loss": 140,
                    "profit_loss_percent": 28,
                    "price_change": 4,
                    "price_change_percent": 1.25,
                },
                {
                    "id": 2,
                    "portfolio_id": 20,
                    "ticker": "SBER",
                    "name": "Sber",
                    "asset_class": "stock",
                    "quantity": 3,
                    "average_price": 300,
                    "current_price": 320,
                    "current_value": 960,
                    "cost": 900,
                    "profit_loss": 60,
                    "profit_loss_percent": 6.67,
                    "price_change": 4,
                    "price_change_percent": 1.25,
                },
            ]
        )

        self.assertEqual(len(rows), 2)
        self.assertEqual([row["portfolio_id"] for row in rows], [10, 20])
        self.assertEqual([row["quantity"] for row in rows], [2, 3])

    def test_zero_cost_position_does_not_break_profit_percent(self):
        rows = _aggregate_performance_assets_by_ticker(
            [
                {
                    "id": 1,
                    "portfolio_id": 10,
                    "ticker": "BONUS",
                    "name": "Bonus asset",
                    "asset_class": "stock",
                    "quantity": 5,
                    "average_price": 0,
                    "current_price": 100,
                    "current_value": 500,
                    "cost": 0,
                    "profit_loss": 500,
                    "profit_loss_percent": 0,
                    "price_change": 0,
                    "price_change_percent": 0,
                },
                {
                    "id": 2,
                    "portfolio_id": 10,
                    "ticker": "BONUS",
                    "name": "Bonus asset",
                    "asset_class": "stock",
                    "quantity": 5,
                    "average_price": 0,
                    "current_price": 100,
                    "current_value": 500,
                    "cost": 0,
                    "profit_loss": 500,
                    "profit_loss_percent": 0,
                    "price_change": 0,
                    "price_change_percent": 0,
                },
            ]
        )

        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]["average_price"], 0)
        self.assertEqual(rows[0]["profit_loss"], 1000)
        self.assertEqual(rows[0]["profit_loss_percent"], 0)

    def test_rows_without_ticker_are_ignored(self):
        rows = _aggregate_performance_assets_by_ticker(
            [
                {"portfolio_id": 10, "ticker": "", "quantity": 1, "cost": 100, "current_value": 120},
                {"portfolio_id": 10, "ticker": None, "quantity": 1, "cost": 100, "current_value": 120},
            ]
        )

        self.assertEqual(rows, [])

    def test_diversification_recommendations_detect_multiple_risks(self):
        recommendations = _generate_diversification_recommendations(
            hhi=0.4,
            by_class={"stock": {"value": 90_000, "weight": 90}},
            by_currency={"RUB": {"value": 90_000, "weight": 100}},
        )

        self.assertEqual(len(recommendations), 4)

    def test_diversification_recommendations_detect_concentration_only(self):
        recommendations = _generate_diversification_recommendations(
            hhi=0.35,
            by_class={
                "stock": {"value": 40_000, "weight": 40},
                "bond": {"value": 35_000, "weight": 35},
                "etf": {"value": 25_000, "weight": 25},
            },
            by_currency={
                "RUB": {"value": 60_000, "weight": 60},
                "USD": {"value": 40_000, "weight": 40},
            },
        )

        self.assertEqual(len(recommendations), 1)

    def test_diversification_recommendations_detect_limited_asset_classes_only(self):
        recommendations = _generate_diversification_recommendations(
            hhi=0.15,
            by_class={
                "stock": {"value": 50_000, "weight": 50},
                "bond": {"value": 50_000, "weight": 50},
            },
            by_currency={
                "RUB": {"value": 70_000, "weight": 70},
                "USD": {"value": 30_000, "weight": 30},
            },
        )

        self.assertEqual(len(recommendations), 1)

    def test_diversification_recommendations_detect_currency_risk_only(self):
        recommendations = _generate_diversification_recommendations(
            hhi=0.15,
            by_class={
                "stock": {"value": 40_000, "weight": 40},
                "bond": {"value": 35_000, "weight": 35},
                "etf": {"value": 25_000, "weight": 25},
            },
            by_currency={"RUB": {"value": 100_000, "weight": 100}},
        )

        self.assertEqual(len(recommendations), 1)

    def test_diversification_recommendations_detect_class_overweight_only(self):
        recommendations = _generate_diversification_recommendations(
            hhi=0.15,
            by_class={
                "stock": {"value": 55_000, "weight": 55},
                "bond": {"value": 25_000, "weight": 25},
                "etf": {"value": 20_000, "weight": 20},
            },
            by_currency={
                "RUB": {"value": 70_000, "weight": 70},
                "USD": {"value": 30_000, "weight": 30},
            },
        )

        self.assertEqual(len(recommendations), 1)

    def test_diversification_recommendations_return_positive_message_for_balanced_portfolio(self):
        recommendations = _generate_diversification_recommendations(
            hhi=0.12,
            by_class={
                "stock": {"value": 40_000, "weight": 40},
                "bond": {"value": 35_000, "weight": 35},
                "etf": {"value": 25_000, "weight": 25},
            },
            by_currency={
                "RUB": {"value": 55_000, "weight": 55},
                "USD": {"value": 45_000, "weight": 45},
            },
        )

        self.assertEqual(len(recommendations), 1)
        self.assertTrue(recommendations[0])


if __name__ == "__main__":
    unittest.main()
