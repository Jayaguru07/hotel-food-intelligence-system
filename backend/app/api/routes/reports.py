from datetime import date
from typing import Literal, Optional
from fastapi import APIRouter, Depends, Query
from fastapi.responses import StreamingResponse
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.database.session import get_db
from app.models.user import User
from app.services import report_service

router = APIRouter(prefix="/reports", tags=["Reports"])


@router.get("/preview")
def preview_report(
    report_type: str = Query(...),
    date_from: Optional[date] = Query(None),
    date_to: Optional[date] = Query(None),
    food_item_id: Optional[int] = Query(None),
    category_id: Optional[int] = Query(None),
    meal_period: Optional[str] = Query(None),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    title, headers, rows = report_service.build_report_data(
        db,
        current_user,
        report_type=report_type,
        date_from=date_from,
        date_to=date_to,
        food_item_id=food_item_id,
        category_id=category_id,
        meal_period=meal_period,
    )
    return {"title": title, "headers": headers, "rows": rows[:100], "total_rows": len(rows)}


@router.get("/export")
def export_report(
    report_type: str = Query(...),
    format: Literal["excel", "pdf"] = Query("excel"),
    date_from: Optional[date] = Query(None),
    date_to: Optional[date] = Query(None),
    food_item_id: Optional[int] = Query(None),
    category_id: Optional[int] = Query(None),
    meal_period: Optional[str] = Query(None),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    title, headers, rows = report_service.build_report_data(
        db,
        current_user,
        report_type=report_type,
        date_from=date_from,
        date_to=date_to,
        food_item_id=food_item_id,
        category_id=category_id,
        meal_period=meal_period,
    )
    if format == "excel":
        buf = report_service.export_report_excel(title, headers, rows)
        return StreamingResponse(
            buf,
            media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            headers={"Content-Disposition": f"attachment; filename={report_type}.xlsx"},
        )
    buf = report_service.export_report_pdf(db, title, headers, rows)
    return StreamingResponse(
        buf,
        media_type="application/pdf",
        headers={"Content-Disposition": f"attachment; filename={report_type}.pdf"},
    )

