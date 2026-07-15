from sqlalchemy import Column, Integer, String, Float, DateTime, UniqueConstraint
from sqlalchemy.sql import func

from app.database import Base


class CurrencyPairRate(Base):
    __tablename__ = "currency_pair_rates"
    __table_args__ = (
        UniqueConstraint("pair_code", name="uq_currency_pair_rates_pair_code"),
    )

    id = Column(Integer, primary_key=True, index=True)
    pair_code = Column(String(32), nullable=False, index=True)  # e.g. USD/RUB
    secid = Column(String(32), nullable=False, index=True)      # e.g. USD000UTSTOM
    board = Column(String(16), nullable=True)

    base_currency = Column(String(3), nullable=False, index=True)   # USD
    quote_currency = Column(String(3), nullable=False, index=True)  # RUB
    rate = Column(Float, nullable=False)

    source = Column(String(16), nullable=False, default="MOEX")
    traded_at = Column(DateTime(timezone=True), nullable=True)
    updated_at = Column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())
