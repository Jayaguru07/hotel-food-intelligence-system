from datetime import date, timedelta
from io import BytesIO
from typing import Any, Optional

import openpyxl
from openpyxl.styles import Font, PatternFill
from reportlab.lib import colors
from reportlab.lib.pagesizes import landscape, A4
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle
from sqlalchemy.orm import Session, joinedload

from app.core.exceptions import BadRequestException, ForbiddenException
from app.models.food import FoodItem
from app.models.ml import PredictionRecord
from app.models.record import DailyFoodRecord
from app.models.recommendation import RecommendationRecord
from app.models.system import HotelSettings
from app.models.user import User

REPORT_TYPES = {
    "daily_operational",
    "weekly_consumption",
    "monthly_sales",
    "yearly_performance",
    "food_wastage",
    "food_performance",
    "ml_predictions",
    "preparation_recommendations",
    "staff_data_entry",
}


def build_report_data(
    db: Session,
    current_user: User,
    *,
    report_type: str,
    date_from: Optional[date] = None,
    date_to: Optional[date] = None,
    food_item_id: Optional[int] = None,
    category_id: Optional[int] = None,
    meal_period: Optional[str] = None,
) -> tuple[str, list[str], list[list[Any]]]:
    if report_type not in REPORT_TYPES:
        raise BadRequestException(f"Unsupported report_type '{report_type}'.")

    is_admin = current_user.role.name == "admin"
    if not is_admin and report_type != "staff_data_entry":
        raise ForbiddenException("Staff users may only export their own staff data-entry report.")

    d_to = date_to or date.today()
    d_from = date_from or (d_to - timedelta(days=29))

    if report_type in {"daily_operational", "weekly_consumption", "monthly_sales", "yearly_performance", "food_wastage", "food_performance", "staff_data_entry"}:
        q = (
            db.query(DailyFoodRecord)
            .join(FoodItem, DailyFoodRecord.food_item_id == FoodItem.id)
            .options(joinedload(DailyFoodRecord.food_item), joinedload(DailyFoodRecord.wastage_record))
            .filter(DailyFoodRecord.business_date >= d_from, DailyFoodRecord.business_date <= d_to)
        )
        if not is_admin:
            q = q.filter(DailyFoodRecord.entered_by == current_user.id)
        if food_item_id:
            q = q.filter(DailyFoodRecord.food_item_id == food_item_id)
        if category_id:
            q = q.filter(FoodItem.category_id == category_id)
        if meal_period:
            q = q.filter(DailyFoodRecord.meal_period == meal_period)
        rows = q.order_by(DailyFoodRecord.business_date.desc()).all()

        if report_type == "food_wastage":
            title = f"Food Wastage Report ({d_from} to {d_to})"
            headers = ["Date", "Food Item", "Meal Period", "Prepared", "Leftover", "Discarded", "Wastage %", "Est. Wastage Cost"]
            data = [
                [
                    r.business_date.isoformat(),
                    r.food_item.name if r.food_item else "",
                    r.meal_period,
                    float(r.quantity_prepared),
                    float(r.edible_leftover),
                    float(r.discarded_quantity),
                    float(r.wastage_record.wastage_percentage) if r.wastage_record else 0.0,
                    float(r.wastage_record.estimated_wastage_cost) if r.wastage_record else 0.0,
                ]
                for r in rows
            ]
            return title, headers, data

        if report_type == "food_performance":
            title = f"Food Item Performance Report ({d_from} to {d_to})"
            agg: dict[str, dict[str, float]] = {}
            for r in rows:
                name = f"{r.food_item.name if r.food_item else r.food_item_id} ({r.meal_period})"
                b = agg.setdefault(name, {"prep": 0.0, "sold": 0.0, "disc": 0.0, "rev": 0.0, "cost": 0.0})
                b["prep"] += float(r.quantity_prepared)
                b["sold"] += float(r.quantity_sold)
                b["disc"] += float(r.discarded_quantity)
                b["rev"] += float(r.quantity_sold * r.unit_selling_price)
                b["cost"] += float(r.quantity_prepared * r.unit_cost)
            headers = ["Food Item", "Total Prepared", "Total Sold", "Total Discarded", "Sales Revenue", "Est. Prep Cost", "Est. Gross Contribution"]
            data = [
                [k, round(v["prep"], 2), round(v["sold"], 2), round(v["disc"], 2), round(v["rev"], 2), round(v["cost"], 2), round(v["rev"] - v["cost"], 2)]
                for k, v in sorted(agg.items(), key=lambda x: x[1]["sold"], reverse=True)
            ]
            return title, headers, data

        if report_type == "staff_data_entry":
            uids = {r.entered_by for r in rows}
            umap = {u.id: u.full_name for u in db.query(User).filter(User.id.in_(uids)).all()} if uids else {}
            title = f"Staff Data-Entry Report ({d_from} to {d_to})"
            headers = ["Date", "Staff Member", "Food Item", "Meal Period", "Prepared", "Sold", "Leftover", "Discarded", "Stockout", "Flagged"]
            data = [
                [
                    r.business_date.isoformat(),
                    umap.get(r.entered_by, "Unknown"),
                    r.food_item.name if r.food_item else "",
                    r.meal_period,
                    float(r.quantity_prepared),
                    float(r.quantity_sold),
                    float(r.edible_leftover),
                    float(r.discarded_quantity),
                    "Yes" if r.is_stockout else "No",
                    "Flagged" if r.is_flagged_inconsistent else "OK",
                ]
                for r in rows
            ]
            return title, headers, data

        title = f"{report_type.replace('_', ' ').title()} ({d_from} to {d_to})"
        headers = ["Date", "Food Item", "Meal Period", "Prepared", "Sold", "Leftover", "Discarded", "Stockout", "Sales Revenue", "Est. Gross Contribution"]
        data = [
            [
                r.business_date.isoformat(),
                r.food_item.name if r.food_item else "",
                r.meal_period,
                float(r.quantity_prepared),
                float(r.quantity_sold),
                float(r.edible_leftover),
                float(r.discarded_quantity),
                "Yes" if r.is_stockout else "No",
                round(float(r.quantity_sold * r.unit_selling_price), 2),
                round(float(r.quantity_sold * r.unit_selling_price - r.quantity_prepared * r.unit_cost), 2),
            ]
            for r in rows
        ]
        return title, headers, data

    if report_type == "ml_predictions":
        q = db.query(PredictionRecord).options(joinedload(PredictionRecord.food_item), joinedload(PredictionRecord.model_version))
        if date_from:
            q = q.filter(PredictionRecord.target_date >= date_from)
        if date_to:
            q = q.filter(PredictionRecord.target_date <= date_to)
        if food_item_id:
            q = q.filter(PredictionRecord.food_item_id == food_item_id)
        rows = q.order_by(PredictionRecord.target_date.asc()).all()
        title = "ML Demand Prediction Report"
        headers = ["Target Date", "Food Item", "Meal Period", "Predicted Demand", "Interval", "Confidence", "Mode", "Model Version"]
        data = [
            [
                r.target_date.isoformat(),
                r.food_item.name if r.food_item else "",
                r.meal_period,
                float(r.predicted_demand),
                f"{r.prediction_lower} – {r.prediction_upper}",
                r.confidence_level,
                r.prediction_mode,
                r.model_version.version if r.model_version else "cold-start",
            ]
            for r in rows
        ]
        return title, headers, data

    # preparation_recommendations
    q = db.query(RecommendationRecord).options(joinedload(RecommendationRecord.food_item))
    if date_from:
        q = q.filter(RecommendationRecord.target_date >= date_from)
    if date_to:
        q = q.filter(RecommendationRecord.target_date <= date_to)
    if food_item_id:
        q = q.filter(RecommendationRecord.food_item_id == food_item_id)
    rows = q.order_by(RecommendationRecord.target_date.desc()).all()
    title = "Preparation Recommendation Report"
    headers = ["Target Date", "Food Item", "Meal Period", "Predicted Demand", "Safety Buffer", "Recommended Qty", "Approved Qty", "Actual Prepared", "Status"]
    data = [
        [
            r.target_date.isoformat(),
            r.food_item.name if r.food_item else "",
            r.meal_period,
            float(r.predicted_demand),
            float(r.safety_buffer),
            float(r.recommended_quantity),
            float(r.approved_quantity) if r.approved_quantity is not None else "",
            float(r.actual_prepared_quantity) if r.actual_prepared_quantity is not None else "",
            r.status,
        ]
        for r in rows
    ]
    return title, headers, data


def export_report_excel(title: str, headers: list[str], rows: list[list[Any]]) -> BytesIO:
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "Report"
    ws.append([title])
    ws["A1"].font = Font(bold=True, size=13)
    ws.append([])
    ws.append(headers)
    header_fill = PatternFill(start_color="1E293B", end_color="1E293B", fill_type="solid")
    for idx in range(1, len(headers) + 1):
        cell = ws.cell(row=3, column=idx)
        cell.fill = header_fill
        cell.font = Font(color="FFFFFF", bold=True)
        ws.column_dimensions[openpyxl.utils.get_column_letter(idx)].width = 18
    for r in rows:
        ws.append(r)

    buf = BytesIO()
    wb.save(buf)
    buf.seek(0)
    return buf


def export_report_pdf(db: Session, title: str, headers: list[str], rows: list[list[Any]]) -> BytesIO:
    settings_row = db.query(HotelSettings).first()
    hotel_name = settings_row.hotel_name if settings_row else "Hotel Food Intelligence"

    buf = BytesIO()
    doc = SimpleDocTemplate(buf, pagesize=landscape(A4), leftMargin=24, rightMargin=24, topMargin=28, bottomMargin=24)
    styles = getSampleStyleSheet()
    elements = [
        Paragraph(f"<b>{hotel_name}</b>", styles["Heading2"]),
        Paragraph(title, styles["Heading3"]),
        Spacer(1, 10),
    ]

    table_data = [headers] + (rows[:250] if rows else [["No records found for selected filters."] + [""] * (len(headers) - 1)])
    t = Table(table_data, repeatRows=1)
    t.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#1e293b")),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                ("FONTSIZE", (0, 0), (-1, -1), 8),
                ("GRID", (0, 0), (-1, -1), 0.3, colors.HexColor("#cbd5e1")),
                ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#f8fafc")]),
                ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                ("LEFTPADDING", (0, 0), (-1, -1), 5),
                ("RIGHTPADDING", (0, 0), (-1, -1), 5),
                ("TOPPADDING", (0, 0), (-1, -1), 4),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
            ]
        )
    )
    elements.append(t)
    doc.build(elements)
    buf.seek(0)
    return buf

