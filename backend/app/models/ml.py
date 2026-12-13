from datetime import date, datetime, timezone
from decimal import Decimal
from sqlalchemy import (
    BigInteger,
    Boolean,
    Date,
    DateTime,
    Enum,
    ForeignKey,
    Integer,
    JSON,
    Numeric,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database.base import Base
from app.models.food import MEAL_PERIODS


def utcnow():
    return datetime.now(timezone.utc).replace(tzinfo=None)


class ModelVersion(Base):
    __tablename__ = "model_versions"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    model_name: Mapped[str] = mapped_column(String(100), nullable=False)
    version: Mapped[str] = mapped_column(String(32), unique=True, nullable=False)
    data_source_type: Mapped[str] = mapped_column(
        Enum("public_bootstrap", "hotel_specific", "hybrid", name="model_source_enum"),
        nullable=False,
    )
    training_dataset: Mapped[str] = mapped_column(String(255), nullable=False)
    training_rows: Mapped[int] = mapped_column(Integer, nullable=False)
    mae: Mapped[Decimal] = mapped_column(Numeric(10, 4), nullable=False)
    rmse: Mapped[Decimal] = mapped_column(Numeric(10, 4), nullable=False)
    wape: Mapped[Decimal] = mapped_column(Numeric(10, 4), nullable=False)
    baseline_mae: Mapped[Decimal | None] = mapped_column(Numeric(10, 4), nullable=True)
    feature_list_json: Mapped[list] = mapped_column(JSON, nullable=False)
    metrics_json: Mapped[dict] = mapped_column(JSON, nullable=False)
    artifact_path: Mapped[str] = mapped_column(String(500), nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    trained_by: Mapped[int | None] = mapped_column(Integer, ForeignKey("users.id"), nullable=True)
    trained_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow, nullable=False)


class ModelTrainingRun(Base):
    __tablename__ = "model_training_runs"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    triggered_by: Mapped[int | None] = mapped_column(Integer, ForeignKey("users.id"), nullable=True)
    data_source_type: Mapped[str] = mapped_column(
        Enum("public_bootstrap", "hotel_specific", name="run_source_enum"),
        nullable=False,
    )
    status: Mapped[str] = mapped_column(
        Enum("running", "completed", "failed", "rejected_by_validation", name="run_status_enum"),
        nullable=False,
    )
    candidate_models_json: Mapped[list | dict | None] = mapped_column(JSON, nullable=True)
    promoted_model_version_id: Mapped[int | None] = mapped_column(Integer, ForeignKey("model_versions.id"), nullable=True)
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    started_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow, nullable=False)
    completed_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)


class PredictionRecord(Base):
    __tablename__ = "prediction_records"
    __table_args__ = (
        UniqueConstraint("target_date", "food_item_id", "meal_period", name="uq_prediction_date_item_meal"),
    )

    id: Mapped[int] = mapped_column(BigInteger().with_variant(Integer, "sqlite"), primary_key=True, autoincrement=True)
    target_date: Mapped[date] = mapped_column(Date, nullable=False, index=True)
    food_item_id: Mapped[int] = mapped_column(Integer, ForeignKey("food_items.id"), nullable=False, index=True)
    meal_period: Mapped[str] = mapped_column(Enum(*MEAL_PERIODS, name="pred_meal_period_enum"), nullable=False)
    model_version_id: Mapped[int | None] = mapped_column(Integer, ForeignKey("model_versions.id"), nullable=True)
    prediction_mode: Mapped[str] = mapped_column(
        Enum("ml_hotel", "ml_bootstrap_reference", "cold_start_fallback", name="prediction_mode_enum"),
        nullable=False,
    )
    predicted_demand: Mapped[Decimal] = mapped_column(Numeric(10, 2), nullable=False)
    prediction_lower: Mapped[Decimal | None] = mapped_column(Numeric(10, 2), nullable=True)
    prediction_upper: Mapped[Decimal | None] = mapped_column(Numeric(10, 2), nullable=True)
    historical_avg: Mapped[Decimal | None] = mapped_column(Numeric(10, 2), nullable=True)
    comparable_weekday_avg: Mapped[Decimal | None] = mapped_column(Numeric(10, 2), nullable=True)
    confidence_level: Mapped[str] = mapped_column(
        Enum("High", "Medium", "Low", "Insufficient Data", name="confidence_level_enum"),
        nullable=False,
    )
    explanation: Mapped[str] = mapped_column(Text, nullable=False)
    features_snapshot_json: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    created_by: Mapped[int | None] = mapped_column(Integer, ForeignKey("users.id"), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow, nullable=False)

    food_item = relationship("FoodItem")
    model_version = relationship("ModelVersion")

