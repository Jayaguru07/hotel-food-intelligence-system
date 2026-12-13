from datetime import date, datetime, timedelta, timezone
from decimal import Decimal
import math
from typing import Optional
from sqlalchemy.orm import Session, joinedload

from app.core.exceptions import NotFoundException
from app.models.food import FoodItem
from app.models.ml import PredictionRecord
from app.models.record import DailyFoodRecord
from app.models.recommendation import RecommendationRecord
from app.models.system import HotelSettings
from app.models.user import User
from app.schemas.recommendation import (
    ApproveRecommendationRequest,
    RecommendationItemResponse,
    RejectRecommendationRequest,
)
from app.services.audit_service import log_audit
from app.services.ml_service import generate_predictions


def _round_quantity(qty: float, serving_unit: str) -> float:
    qty = max(0.0, qty)
    if serving_unit == "portions":
        return float(round(qty))
    return float(round(qty * 2) / 2.0)


def _to_rec_response(rec: RecommendationRecord) -> RecommendationItemResponse:
    return RecommendationItemResponse(
        id=rec.id,
        target_date=rec.target_date,
        food_item_id=rec.food_item_id,
        food_name=rec.food_item.name if rec.food_item else f"Item {rec.food_item_id}",
        serving_unit=rec.food_item.serving_unit if rec.food_item else "portions",
        meal_period=rec.meal_period,
        predicted_demand=float(rec.predicted_demand),
        safety_buffer=float(rec.safety_buffer),
        usable_opening_stock=float(rec.usable_opening_stock),
        recommended_quantity=float(rec.recommended_quantity),
        approved_quantity=float(rec.approved_quantity) if rec.approved_quantity is not None else None,
        actual_prepared_quantity=float(rec.actual_prepared_quantity) if rec.actual_prepared_quantity is not None else None,
        status=rec.status,
        explanation=rec.explanation,
        factors_json=rec.factors_json,
        reviewed_at=rec.reviewed_at,
        created_at=rec.created_at,
    )


def generate_recommendations(
    db: Session,
    admin_user: User,
    *,
    target_date: Optional[date] = None,
    food_item_id: Optional[int] = None,
    ip_address: Optional[str] = None,
) -> list[RecommendationItemResponse]:
    t_date = target_date or (date.today() + timedelta(days=1))
    settings_row = db.query(HotelSettings).first()
    base_buffer_pct = float(settings_row.default_safety_buffer_pct) / 100.0 if settings_row else 0.08
    stockout_weight = float(settings_row.stockout_risk_weight) if settings_row else 1.5
    wastage_weight = float(settings_row.wastage_penalty_weight) if settings_row else 1.0
    allow_leftover_reuse = bool(settings_row.allow_leftover_reuse) if settings_row else False

    # Ensure predictions exist for t_date using only data strictly prior to t_date
    generate_predictions(db, admin_user, horizon="specific_date", specific_date=t_date, food_item_id=food_item_id)

    preds = (
        db.query(PredictionRecord)
        .options(joinedload(PredictionRecord.food_item))
        .filter(PredictionRecord.target_date == t_date)
    )
    if food_item_id:
        preds = preds.filter(PredictionRecord.food_item_id == food_item_id)
    preds = preds.all()

    results: list[RecommendationItemResponse] = []
    lookback_start = t_date - timedelta(days=30)

    for pred in preds:
        food: FoodItem = pred.food_item
        if not food or not food.is_active:
            continue

        hist = (
            db.query(DailyFoodRecord)
            .filter(
                DailyFoodRecord.food_item_id == food.id,
                DailyFoodRecord.meal_period == food.meal_period,
                DailyFoodRecord.business_date >= lookback_start,
                DailyFoodRecord.business_date < t_date,
            )
            .order_by(DailyFoodRecord.business_date.desc())
            .all()
        )

        pred_val = float(pred.predicted_demand)
        hist_avg = float(pred.historical_avg or pred_val)

        # Calculate wastage rate and stockout rate over last 30 days
        total_prep = sum(float(r.quantity_prepared) for r in hist)
        total_disc = sum(float(r.discarded_quantity) for r in hist)
        wastage_rate = (total_disc / total_prep) if total_prep > 0 else 0.0
        stockout_rate = (sum(1 for r in hist if r.is_stockout) / len(hist)) if hist else 0.0

        # Financial margin trade-off: newsvendor-style ratio = margin / (margin + cost)
        sell_price = float(food.selling_price)
        unit_cost = float(food.cost_per_portion)
        margin = max(0.0, sell_price - unit_cost)
        margin_ratio = (margin / sell_price) if sell_price > 0 else 0.5

        # Uncertainty width from prediction interval
        upper = float(pred.prediction_upper) if pred.prediction_upper is not None else pred_val
        uncertainty_spread = max(0.0, upper - pred_val)

        # Dynamic safety buffer combining uncertainty, margin, stockout risk, and wastage penalty
        raw_buffer = (
            pred_val * base_buffer_pct * (0.6 + margin_ratio)
            + uncertainty_spread * 0.25 * (0.5 + stockout_rate * stockout_weight)
            - pred_val * wastage_rate * 0.5 * wastage_weight
        )
        # Allow slight negative adjustment if severe wastage (>12%) and zero stockouts, otherwise clamp safely
        min_buffer = -round(pred_val * 0.08, 2) if (wastage_rate > 0.12 and stockout_rate == 0) else 0.0
        max_buffer = round(max(5.0, pred_val * 0.25), 2)
        safety_buffer = round(max(min_buffer, min(raw_buffer, max_buffer)), 2)

        # Food safety rule: only deduct opening stock if explicitly allowed AND explicitly recorded on t_date or prior approved inventory
        opening_stock = 0.0
        if allow_leftover_reuse and hist:
            latest = hist[0]
            if latest.business_date == t_date - timedelta(days=1) and float(latest.edible_leftover) > 0:
                opening_stock = float(latest.edible_leftover)

        raw_recommended = pred_val + safety_buffer - opening_stock
        recommended_qty = _round_quantity(raw_recommended, food.serving_unit)
        safety_buffer_rounded = round(safety_buffer, 2)

        # Build transparent explanation
        reasons = [f"Forecast demand is {pred_val:.1f} {food.serving_unit} ({pred.confidence_level} confidence)."]
        if hist_avg > 0:
            diff_pct = ((pred_val - hist_avg) / hist_avg) * 100
            if diff_pct >= 8:
                reasons.append(f"Demand is trending up +{diff_pct:.0f}% vs historical average ({hist_avg:.1f}).")
            elif diff_pct <= -8:
                reasons.append(f"Demand is trending down {diff_pct:.0f}% vs historical average ({hist_avg:.1f}).")
        if t_date.weekday() >= 5:
            reasons.append("Weekend calendar pattern is active.")
        if stockout_rate > 0:
            reasons.append(f"Safety buffer increased (+{safety_buffer_rounded:.1f}) due to {stockout_rate*100:.0f}% recent stockout rate and {margin_ratio*100:.0f}% gross margin ratio.")
        elif wastage_rate >= 0.10:
            reasons.append(f"Buffer moderated ({safety_buffer_rounded:+.1f}) due to {wastage_rate*100:.1f}% recent discarded wastage rate.")
        else:
            reasons.append(f"Applied financial-risk safety buffer of {safety_buffer_rounded:+.1f} {food.serving_unit}.")
        if opening_stock > 0:
            reasons.append(f"Deducted {opening_stock:.1f} approved usable leftover stock.")
        else:
            reasons.append("No unapproved prior-day leftovers deducted (food safety policy).")

        factors = {
            "prediction_mode": pred.prediction_mode,
            "confidence_level": pred.confidence_level,
            "is_weekend": t_date.weekday() >= 5,
            "wastage_rate_30d": round(wastage_rate * 100, 2),
            "stockout_rate_30d": round(stockout_rate * 100, 2),
            "gross_margin_ratio": round(margin_ratio * 100, 2),
            "opening_stock_used": opening_stock,
        }

        existing = (
            db.query(RecommendationRecord)
            .filter(
                RecommendationRecord.target_date == t_date,
                RecommendationRecord.food_item_id == food.id,
                RecommendationRecord.meal_period == food.meal_period,
            )
            .first()
        )
        if existing:
            existing.prediction_id = pred.id
            existing.predicted_demand = Decimal(str(pred_val))
            existing.safety_buffer = Decimal(str(safety_buffer_rounded))
            existing.usable_opening_stock = Decimal(str(opening_stock))
            existing.recommended_quantity = Decimal(str(recommended_qty))
            existing.explanation = " ".join(reasons)
            existing.factors_json = factors
            rec = existing
        else:
            rec = RecommendationRecord(
                target_date=t_date,
                food_item_id=food.id,
                meal_period=food.meal_period,
                prediction_id=pred.id,
                predicted_demand=Decimal(str(pred_val)),
                safety_buffer=Decimal(str(safety_buffer_rounded)),
                usable_opening_stock=Decimal(str(opening_stock)),
                recommended_quantity=Decimal(str(recommended_qty)),
                status="pending",
                explanation=" ".join(reasons),
                factors_json=factors,
            )
            db.add(rec)
        db.flush()
        rec.food_item = food
        results.append(_to_rec_response(rec))

    log_audit(
        db,
        user_id=admin_user.id,
        action="GENERATE_RECOMMENDATIONS",
        entity_type="recommendation_record",
        details={"target_date": t_date.isoformat(), "count": len(results)},
        ip_address=ip_address,
    )
    db.commit()
    return results


def list_recommendations(
    db: Session,
    *,
    target_date: Optional[date] = None,
    status: Optional[str] = None,
) -> list[RecommendationItemResponse]:
    q = db.query(RecommendationRecord).options(joinedload(RecommendationRecord.food_item))
    if target_date:
        q = q.filter(RecommendationRecord.target_date == target_date)
    if status:
        q = q.filter(RecommendationRecord.status == status)
    rows = q.order_by(RecommendationRecord.target_date.desc(), RecommendationRecord.food_item_id.asc()).limit(200).all()
    return [_to_rec_response(r) for r in rows]


def approve_recommendation(
    db: Session,
    admin_user: User,
    rec_id: int,
    payload: ApproveRecommendationRequest,
    ip_address: Optional[str] = None,
) -> RecommendationItemResponse:
    rec = db.query(RecommendationRecord).options(joinedload(RecommendationRecord.food_item)).filter(RecommendationRecord.id == rec_id).first()
    if not rec:
        raise NotFoundException("Recommendation not found.")

    final_qty = payload.approved_quantity if payload.approved_quantity is not None else rec.recommended_quantity
    rec.approved_quantity = final_qty
    rec.status = "modified" if final_qty != rec.recommended_quantity else "approved"
    if payload.actual_prepared_quantity is not None:
        rec.actual_prepared_quantity = payload.actual_prepared_quantity
    rec.reviewed_by = admin_user.id
    rec.reviewed_at = datetime.now(timezone.utc).replace(tzinfo=None)

    log_audit(
        db,
        user_id=admin_user.id,
        action="APPROVE_RECOMMENDATION",
        entity_type="recommendation_record",
        entity_id=str(rec.id),
        details={"status": rec.status, "approved_quantity": float(final_qty)},
        ip_address=ip_address,
    )
    db.commit()
    db.refresh(rec)
    return _to_rec_response(rec)


def reject_recommendation(
    db: Session,
    admin_user: User,
    rec_id: int,
    payload: RejectRecommendationRequest,
    ip_address: Optional[str] = None,
) -> RecommendationItemResponse:
    rec = db.query(RecommendationRecord).options(joinedload(RecommendationRecord.food_item)).filter(RecommendationRecord.id == rec_id).first()
    if not rec:
        raise NotFoundException("Recommendation not found.")

    rec.status = "rejected"
    rec.approved_quantity = Decimal("0.00")
    rec.reviewed_by = admin_user.id
    rec.reviewed_at = datetime.now(timezone.utc).replace(tzinfo=None)
    if payload.reason:
        rec.explanation = f"{rec.explanation} [Rejected: {payload.reason}]"

    log_audit(
        db,
        user_id=admin_user.id,
        action="REJECT_RECOMMENDATION",
        entity_type="recommendation_record",
        entity_id=str(rec.id),
        details={"reason": payload.reason},
        ip_address=ip_address,
    )
    db.commit()
    db.refresh(rec)
    return _to_rec_response(rec)

