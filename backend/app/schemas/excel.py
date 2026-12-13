from datetime import datetime
from typing import Any, List, Optional
from pydantic import BaseModel


class ExcelRowError(BaseModel):
    row_number: int
    error: str
    raw_data: dict[str, Any]


class ExcelPreviewResponse(BaseModel):
    import_id: int
    filename: str
    status: str
    total_rows: int
    valid_rows: int
    rejected_rows: int
    preview_rows: List[dict[str, Any]]
    errors: List[ExcelRowError]


class ExcelImportHistoryItem(BaseModel):
    id: int
    filename: str
    uploaded_by: int
    uploaded_by_name: str
    total_rows: int
    valid_rows: int
    rejected_rows: int
    status: str
    created_at: datetime

