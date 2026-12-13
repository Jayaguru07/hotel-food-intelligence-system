from datetime import date, datetime, time, timezone
from decimal import Decimal
from sqlalchemy import (
    BigInteger,
    Boolean,
    Date,
    DateTime,
    Enum,
    ForeignKey,
    Index,
    Integer,
    Numeric,
    String,
    Text,
    Time,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database.base import Base
from app.models.food import MEAL_PERIODS


def utcnow():
    return datetime.now(timezone.utc).replace(tzinfo=None)


class DailyFoodRecord(Base):
    __tablename__ = "daily_food_records"
    __table_args__ = (
        UniqueConstraint("business_date", "food_item_id", "meal_period", name="uq_daily_food_meal"),
        Index("ix_daily_food_date_item", "business_date", "food_item_id"),
    )

    id: Mapped[int] = mapped_column(BigInteger().with_variant(Integer, "sqlite"), primary_key=True, autoincrement=True)
    business_date: Mapped[date] = mapped_column(Date, nullable=False, index=True)
    food_item_id: Mapped[int] = mapped_column(Integer, ForeignKey("food_items.id"), nullable=False, index=True)
    meal_period: Mapped[str] = mapped_column(Enum(*MEAL_PERIODS, name="record_meal_period_enum"), nullable=False)
    quantity_prepared: Mapped[Decimal] = mapped_column(Numeric(10, 2), nullable=False)
    quantity_sold: Mapped[Decimal] = mapped_column(Numeric(10, 2), nullable=False)
    edible_leftover: Mapped[Decimal] = mapped_column(Numeric(10, 2), default=Decimal("0.00"), nullable=False)
    discarded_quantity: Mapped[Decimal] = mapped_column(Numeric(10, 2), default=Decimal("0.00"), nullable=False)
    usable_opening_stock: Mapped[Decimal] = mapped_column(Numeric(10, 2), default=Decimal("0.00"), nullable=False)
    is_stockout: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    stockout_time: Mapped[time | None] = mapped_column(Time, nullable=True)
    unit_selling_price: Mapped[Decimal] = mapped_column(Numeric(10, 2), nullable=False)
    unit_cost: Mapped[Decimal] = mapped_column(Numeric(10, 2), nullable=False)
    is_flagged_inconsistent: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    inconsistency_note: Mapped[str | None] = mapped_column(String(255), nullable=True)
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    entered_by: Mapped[int] = mapped_column(Integer, ForeignKey("users.id"), nullable=False, index=True)
    updated_by: Mapped[int | None] = mapped_column(Integer, ForeignKey("users.id"), nullable=True)
    import_id: Mapped[int | None] = mapped_column(Integer, ForeignKey("excel_import_history.id"), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow, onupdate=utcnow, nullable=False)

    food_item = relationship("FoodItem")
    wastage_record = relationship("FoodWastageRecord", back_populates="daily_record", uselist=False, cascade="all, delete-orphan")


class FoodWastageRecord(Base):
    __tablename__ = "food_wastage_records"

    id: Mapped[int] = mapped_column(BigInteger().with_variant(Integer, "sqlite"), primary_key=True, autoincrement=True)
    daily_record_id: Mapped[int] = mapped_column(
        BigInteger().with_variant(Integer, "sqlite"),
        ForeignKey("daily_food_records.id", ondelete="CASCADE"),
        unique=True,
        nullable=False,
    )
    business_date: Mapped[date] = mapped_column(Date, nullable=False, index=True)
    food_item_id: Mapped[int] = mapped_column(Integer, ForeignKey("food_items.id"), nullable=False, index=True)
    meal_period: Mapped[str] = mapped_column(Enum(*MEAL_PERIODS, name="wastage_meal_period_enum"), nullable=False)
    discarded_quantity: Mapped[Decimal] = mapped_column(Numeric(10, 2), nullable=False)
    edible_leftover: Mapped[Decimal] = mapped_column(Numeric(10, 2), nullable=False)
    unit_cost: Mapped[Decimal] = mapped_column(Numeric(10, 2), nullable=False)
    estimated_wastage_cost: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)
    wastage_percentage: Mapped[Decimal] = mapped_column(Numeric(6, 2), nullable=False)
    wastage_reason: Mapped[str] = mapped_column(String(64), default="overproduction", nullable=False)
    recorded_by: Mapped[int] = mapped_column(Integer, ForeignKey("users.id"), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow, onupdate=utcnow, nullable=False)

    daily_record = relationship("DailyFoodRecord", back_populates="wastage_record")
    food_item = relationship("FoodItem")

