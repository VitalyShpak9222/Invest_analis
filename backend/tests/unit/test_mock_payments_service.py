import unittest
from datetime import datetime, timezone

from app.services.mock_payments_service import (
    aggregate_payment_assets,
    build_mock_coupon_payments,
    build_mock_dividend_payments,
    build_security_mock_payments,
    summarize_income_assets,
)


class MockPaymentsServiceTest(unittest.TestCase):
    def setUp(self):
        self.as_of = datetime(2026, 5, 19, tzinfo=timezone.utc)

    def test_dividends_are_based_on_actual_position_value(self):
        rows = build_mock_dividend_payments(
            [
                {
                    "ticker": "SBER",
                    "name": "Sber",
                    "quantity": 10,
                    "current_value": 32_000,
                    "current_price": 3_200,
                }
            ],
            2026,
            self.as_of,
        )

        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]["ticker"], "SBER")
        self.assertEqual(rows[0]["date"], "2026-07-18")
        self.assertEqual(rows[0]["total_amount"], 3392.0)
        self.assertEqual(rows[0]["amount_per_share"], 339.2)

    def test_coupons_and_income_summary_use_the_same_payment_rows(self):
        rows = build_mock_coupon_payments(
            [
                {
                    "ticker": "RU000A105EX7",
                    "name": "Corporate bond",
                    "quantity": 3,
                    "current_value": 3_000,
                    "current_price": 1_000,
                }
            ],
            2026,
            self.as_of,
        )
        summary = summarize_income_assets(rows)

        self.assertEqual([row["date"] for row in rows], ["2026-06-14", "2026-09-14", "2026-12-14"])
        self.assertEqual(sum(row["total_amount"] for row in rows), 363.0)
        self.assertEqual(len(summary), 1)
        self.assertEqual(summary[0]["annual_income"], 363.0)
        self.assertEqual(summary[0]["yield"], 12.1)

    def test_duplicate_positions_are_aggregated_before_payments(self):
        rows = aggregate_payment_assets(
            [
                {"ticker": "SBER", "name": "Sber", "quantity": 2, "current_value": 600, "current_price": 300},
                {"ticker": "sber", "name": "Sberbank", "quantity": 3, "current_value": 960, "current_price": 320},
            ]
        )

        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]["ticker"], "SBER")
        self.assertEqual(rows[0]["quantity"], 5)
        self.assertEqual(rows[0]["current_value"], 1560)
        self.assertEqual(rows[0]["current_price"], 312)

    def test_past_payment_dates_are_not_returned(self):
        rows = build_mock_dividend_payments(
            [
                {
                    "ticker": "SBER",
                    "name": "Sber",
                    "quantity": 10,
                    "current_value": 32_000,
                    "current_price": 3_200,
                }
            ],
            2026,
            datetime(2026, 8, 1, tzinfo=timezone.utc),
        )

        self.assertEqual(rows, [])

    def test_stock_without_dividend_profile_returns_no_payments(self):
        rows = build_mock_dividend_payments(
            [
                {
                    "ticker": "YNDX",
                    "name": "Yandex",
                    "quantity": 4,
                    "current_value": 18_000,
                    "current_price": 4_500,
                }
            ],
            2026,
            self.as_of,
        )

        self.assertEqual(rows, [])

    def test_unknown_stock_uses_default_realistic_dividend_profile(self):
        rows = build_mock_dividend_payments(
            [
                {
                    "ticker": "TEST",
                    "name": "Unknown stock",
                    "quantity": 20,
                    "current_value": 10_000,
                    "current_price": 500,
                }
            ],
            2026,
            self.as_of,
        )

        self.assertEqual([row["date"] for row in rows], ["2026-07-25", "2026-12-15"])
        self.assertEqual(sum(row["total_amount"] for row in rows), 680.0)
        self.assertEqual(rows[0]["payment_type"], "dividend")

    def test_coupon_calendar_keeps_only_future_dates_in_selected_year(self):
        rows = build_mock_coupon_payments(
            [
                {
                    "ticker": "RU000A105EX7",
                    "name": "Corporate bond",
                    "quantity": 3,
                    "current_value": 3_000,
                    "current_price": 1_000,
                }
            ],
            2026,
            datetime(2026, 7, 1, tzinfo=timezone.utc),
        )

        self.assertEqual([row["date"] for row in rows], ["2026-09-14", "2026-12-14"])
        self.assertEqual(sum(row["total_amount"] for row in rows), 363.0)

    def test_security_all_payments_chooses_type_by_ticker_kind(self):
        stock_rows, stock_total = build_security_mock_payments("SBER", "all", limit=10, offset=0, as_of=self.as_of)
        bond_rows, bond_total = build_security_mock_payments(
            "RU000A105EX7",
            "all",
            limit=10,
            offset=0,
            as_of=self.as_of,
        )

        self.assertEqual(stock_total, 1)
        self.assertEqual(stock_rows[0]["payment_type"], "dividend")
        self.assertEqual(bond_total, 3)
        self.assertTrue(all(row["payment_type"] == "coupon" for row in bond_rows))

    def test_security_mock_payments_support_pagination(self):
        rows, total = build_security_mock_payments(
            "RU000A105EX7",
            "coupon",
            limit=1,
            offset=1,
            as_of=self.as_of,
        )

        self.assertEqual(total, 3)
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]["date"], "2026-09-14")


if __name__ == "__main__":
    unittest.main()
