from datetime import date
from typing import List, Optional
from fastapi import APIRouter, Depends, File, Query, Request, UploadFile
from fastapi.responses import StreamingResponse
from sqlalchemy.orm import Session

from app.api.deps import get_current_user, require_excel_import_permission
from app.database.session import get_db
from app.models.user import User
from app.schemas.excel import ExcelImportHistoryItem, ExcelPreviewResponse
from app.services import excel_service

router = APIRouter(tags=["Excel Import & Export"])


@router.get("/import/template")
def download_template(
    _: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    buf = excel_service.build_template_workbook(db)
    return StreamingResponse(
        buf,
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={"Content-Disposition": "attachment; filename=hotel_daily_records_template.xlsx"},
    )


@router.post("/import/excel", response_model=ExcelPreviewResponse)
async def upload_excel(
    request: Request,
    dry_run: bool = Query(True),
    file: UploadFile = File(...),
    current_user: User = Depends(require_excel_import_permission),
    db: Session = Depends(get_db),
):
    content = await file.read()
    ip = request.client.host if request.client else None
    return excel_service.process_excel_upload(
        db,
        current_user,
        file.filename or "upload.xlsx",
        content,
        dry_run=dry_run,
        ip_address=ip,
    )


@router.get("/import/history", response_model=List[ExcelImportHistoryItem])
def get_import_history(
    _: User = Depends(require_excel_import_permission),
    db: Session = Depends(get_db),
):
    return excel_service.list_import_history(db)


@router.get("/import/history/{import_id}/rejected")
def download_rejected_rows(
    import_id: int,
    _: User = Depends(require_excel_import_permission),
    db: Session = Depends(get_db),
):
    buf = excel_service.export_rejected_rows_workbook(db, import_id)
    return StreamingResponse(
        buf,
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={"Content-Disposition": f"attachment; filename=rejected_rows_import_{import_id}.xlsx"},
    )


@router.get("/export/excel")
def export_excel_records(
    date_from: Optional[date] = Query(None),
    date_to: Optional[date] = Query(None),
    food_item_id: Optional[int] = Query(None),
    meal_period: Optional[str] = Query(None),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    buf = excel_service.export_records_workbook(
        db,
        is_admin=(current_user.role.name == "admin"),
        date_from=date_from,
        date_to=date_to,
        food_item_id=food_item_id,
        meal_period=meal_period,
    )
    return StreamingResponse(
        buf,
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={"Content-Disposition": "attachment; filename=hotel_operational_records.xlsx"},
    )

