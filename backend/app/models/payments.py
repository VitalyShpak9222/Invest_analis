from sqlalchemy import Column, Integer, String, DateTime, Float, ForeignKey, Boolean, Text, Enum as SQLEnum, UniqueConstraint
from sqlalchemy.orm import relationship
from sqlalchemy.sql import func
import enum

from app.database import Base


class PaymentType(str, enum.Enum):
    """Типы выплат"""
    DIVIDEND = "dividend"  # Дивиденды по акциям
    COUPON = "coupon"  # Купоны по облигациям
    AMORTIZATION = "amortization"  # Амортизация облигаций
    FUND_DISTRIBUTION = "fund_distribution"  # Выплаты по фондам


class Currency(Base):
    """Справочник валют"""
    __tablename__ = "currencies"

    id = Column(Integer, primary_key=True, index=True)
    code = Column(String(3), unique=True, index=True, nullable=False)  # USD, EUR, RUB
    name = Column(String(100), nullable=False)  # US Dollar, Euro, Russian Ruble
    symbol = Column(String(5), nullable=True)  # $, €, ₽
    
    def __repr__(self):
        return f"<Currency {self.code}>"


class Payment(Base):
    """
    Единая таблица для всех типов выплат:
    - Дивиденды по акциям
    - Купоны по облигациям
    - Амортизация облигаций
    - Выплаты по фондам (ETF, БПИФ, ПИФ)
    
    Источник данных: MOEX ISS API
    """
    __tablename__ = "payments"

    id = Column(Integer, primary_key=True, index=True)
    
    # Тип выплаты
    payment_type = Column(SQLEnum(PaymentType), nullable=False, index=True)
    
    # Тикер инструмента (для быстрого поиска)
    ticker = Column(String(50), index=True, nullable=False)
    
    # Связь с инструментом в market_data
    market_data_id = Column(Integer, ForeignKey("market_data.id"), index=True, nullable=True)
    
    # Название инструмента
    instrument_name = Column(String(255), nullable=True)
    
    # Даты
    payment_date = Column(DateTime(timezone=True), nullable=True)  # Дата выплаты
    record_date = Column(DateTime(timezone=True), nullable=True)  # Дата закрытия реестра
    declared_date = Column(DateTime(timezone=True), nullable=True)  # Дата объявления
    period_start = Column(DateTime(timezone=True), nullable=True)  # Начало периода
    period_end = Column(DateTime(timezone=True), nullable=True)  # Конец периода
    
    # Суммы
    value = Column(Float, nullable=False)  # Сумма выплаты
    gross_value = Column(Float, nullable=True)  # Брутто сумма (для дивидендов)
    value_percent = Column(Float, nullable=True)  # Процент от номинала (для купонов)
    
    # Валюта выплаты
    currency = Column(String(3), ForeignKey("currencies.code"), nullable=False, default="RUB")
    
    # Relationships
    market_data = relationship("MarketData", back_populates="payments")
    
    # Номер купона (для облигаций)
    coupon_period = Column(Integer, nullable=True)
    
    # Размер амортизации (для амортизаций)
    amortization_size = Column(Float, nullable=True)
    
    # Номинал после амортизации
    remaining_nominal = Column(Float, nullable=True)
    
    # Дополнительные данные из API (хранятся как JSON)
    # Для дивидендов: dividend_type, report_year
    # Для купонов: end_date, faceunit
    # Для фондов: distribution_type
    extra_data = Column(Text, nullable=True)  # JSON строка
    
    # Метаданные
    source = Column(String(20), default="MOEX")  # Источник данных
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), onupdate=func.now())
    
    # Индексы для быстрого поиска
    __table_args__ = (
        UniqueConstraint('payment_type', 'ticker', 'payment_date', 'record_date', name='uq_payment_ticker_date'),
    )
    
    def __repr__(self):
        return f"<Payment {self.payment_type.value} {self.ticker} {self.value} {self.currency} on {self.payment_date}>"
