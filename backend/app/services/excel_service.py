from datetime import date, datetime, time
from decimal import Decimal, InvalidOperation
from io import BytesIO
from typing import Any, Optional

import openpyxl
from openpyxl.styles import Font, PatternFill
from sqlalchemy import func
from sqlalchemy.orm import Session, joinedload

from app.core.exceptions import BadRequestException, NotFoundException
from app.models.excel_import import ExcelImportHistory
from app.models.food import FoodItem, MEAL_PERIODS
from app.models.record import DailyFoodRecord
from app.models.user import User
from app.schemas.excel import ExcelImportHistoryItem, ExcelPreviewResponse, ExcelRowError
from app.schemas.record import DailyRecordCreate
from app.services.audit_service import log_audit
from app.services.record_service import create_daily_record

TEMPLATE_COLUMNS = [
    "business_date",
    "food_item_id",
    "food_name",
    "meal_period",
    "quantity_prepared",
    "quantity_sold",
    "edible_leftover",
    "discarded_quantity",
    "usable_opening_stock",
    "is_stockout",
    "stockout_time",
    "wastage_reason",
    "notes",
]


def build_template_workbook(db: Session) -> BytesIO:
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "Daily_Records_Template"

    header_fill = PatternFill(start_color="1E293B", end_color="1E293B", fill_type="solid")
    header_font = Font(color="FFFFFF", bold=True)

    for idx, col in enumerate(TEMPLATE_COLUMNS, start=1):
        cell = ws.cell(row=1, column=idx, value=col)
        cell.fill = header_fill
        cell.font = header_font
        ws.column_dimensions[openpyxl.utils.get_column_letter(idx)].width = 20

    foods = db.query(FoodItem).filter(FoodItem.deleted_at.is_(None), FoodItem.is_active == True).order_by(FoodItem.id).all()
    if foods:
        sample = foods[0]
        ws.append([
            date.today().isoformat(),
            sample.id,
            sample.name,
            sample.meal_period,
            100,
            90,
            6,
            4,
            0,
            "FALSE",
            "",
            "overproduction",
            "Sample operational row",
        ])

    ref = wb.create_sheet(title="Menu_Reference")
    ref.append(["food_item_id", "food_name", "meal_period", "serving_unit"])
    for f in foods:
        ref.append([f.id, f.name, f.meal_period, f.serving_unit])

    buf = BytesIO()
    wb.save(buf)
    buf.seek(0)
    return buf


def _parse_date(val: Any) -> date:
    if isinstance(val, datetime):
        return val.date()
    if isinstance(val, date):
        return val
    if isinstance(val, str):
        return date.fromisoformat(val.strip())
    raise ValueError("Invalid date format (expected YYYY-MM-DD)")


def _parse_decimal(val: Any, field: str, default: Optional[Decimal] = None) -> Decimal:
    if val is None or (isinstance(val, str) and val.strip() == ""):
        if default is not None:
            return default
        raise ValueError(f"Missing required numeric field '{field}'")
    try:
        dec = Decimal(str(val).strip())
    except InvalidOperation as exc:
        raise ValueError(f"Invalid number for '{field}': {val}") from exc
    if dec < Decimal("0"):
        raise ValueError(f"'{field}' cannot be negative")
    return dec.quantize(Decimal("0.01"))


def _parse_bool(val: Any) -> bool:
    if isinstance(val, bool):
        return val
    if val is None:
        return False
    s = str(val).strip().lower()
    if s in ("1", "true", "yes", "y"):
        return True
    if s in ("0", "false", "no", "n", ""):
        return False
    raise ValueError(f"Invalid boolean value: {val}")


def _parse_time(val: Any) -> Optional[time]:
    if val is None or (isinstance(val, str) and val.strip() == ""):
        return None
    if isinstance(val, time):
        return val
    if isinstance(val, datetime):
        return val.time()
    s = str(val).strip()
    for fmt in ("%H:%M:%S", "%H:%M"):
        try:
            return datetime.strptime(s, fmt).time()
        except ValueError:
            continue
    raise ValueError(f"Invalid time format (expected HH:MM): {val}")


def process_excel_upload(
    db: Session,
    current_user: User,
    filename: str,
    file_bytes: bytes,
    *,
    dry_run: bool = True,
    ip_address: Optional[str] = None,
) -> ExcelPreviewResponse:
    if not filename.lower().endswith(".xlsx"):
        raise BadRequestException("Only .xlsx files are supported.")

    try:
        wb = openpyxl.load_workbook(BytesIO(file_bytes), data_only=True)
    except Exception as exc:
        raise BadRequestException(f"Unable to read Excel workbook: {exc}") from exc

    ws = wb.active
    rows = list(ws.iter_rows(values_only=True))
    if not rows:
        raise BadRequestException("Uploaded Excel file is empty.")

    headers = [str(h).strip() if h is not None else "" for h in rows[0]]
    required_cols = {"business_date", "quantity_prepared", "quantity_sold"}
    missing_cols = required_cols - set(headers)
    if missing_cols:
        raise BadRequestException(f"Missing required columns: {', '.join(sorted(missing_cols))}")
    if "food_item_id" not in headers and "food_name" not in headers:
        raise BadRequestException("Excel must include either 'food_item_id' or 'food_name' column.")

    col_idx = {name: i for i, name in enumerate(headers)}
    foods = db.query(FoodItem).filter(FoodItem.deleted_at.is_(None)).all()
    foods_by_id = {f.id: f for f in foods}
    foods_by_name_meal = {(f.name.lower(), f.meal_period): f for f in foods}
    foods_by_name = {}
    for f in foods:
        foods_by_name.setdefault(f.name.lower(), []).append(f)

    existing_keys = {
        (r[0], r[1], r[2])
        for r in db.query(DailyFoodRecord.business_date, DailyFoodRecord.food_item_id, DailyFoodRecord.meal_period).all()
    }
    seen_in_file: set[tuple[date, int, str]] = set()

    valid_payloads: list[DailyRecordCreate] = []
    preview_rows: list[dict[str, Any]] = []
    errors: list[ExcelRowError] = []

    data_rows = rows[1:]
    for row_num, raw_row in enumerate(data_rows, start=2):
        if all(cell is None or str(cell).strip() == "" for cell in raw_row):
            continue

        row_dict = {headers[i]: (raw_row[i] if i < len(raw_row) else None) for i in range(len(headers)) if headers[i]}
        try:
            b_date = _parse_date(row_dict.get("business_date"))

            food = None
            raw_fid = row_dict.get("food_item_id")
            if raw_fid is not None and str(raw_fid).strip() != "":
                fid = int(raw_fid)
                food = foods_by_id.get(fid)
            else:
                fname = str(row_dict.get("food_name") or "").strip().lower()
                m_period = str(row_dict.get("meal_period") or "").strip().lower()
                if m_period and (fname, m_period) in foods_by_name_meal:
                    food = foods_by_name_meal[(fname, m_period)]
                elif fname in foods_by_name and len(foods_by_name[fname]) == 1:
                    food = foods_by_name[fname][0]

            if not food:
                raise ValueError("Food item could not be matched by food_item_id or food_name/meal_period.")

            meal_period = str(row_dict.get("meal_period") or food.meal_period).strip().lower()
            if meal_period not in MEAL_PERIODS:
                raise ValueError(f"Invalid meal_period '{meal_period}'. Allowed: {', '.join(MEAL_PERIODS)}")

            key = (b_date, food.id, meal_period)
            if key in seen_in_file:
                raise ValueError(f"Duplicate row in file for {food.name} ({meal_period}) on {b_date}.")
            if key in existing_keys:
                raise ValueError(f"Record already exists in database for {food.name} ({meal_period}) on {b_date}.")

            qty_prepared = _parse_decimal(row_dict.get("quantity_prepared"), "quantity_prepared")
            qty_sold = _parse_decimal(row_dict.get("quantity_sold"), "quantity_sold")
            edible_leftover = _parse_decimal(row_dict.get("edible_leftover"), "edible_leftover", Decimal("0.00"))
            discarded = _parse_decimal(row_dict.get("discarded_quantity"), "discarded_quantity", Decimal("0.00"))
            opening_stock = _parse_decimal(row_dict.get("usable_opening_stock"), "usable_opening_stock", Decimal("0.00"))
            is_stockout = _parse_bool(row_dict.get("is_stockout"))
            stockout_time = _parse_time(row_dict.get("stockout_time"))
            wastage_reason = str(row_dict.get("wastage_reason") or "overproduction").strip() or "overproduction"
            notes = str(row_dict.get("notes") or "").strip() or None

            payload = DailyRecordCreate(
                business_date=b_date,
                food_item_id=food.id,
                meal_period=meal_period,
                quantity_prepared=qty_prepared,
                quantity_sold=qty_sold,
                edible_leftover=edible_leftover,
                discarded_quantity=discarded,
                usable_opening_stock=opening_stock,
                is_stockout=is_stockout,
                stockout_time=stockout_time,
                wastage_reason=wastage_reason,
                notes=notes,
            )
            seen_in_file.add(key)
            valid_payloads.append(payload)
            preview_rows.append({
                "row_number": row_num,
                "business_date": b_date.isoformat(),
                "food_item_id": food.id,
                "food_name": food.name,
                "meal_period": meal_period,
                "quantity_prepared": float(qty_prepared),
                "quantity_sold": float(qty_sold),
                "edible_leftover": float(edible_leftover),
                "discarded_quantity": float(discarded),
                "is_stockout": is_stockout,
            })
        except Exception as exc:
            serializable_raw = {k: (v.isoformat() if isinstance(v, (date, datetime, time)) else v) for k, v in row_dict.items()}
            errors.append(ExcelRowError(row_number=row_num, error=str(exc), raw_data=serializable_raw))

    total_rows = len(valid_payloads) + len(errors)
    if total_rows == 0:
        raise BadRequestException("No data rows found in the Excel file.")

    status = "previewed"
    if not dry_run:
        if errors:
            status = "failed"
        else:
            status = "committed"

    history = ExcelImportHistory(
        filename=filename,
        uploaded_by=current_user.id,
        total_rows=total_rows,
        valid_rows=len(valid_payloads),
        rejected_rows=len(errors),
        status=status,
        error_summary_json=[e.model_dump() for e in errors] if errors else None,
    )
    db.add(history)
    db.flush()

    if not dry_run and not errors:
        try:
            for payload in valid_payloads:
                create_daily_record(db, current_user, payload, import_id=history.id, auto_commit=False)
            log_audit(
                db,
                user_id=current_user.id,
                action="EXCEL_IMPORT_COMMIT",
                entity_type="excel_import_history",
                entity_id=str(history.id),
                details={"filename": filename, "rows_imported": len(valid_payloads)},
                ip_address=ip_address,
            )
            db.commit()
        except Exception as exc:
            db.rollback()
            raise BadRequestException(f"Transaction rolled back due to import error: {exc}") from exc
    else:
        db.commit()

    return ExcelPreviewResponse(
        import_id=history.id,
        filename=filename,
        status=status,
        total_rows=total_rows,
        valid_rows=len(valid_payloads),
        rejected_rows=len(errors),
        preview_rows=preview_rows[:100],
        errors=errors,
    )


def list_import_history(db: Session) -> list[ExcelImportHistoryItem]:
    rows = db.query(ExcelImportHistory).order_by(ExcelImportHistory.created_at.desc(), ExcelImportHistory.id.desc()).limit(50).all()
    uids = {r.uploaded_by for r in rows}
    umap = {u.id: u.full_name for u in db.query(User).filter(User.id.in_(uids)).all()} if uids else {}
    return [
        ExcelImportHistoryItem(
            id=r.id,
            filename=r.filename,
            uploaded_by=r.uploaded_by,
            uploaded_by_name=umap.get(r.uploaded_by, "Unknown"),
            total_rows=r.total_rows,
            valid_rows=r.valid_rows,
            rejected_rows=r.rejected_rows,
            status=r.status,
            created_at=r.created_at,
        )
        for r in rows
    ]


def export_rejected_rows_workbook(db: Session, import_id: int) -> BytesIO:
    hist = db.query(ExcelImportHistory).filter(ExcelImportHistory.id == import_id).first()
    if not hist:
        raise NotFoundException("Import record not found.")

    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "Rejected_Rows"
    ws.append(["row_number", "error_explanation", "raw_data_json"])
    for err in hist.error_summary_json or []:
        ws.append([err.get("row_number"), err.get("error"), str(err.get("raw_data"))])

    buf = BytesIO()
    wb.save(buf)
    buf.seek(0)
    return buf


def export_records_workbook(
    db: Session,
    *,
    is_admin: bool,
    date_from: Optional[date] = None,
    date_to: Optional[date] = None,
    food_item_id: Optional[int] = None,
    meal_period: Optional[str] = None,
) -> BytesIO:
    query = db.query(DailyFoodRecord).options(joinedload(DailyFoodRecord.food_item), joinedload(DailyFoodRecord.wastage_record))
    if date_from:
        query = query.filter(DailyFoodRecord.business_date >= date_from)
    if date_to:
        query = query.filter(DailyFoodRecord.business_date <= date_to)
    if food_item_id:
        query = query.filter(DailyFoodRecord.food_item_id == food_item_id)
    if meal_period:
        query = query.filter(DailyFoodRecord.meal_period == meal_period)

    rows = query.order_by(DailyFoodRecord.business_date.desc()).all()

    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "Operational_Records"
    headers = [
        "business_date",
        "food_item_id",
        "food_name",
        "meal_period",
        "quantity_prepared",
        "quantity_sold",
        "edible_leftover",
        "discarded_quantity",
        "is_stockout",
        "wastage_pct",
    ]
    if is_admin:
        headers.extend(["sales_revenue", "estimated_prep_cost", "estimated_wastage_cost"])
    ws.append(headers)

    for r in rows:
        w_pct = float(r.wastage_record.wastage_percentage) if r.wastage_record else 0.0
        row_vals = [
            r.business_date.isoformat(),
            r.food_item_id,
            r.food_item.name if r.food_item else "",
            r.meal_period,
            float(r.quantity_prepared),
            float(r.quantity_sold),
            float(r.edible_leftover),
            float(r.discarded_quantity),
            "YES" if r.is_stockout else "NO",
            w_pct,
        ]
        if is_admin:
            rev = float(r.quantity_sold * r.unit_selling_price)
            prep_cost = float(r.quantity_prepared * r.unit_cost)
            w_cost = float(r.discarded_quantity * r.unit_cost)
            row_vals.extend([round(rev, 2), round(prep_cost, 2), round(w_cost, 2)])
        ws.append(row_vals)

    buf = BytesIO()
    wb.save(buf)
    buf.seek(0)
    return buf

