import unittest
from datetime import datetime, timezone
from types import SimpleNamespace
from unittest.mock import patch

from fastapi import HTTPException
from pydantic import ValidationError

from app.models.portfolio import AssetClass, Portfolio, PortfolioAsset
from app.routers import auth as auth_router
from app.routers import market as market_router
from app.routers import portfolio as portfolio_router
from app.schemas.portfolio import (
    AssetCreate,
    AssetUpdate,
    FreeFundsEntryCreate,
    PortfolioCreate,
    PortfolioUpdate,
)
from app.schemas.user import LoginRequest, UserCreate
from app.utils.security import get_current_user


class ScalarResult:
    def __init__(self, rows):
        self.rows = rows

    def all(self):
        return self.rows


class FakeResult:
    def __init__(self, scalar=None, scalars=None, rows=None):
        self.scalar = scalar
        self.scalar_rows = [] if scalars is None else scalars
        self.rows = [] if rows is None else rows

    def scalar_one_or_none(self):
        return self.scalar

    def scalars(self):
        return ScalarResult(self.scalar_rows)

    def all(self):
        return self.rows


class FakeDB:
    def __init__(self, *results):
        self.results = list(results)
        self.added = []
        self.deleted = []
        self.commit_count = 0
        self.refreshed = []
        self.next_id = 100

    async def execute(self, _query):
        if not self.results:
            return FakeResult()
        return self.results.pop(0)

    def add(self, obj):
        if getattr(obj, "id", None) is None:
            obj.id = self.next_id
            self.next_id += 1
        now = datetime.now(timezone.utc)
        if getattr(obj, "created_at", None) is None:
            obj.created_at = now
        if hasattr(obj, "added_at") and getattr(obj, "added_at", None) is None:
            obj.added_at = now
        self.added.append(obj)

    async def commit(self):
        self.commit_count += 1

    async def refresh(self, obj):
        self.refreshed.append(obj)
        if getattr(obj, "id", None) is None:
            obj.id = self.next_id
            self.next_id += 1
        if getattr(obj, "created_at", None) is None:
            obj.created_at = datetime.now(timezone.utc)

    async def delete(self, obj):
        self.deleted.append(obj)


class FakeMarketService:
    batch_data = {}
    summary_payload = {}
    refresh_payload = None

    def __init__(self, _db):
        pass

    async def get_batch_market_data(self, tickers):
        return {
            ticker.upper(): self.batch_data.get(ticker.upper(), {})
            for ticker in tickers
        }

    async def calculate_portfolio_value(self, user_id, portfolio_id=None, period="all"):
        payload = dict(self.summary_payload)
        payload["called_with"] = {
            "user_id": user_id,
            "portfolio_id": portfolio_id,
            "period": period,
        }
        return payload

    async def refresh_market_data(self, ticker):
        if self.refresh_payload is None:
            return None
        payload = dict(self.refresh_payload)
        payload["ticker"] = ticker.upper()
        return payload


class FakeMOEXService:
    security_info = {"name": "Sberbank"}
    asset_class = AssetClass.STOCK

    def __init__(self, _db):
        pass

    async def determine_asset_class(self, _ticker):
        return self.asset_class

    async def get_security_info(self, _ticker):
        return self.security_info


def make_portfolio(**overrides):
    data = {
        "id": 10,
        "user_id": 7,
        "name": "Long-term",
        "description": "Base portfolio",
        "is_default": False,
        "free_funds_rub": 0,
        "free_funds_usd": 0,
        "free_funds_eur": 0,
        "created_at": datetime.now(timezone.utc),
    }
    data.update(overrides)
    return Portfolio(**data)


def make_asset(**overrides):
    data = {
        "id": 20,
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


class PortfolioApiWorkflowTest(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.user = SimpleNamespace(id=7)
        FakeMarketService.batch_data = {}
        FakeMarketService.summary_payload = {
            "total_value": 0,
            "total_cost": 0,
            "profit_loss": 0,
            "profit_loss_percent": 0,
            "change_1d": 0,
            "change_1m": 0,
            "change_1y": 0,
            "change_all": 0,
            "assets_value": 0,
            "free_funds": {"RUB": 0, "USD": 0, "EUR": 0, "total_rub": 0},
            "free_funds_by_currency": {},
        }

    async def test_create_portfolio_saves_name_and_binds_to_user(self):
        previous_default = make_portfolio(id=9, is_default=True)
        db = FakeDB(FakeResult(scalars=[previous_default]))

        result = await portfolio_router.create_portfolio(
            PortfolioCreate(name="Dividend plan", description="2026", is_default=True),
            current_user=self.user,
            db=db,
        )

        self.assertEqual(result.name, "Dividend plan")
        self.assertEqual(result.description, "2026")
        self.assertEqual(result.user_id, self.user.id)
        self.assertTrue(result.is_default)
        self.assertFalse(previous_default.is_default)
        self.assertEqual(db.commit_count, 1)

    async def test_update_portfolio_changes_parameters(self):
        portfolio = make_portfolio()
        db = FakeDB(FakeResult(scalar=portfolio), FakeResult(scalars=[]))

        result = await portfolio_router.update_portfolio(
            10,
            PortfolioUpdate(name="Updated name", description="Updated", is_default=True),
            current_user=self.user,
            db=db,
        )

        self.assertEqual(result.name, "Updated name")
        self.assertEqual(result.description, "Updated")
        self.assertTrue(result.is_default)
        self.assertEqual(db.commit_count, 1)

    async def test_free_funds_are_saved_by_currency(self):
        portfolio = make_portfolio()
        db = FakeDB(FakeResult(scalar=portfolio))

        result = await portfolio_router.update_free_funds(
            10,
            {"RUB": 15000, "USD": 120.5, "EUR": 80},
            current_user=self.user,
            db=db,
        )

        self.assertEqual(result.free_funds_rub, 15000)
        self.assertEqual(result.free_funds_usd, 120.5)
        self.assertEqual(result.free_funds_eur, 80)
        self.assertEqual(db.commit_count, 1)

    async def test_add_asset_saves_ticker_quantity_average_price_and_value(self):
        db = FakeDB(FakeResult(scalar=make_portfolio()))
        FakeMarketService.batch_data = {"SBER": {"last_price": 320}}

        with patch.object(portfolio_router, "MOEXService", FakeMOEXService), patch.object(
            portfolio_router, "MarketService", FakeMarketService
        ):
            result = await portfolio_router.create_asset(
                AssetCreate(
                    portfolio_id=10,
                    ticker="sber",
                    name="Sberbank",
                    quantity=10,
                    average_price=250,
                    currency="RUB",
                ),
                current_user=self.user,
                db=db,
            )

        self.assertEqual(result["ticker"], "SBER")
        self.assertEqual(result["quantity"], 10)
        self.assertEqual(result["average_price"], 250)
        self.assertEqual(result["current_price"], 320)
        self.assertEqual(result["current_value"], 3200)
        self.assertEqual(result["profit_loss"], 700)
        self.assertEqual(result["profit_loss_percent"], 28)

    async def test_update_asset_recalculates_position_after_quantity_change(self):
        asset = make_asset(quantity=10, average_price=250)
        db = FakeDB(FakeResult(scalar=asset))
        FakeMarketService.batch_data = {"SBER": {"last_price": 300}}

        with patch.object(portfolio_router, "MarketService", FakeMarketService):
            result = await portfolio_router.update_asset(
                20,
                AssetUpdate(quantity=12, average_price=260),
                current_user=self.user,
                db=db,
            )

        self.assertEqual(asset.quantity, 12)
        self.assertEqual(asset.average_price, 260)
        self.assertEqual(result["current_value"], 3600)
        self.assertEqual(result["profit_loss"], 480)
        self.assertAlmostEqual(result["profit_loss_percent"], 15.3846153846)

    async def test_delete_asset_removes_only_user_owned_asset(self):
        asset = make_asset()
        db = FakeDB(FakeResult(scalar=asset))

        await portfolio_router.delete_asset(20, current_user=self.user, db=db)

        self.assertEqual(db.deleted, [asset])
        self.assertEqual(db.commit_count, 1)

    async def test_portfolio_summary_is_recalculated_with_selected_structure(self):
        FakeMarketService.summary_payload.update(
            {
                "total_value": 4200,
                "total_cost": 3500,
                "profit_loss": 700,
                "profit_loss_percent": 20,
                "change_all": 20,
                "assets_value": 4000,
                "free_funds": {"RUB": 200, "USD": 0, "EUR": 0, "total_rub": 200},
            }
        )

        with patch.object(portfolio_router, "MarketService", FakeMarketService):
            result = await portfolio_router.get_portfolio_summary(
                portfolio_id=10,
                period="all",
                current_user=self.user,
                db=FakeDB(),
            )

        self.assertEqual(result["total_value"], 4200)
        self.assertEqual(result["profit_loss"], 700)
        self.assertEqual(result["free_funds"]["total_rub"], 200)

    def test_negative_quantity_and_negative_money_are_rejected_by_schema(self):
        with self.assertRaises(ValidationError):
            AssetCreate(
                portfolio_id=10,
                ticker="SBER",
                name="Sberbank",
                quantity=-1,
                average_price=250,
            )

        with self.assertRaises(ValidationError):
            FreeFundsEntryCreate(currency="RUB", amount=-10)

    def test_empty_portfolio_and_asset_requests_are_rejected_by_schema(self):
        with self.assertRaises(ValidationError):
            PortfolioCreate(name="")

        with self.assertRaises(ValidationError):
            AssetCreate(
                portfolio_id=10,
                ticker="",
                name="",
                quantity=1,
                average_price=1,
            )

    async def test_invalid_portfolio_or_asset_returns_not_found(self):
        with self.assertRaises(HTTPException) as portfolio_error:
            await portfolio_router.update_portfolio(
                404,
                PortfolioUpdate(name="Missing"),
                current_user=self.user,
                db=FakeDB(FakeResult(scalar=None)),
            )
        self.assertEqual(portfolio_error.exception.status_code, 404)

        with self.assertRaises(HTTPException) as asset_error:
            await portfolio_router.delete_asset(
                404,
                current_user=self.user,
                db=FakeDB(FakeResult(scalar=None)),
            )
        self.assertEqual(asset_error.exception.status_code, 404)


class AuthAndMarketApiTest(unittest.IsolatedAsyncioTestCase):
    async def test_registration_uses_auth_service(self):
        user = SimpleNamespace(
            id=1,
            email="test@example.com",
            username="tester",
            full_name=None,
            is_active=True,
            is_verified=False,
            created_at=datetime.now(timezone.utc),
        )

        class FakeAuthService:
            def __init__(self, _db):
                pass

            async def register(self, user_data):
                self.__class__.last_user_data = user_data
                return user

        with patch.object(auth_router, "AuthService", FakeAuthService):
            result = await auth_router.register(
                UserCreate(email="test@example.com", username="tester", password="strongpass"),
                db=FakeDB(),
            )

        self.assertEqual(result.email, "test@example.com")
        self.assertEqual(FakeAuthService.last_user_data.username, "tester")

    async def test_login_with_invalid_credentials_returns_401(self):
        class FakeAuthService:
            def __init__(self, _db):
                pass

            async def login(self, _email, _password):
                raise ValueError("Invalid credentials")

        with patch.object(auth_router, "AuthService", FakeAuthService):
            with self.assertRaises(HTTPException) as ctx:
                await auth_router.login(
                    LoginRequest(email="wrong@example.com", password="bad"),
                    db=FakeDB(),
                )

        self.assertEqual(ctx.exception.status_code, 401)

    async def test_nonexistent_ticker_is_reported_as_invalid(self):
        FakeMOEXService.security_info = None
        with patch.object(market_router, "MOEXService", FakeMOEXService):
            result = await market_router.validate_ticker(
                "NO_SUCH_TICKER",
                current_user=SimpleNamespace(id=7),
                db=FakeDB(),
            )

        self.assertFalse(result["valid"])
        self.assertEqual(result["ticker"], "NO_SUCH_TICKER")
        FakeMOEXService.security_info = {"name": "Sberbank"}

    async def test_market_refresh_returns_fresh_api_payload_and_404_for_missing_security(self):
        FakeMarketService.refresh_payload = {
            "name": "Sberbank",
            "asset_class": "stock",
            "last_price": 300,
            "currency": "RUB",
            "source": "moex",
        }
        with patch.object(market_router, "MarketService", FakeMarketService):
            result = await market_router.refresh_security_data(
                "sber",
                current_user=SimpleNamespace(id=7),
                db=FakeDB(),
            )
        self.assertEqual(result["ticker"], "SBER")
        self.assertEqual(result["last_price"], 300)

        FakeMarketService.refresh_payload = None
        with patch.object(market_router, "MarketService", FakeMarketService):
            with self.assertRaises(HTTPException) as ctx:
                await market_router.refresh_security_data(
                    "UNKNOWN",
                    current_user=SimpleNamespace(id=7),
                    db=FakeDB(),
                )
        self.assertEqual(ctx.exception.status_code, 404)


class ProtectedRoutesTest(unittest.TestCase):
    def test_protected_portfolio_routes_require_current_user_dependency(self):
        protected_routes = [
            route
            for route in portfolio_router.router.routes
            if getattr(route, "dependant", None) is not None
        ]

        self.assertGreater(len(protected_routes), 0)
        for route in protected_routes:
            dependency_calls = {dep.call for dep in route.dependant.dependencies}
            self.assertIn(get_current_user, dependency_calls, route.path)

    def test_asset_routes_are_not_shadowed_by_portfolio_id_route(self):
        id_routes = [
            route.path
            for route in portfolio_router.router.routes
            if "{portfolio_id" in route.path
        ]

        self.assertTrue(id_routes)
        self.assertTrue(all("{portfolio_id:int}" in path for path in id_routes))
