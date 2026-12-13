from datetime import date, datetime, timezone
from decimal import Decimal
from sqlalchemy import (
    BigInteger,
    Date,
    DateTime,
    Enum,
    ForeignKey,
    Integer,
    JSON,
    Numeric,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database.base import Base
from app.models.food import MEAL_PERIODS


def utcnow():
    return datetime.now(timezone.utc).replace(tzinfo=None)


class RecommendationRecord(Base):
    __tablename__ = "recommendation_records"
    __table_args__ = (
        UniqueConstraint("target_date", "food_item_id", "meal_period", name="uq_rec_date_item_meal"),
    )

    id: Mapped[int] = mapped_column(BigInteger().with_variant(Integer, "sqlite"), primary_key=True, autoincrement=True)
    target_date: Mapped[date] = mapped_column(Date, nullable=False, index=True)
    food_item_id: Mapped[int] = mapped_column(Integer, ForeignKey("food_items.id"), nullable=False, index=True)
    meal_period: Mapped[str] = mapped_column(Enum(*MEAL_PERIODS, name="rec_meal_period_enum"), nullable=False)
    prediction_id: Mapped[int | None] = mapped_column(
        BigInteger().with_variant(Integer, "sqlite"),
        ForeignKey("prediction_records.id"),
        nullable=True,
    )
    predicted_demand: Mapped[Decimal] = mapped_column(Numeric(10, 2), nullable=False)
    safety_buffer: Mapped[Decimal] = mapped_column(Numeric(10, 2), nullable=False)
    usable_opening_stock: Mapped[Decimal] = mapped_column(Numeric(10, 2), default=Decimal("0.00"), nullable=False)
    recommended_quantity: Mapped[Decimal] = mapped_column(Numeric(10, 2), nullable=False)
    approved_quantity: Mapped[Decimal | None] = mapped_column(Numeric(10, 2), nullable=True)
    actual_prepared_quantity: Mapped[Decimal | None] = mapped_column(Numeric(10, 2), nullable=True)
    status: Mapped[str] = mapped_column(
        Enum("pending", "approved", "modified", "rejected", name="rec_status_enum"),
        default="pending",
        nullable=False,
    )
    explanation: Mapped[str] = mapped_column(Text, nullable=False)
    factors_json: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    reviewed_by: Mapped[int | None] = mapped_column(Integer, ForeignKey("users.id"), nullable=True)
    reviewed_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow, onupdate=utcnow, nullable=False)

    food_item = relationship("FoodItem")
    prediction = relationship("PredictionRecord")

