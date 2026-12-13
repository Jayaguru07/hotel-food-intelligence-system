import sys
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal
from pathlib import Path
from typing import Optional

import pandas as pd
from sqlalchemy.orm import Session, joinedload

from app.core.config import ROOT_DIR
from app.core.exceptions import BadRequestException
from app.models.food import FoodItem
from app.models.ml import ModelTrainingRun, ModelVersion, PredictionRecord
from app.models.record import DailyFoodRecord
from app.models.system import HotelSettings
from app.models.user import User
from app.schemas.ml import ModelVersionResponse, PredictionItemResponse, TrainingRunResponse
from app.services.audit_service import log_audit

if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from ml.prediction.predict import load_model_bundle, predict_item_demand
from ml.preprocessing.pipeline import prepare_hotel_records_dataframe
from ml.training.train import run_public_bootstrap_training, train_and_evaluate


def _load_hotel_history_df(db: Session) -> tuple[pd.DataFrame, HotelSettings]:
    settings_row = db.query(HotelSettings).first()
    holidays = settings_row.holidays_json if settings_row and settings_row.holidays_json else []
    rows = db.query(DailyFoodRecord).order_by(DailyFoodRecord.business_date.asc()).all()
    records = [
        {
            "business_date": r.business_date,
            "food_item_id": r.food_item_id,
            "meal_period": r.meal_period,
            "quantity_sold": float(r.quantity_sold),
            "selling_price": float(r.unit_selling_price),
            "cost_per_portion": float(r.unit_cost),
            "is_stockout": r.is_stockout,
        }
        for r in rows
    ]
    return prepare_hotel_records_dataframe(records, holidays=holidays), settings_row


def train_model(
    db: Session,
    admin_user: User,
    *,
    source: str,
    ip_address: Optional[str] = None,
) -> TrainingRunResponse:
    run = ModelTrainingRun(
        triggered_by=admin_user.id,
        data_source_type=source,
        status="running",
    )
    db.add(run)
    db.flush()

    models_dir = ROOT_DIR / "ml" / "saved_models"
    reports_dir = ROOT_DIR / "ml" / "reports"

    try:
        if source == "public_bootstrap":
            result = run_public_bootstrap_training(ROOT_DIR)
        else:
            history_df, _ = _load_hotel_history_df(db)
            if len(history_df) < 40:
                raise BadRequestException(
                    f"Hotel-specific training requires at least 40 historical daily records (currently {len(history_df)})."
                )
            result = train_and_evaluate(
                history_df,
                data_source_type="hotel_specific",
                dataset_name="MySQL daily_food_records (Hotel Operational History)",
                models_dir=models_dir,
                reports_dir=reports_dir,
            )

        # Check promotion criteria against currently active model of same source type (or baseline)
        active_same = (
            db.query(ModelVersion)
            .filter(ModelVersion.is_active == True, ModelVersion.data_source_type == source)
            .first()
        )
        should_promote = True
        rejection_note = None
        if active_same and float(result["metrics"]["mae"]) > float(active_same.mae) * 1.15:
            should_promote = False
            rejection_note = (
                f"Candidate MAE ({result['metrics']['mae']}) did not meet promotion criteria vs active model MAE ({float(active_same.mae)})."
            )

        if should_promote:
            # Prefer hotel_specific active over public_bootstrap when hotel model is trained
            db.query(ModelVersion).update({ModelVersion.is_active: False})

        # Ensure unique version string even if triggered multiple times quickly
        version_str = result["version"]
        if db.query(ModelVersion).filter(ModelVersion.version == version_str).first():
            version_str = f"{version_str}-{run.id}"

        mv = ModelVersion(
            model_name=result["model_name"],
            version=version_str,
            data_source_type=source,
            training_dataset=result["training_dataset"],
            training_rows=result["training_rows"],
            mae=Decimal(str(result["metrics"]["mae"])),
            rmse=Decimal(str(result["metrics"]["rmse"])),
            wape=Decimal(str(result["metrics"]["wape"])),
            baseline_mae=Decimal(str(result["baseline_metrics"]["mae"])),
            feature_list_json=result["feature_columns"],
            metrics_json={
                "test_metrics": result["metrics"],
                "baseline_metrics": result["baseline_metrics"],
                "beats_baseline": result["beats_baseline"],
                "residual_q80": result["residual_q80"],
                "evaluation_plot_path": result["evaluation_plot_path"],
            },
            artifact_path=result["artifact_path"],
            is_active=should_promote,
            trained_by=admin_user.id,
        )
        db.add(mv)
        db.flush()

        run.status = "completed" if should_promote else "rejected_by_validation"
        run.candidate_models_json = result["candidate_comparison"]
        run.promoted_model_version_id = mv.id if should_promote else None
        run.notes = rejection_note or f"Promoted {mv.model_name} ({mv.version}) with Test MAE={mv.mae}, WAPE={mv.wape}%."
        run.completed_at = datetime.now(timezone.utc).replace(tzinfo=None)

        log_audit(
            db,
            user_id=admin_user.id,
            action="TRAIN_ML_MODEL",
            entity_type="model_training_run",
            entity_id=str(run.id),
            details={"source": source, "status": run.status, "version": mv.version, "mae": float(mv.mae)},
            ip_address=ip_address,
        )
        db.commit()
        db.refresh(run)
    except BadRequestException:
        db.rollback()
        raise
    except Exception as exc:
        run.status = "failed"
        run.notes = str(exc)
        run.completed_at = datetime.now(timezone.utc).replace(tzinfo=None)
        db.commit()
        raise BadRequestException(f"ML training failed: {exc}") from exc

    return TrainingRunResponse(
        id=run.id,
        data_source_type=run.data_source_type,
        status=run.status,
        candidate_models_json=run.candidate_models_json,
        promoted_model_version_id=run.promoted_model_version_id,
        notes=run.notes,
        started_at=run.started_at,
        completed_at=run.completed_at,
    )


def list_models(db: Session) -> dict:
    versions = db.query(ModelVersion).order_by(ModelVersion.trained_at.desc(), ModelVersion.id.desc()).all()
    runs = db.query(ModelTrainingRun).order_by(ModelTrainingRun.started_at.desc(), ModelTrainingRun.id.desc()).limit(20).all()
    return {
        "models": [
            ModelVersionResponse(
                id=m.id,
                model_name=m.model_name,
                version=m.version,
                data_source_type=m.data_source_type,
                training_dataset=m.training_dataset,
                training_rows=m.training_rows,
                mae=float(m.mae),
                rmse=float(m.rmse),
                wape=float(m.wape),
                baseline_mae=float(m.baseline_mae) if m.baseline_mae is not None else None,
                feature_list_json=m.feature_list_json,
                metrics_json=m.metrics_json,
                artifact_path=m.artifact_path,
                is_active=m.is_active,
                trained_at=m.trained_at,
            )
            for m in versions
        ],
        "training_runs": [
            TrainingRunResponse(
                id=r.id,
                data_source_type=r.data_source_type,
                status=r.status,
                candidate_models_json=r.candidate_models_json,
                promoted_model_version_id=r.promoted_model_version_id,
                notes=r.notes,
                started_at=r.started_at,
                completed_at=r.completed_at,
            )
            for r in runs
        ],
    }


def generate_predictions(
    db: Session,
    user: Optional[User],
    *,
    horizon: str = "tomorrow",
    specific_date: Optional[date] = None,
    food_item_id: Optional[int] = None,
    ip_address: Optional[str] = None,
) -> list[PredictionItemResponse]:
    today = date.today()
    if horizon == "tomorrow":
        target_dates = [today + timedelta(days=1)]
    elif horizon == "next_3_days":
        target_dates = [today + timedelta(days=i) for i in range(1, 4)]
    elif horizon == "next_7_days":
        target_dates = [today + timedelta(days=i) for i in range(1, 8)]
    elif horizon == "specific_date":
        if not specific_date:
            raise BadRequestException("target_date is required when horizon='specific_date'.")
        target_dates = [specific_date]
    else:
        raise BadRequestException("Invalid horizon.")

    foods_q = db.query(FoodItem).filter(FoodItem.deleted_at.is_(None), FoodItem.is_active == True)
    if food_item_id:
        foods_q = foods_q.filter(FoodItem.id == food_item_id)
    foods = foods_q.order_by(FoodItem.name.asc()).all()
    if not foods:
        return []

    history_df, settings_row = _load_hotel_history_df(db)
    min_days = settings_row.min_days_for_hotel_ml if settings_row else 14
    holidays = set(settings_row.holidays_json or []) if settings_row else set()

    active_mv = db.query(ModelVersion).filter(ModelVersion.is_active == True).order_by(ModelVersion.id.desc()).first()
    bundle = load_model_bundle(active_mv.artifact_path) if active_mv else None

    results: list[PredictionItemResponse] = []
    # Maintain rolling simulated history for multi-day horizons without mutating real records
    working_df = history_df.copy()

    for t_date in target_dates:
        is_holiday = t_date.isoformat() in holidays
        for food in foods:
            out = predict_item_demand(
                history_df=working_df,
                food_item_id=food.id,
                food_name=food.name,
                meal_period=food.meal_period,
                target_date=pd.Timestamp(t_date),
                selling_price=float(food.selling_price),
                cost_per_portion=float(food.cost_per_portion),
                is_holiday=is_holiday,
                min_days_for_hotel_ml=min_days,
                model_bundle=bundle,
            )

            existing = (
                db.query(PredictionRecord)
                .filter(
                    PredictionRecord.target_date == t_date,
                    PredictionRecord.food_item_id == food.id,
                    PredictionRecord.meal_period == food.meal_period,
                )
                .first()
            )
            if existing:
                existing.model_version_id = active_mv.id if active_mv else None
                existing.prediction_mode = out["prediction_mode"]
                existing.predicted_demand = Decimal(str(out["predicted_demand"]))
                existing.prediction_lower = Decimal(str(out["prediction_lower"]))
                existing.prediction_upper = Decimal(str(out["prediction_upper"]))
                existing.historical_avg = Decimal(str(out["historical_avg"]))
                existing.comparable_weekday_avg = Decimal(str(out["comparable_weekday_avg"]))
                existing.confidence_level = out["confidence_level"]
                existing.explanation = out["explanation"]
                existing.features_snapshot_json = out["features_snapshot"]
                rec_obj = existing
            else:
                rec_obj = PredictionRecord(
                    target_date=t_date,
                    food_item_id=food.id,
                    meal_period=food.meal_period,
                    model_version_id=active_mv.id if active_mv else None,
                    prediction_mode=out["prediction_mode"],
                    predicted_demand=Decimal(str(out["predicted_demand"])),
                    prediction_lower=Decimal(str(out["prediction_lower"])),
                    prediction_upper=Decimal(str(out["prediction_upper"])),
                    historical_avg=Decimal(str(out["historical_avg"])),
                    comparable_weekday_avg=Decimal(str(out["comparable_weekday_avg"])),
                    confidence_level=out["confidence_level"],
                    explanation=out["explanation"],
                    features_snapshot_json=out["features_snapshot"],
                    created_by=user.id if user else None,
                )
                db.add(rec_obj)
            db.flush()

            hist_avg = out["historical_avg"] or 0.0
            change_pct = round(((out["predicted_demand"] - hist_avg) / hist_avg) * 100, 1) if hist_avg > 0 else None

            results.append(
                PredictionItemResponse(
                    id=rec_obj.id,
                    target_date=t_date,
                    food_item_id=food.id,
                    food_name=food.name,
                    serving_unit=food.serving_unit,
                    meal_period=food.meal_period,
                    model_version=active_mv.version if active_mv else "cold-start-baseline",
                    prediction_mode=out["prediction_mode"],
                    predicted_demand=out["predicted_demand"],
                    prediction_lower=out["prediction_lower"],
                    prediction_upper=out["prediction_upper"],
                    historical_avg=hist_avg,
                    comparable_weekday_avg=out["comparable_weekday_avg"],
                    demand_change_pct=change_pct,
                    confidence_level=out["confidence_level"],
                    explanation=out["explanation"],
                    created_at=rec_obj.created_at,
                )
            )

            # Append predicted step to working_df ONLY for multi-day recursive horizon (never saved as real sales)
            if len(target_dates) > 1 and out["predicted_demand"] > 0:
                next_row = pd.DataFrame(
                    [
                        {
                            "business_date": pd.Timestamp(t_date),
                            "food_item_id": food.id,
                            "meal_period": food.meal_period,
                            "quantity_sold": out["predicted_demand"],
                            "selling_price": float(food.selling_price),
                            "cost_per_portion": float(food.cost_per_portion),
                            "is_stockout": False,
                            "is_holiday": is_holiday,
                        }
                    ]
                )
                working_df = pd.concat([working_df, next_row], ignore_index=True)

    if user:
        log_audit(
            db,
            user_id=user.id,
            action="GENERATE_PREDICTIONS",
            entity_type="prediction_record",
            details={"horizon": horizon, "dates": [d.isoformat() for d in target_dates], "count": len(results)},
            ip_address=ip_address,
        )
    db.commit()
    return results


def list_predictions(
    db: Session,
    *,
    date_from: Optional[date] = None,
    date_to: Optional[date] = None,
    food_item_id: Optional[int] = None,
) -> list[PredictionItemResponse]:
    q = db.query(PredictionRecord).options(joinedload(PredictionRecord.food_item), joinedload(PredictionRecord.model_version))
    if date_from:
        q = q.filter(PredictionRecord.target_date >= date_from)
    if date_to:
        q = q.filter(PredictionRecord.target_date <= date_to)
    if food_item_id:
        q = q.filter(PredictionRecord.food_item_id == food_item_id)

    rows = q.order_by(PredictionRecord.target_date.asc(), PredictionRecord.food_item_id.asc()).limit(200).all()
    items = []
    for r in rows:
        pred = float(r.predicted_demand)
        hist = float(r.historical_avg) if r.historical_avg is not None else 0.0
        chg = round(((pred - hist) / hist) * 100, 1) if hist > 0 else None
        items.append(
            PredictionItemResponse(
                id=r.id,
                target_date=r.target_date,
                food_item_id=r.food_item_id,
                food_name=r.food_item.name if r.food_item else f"Item {r.food_item_id}",
                serving_unit=r.food_item.serving_unit if r.food_item else "portions",
                meal_period=r.meal_period,
                model_version=r.model_version.version if r.model_version else "cold-start-baseline",
                prediction_mode=r.prediction_mode,
                predicted_demand=pred,
                prediction_lower=float(r.prediction_lower) if r.prediction_lower is not None else None,
                prediction_upper=float(r.prediction_upper) if r.prediction_upper is not None else None,
                historical_avg=hist,
                comparable_weekday_avg=float(r.comparable_weekday_avg) if r.comparable_weekday_avg is not None else None,
                demand_change_pct=chg,
                confidence_level=r.confidence_level,
                explanation=r.explanation,
                created_at=r.created_at,
            )
        )
    return items

