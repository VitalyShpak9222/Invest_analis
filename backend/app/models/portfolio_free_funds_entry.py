from sqlalchemy import Column, Integer, String, DateTime, Float, ForeignKey
from sqlalchemy.sql import func

from app.database import Base


class PortfolioFreeFundsEntry(Base):
    __tablename__ = "portfolio_free_funds_entries"

    id = Column(Integer, primary_key=True, index=True)
    portfolio_id = Column(Integer, ForeignKey("portfolios.id", ondelete="CASCADE"), nullable=False, index=True)
    currency = Column(String(3), nullable=False, index=True)
    amount = Column(Float, nullable=False, default=0.0)
    added_at = Column(DateTime(timezone=True), nullable=False, server_default=func.now())
    created_at = Column(DateTime(timezone=True), nullable=False, server_default=func.now())
