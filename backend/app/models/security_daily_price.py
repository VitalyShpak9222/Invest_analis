"""Дневные котировки инструментов (MOEX), одна строка на календарный день."""

from sqlalchemy import (
    Column,
    Integer,
    BigInteger,
    Float,
    Date,
    ForeignKey,
    UniqueConstraint,
)
from sqlalchemy.orm import relationship

from app.database import Base


class SecurityDailyPrice(Base):
    __tablename__ = "security_daily_prices"
    __table_args__ = (
        UniqueConstraint(
            "market_data_id",
            "trade_date",
            name="uq_security_daily_md_trade_date",
        ),
    )

    id = Column(Integer, primary_key=True, index=True)
    market_data_id = Column(
        Integer,
        ForeignKey("market_data.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    trade_date = Column(Date, nullable=False, index=True)
    open_price = Column(Float, nullable=True)
    high_price = Column(Float, nullable=True)
    low_price = Column(Float, nullable=True)
    close_price = Column(Float, nullable=True)
    volume = Column(BigInteger, nullable=True)

    market_data = relationship("MarketData", back_populates="daily_prices")
