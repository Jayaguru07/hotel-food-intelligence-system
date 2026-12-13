from datetime import datetime
from typing import List, Optional
from pydantic import BaseModel, EmailStr, Field


class StaffCreateRequest(BaseModel):
    username: str = Field(..., min_length=3, max_length=64, pattern=r"^[a-zA-Z0-9_.-]+$")
    email: EmailStr
    full_name: str = Field(..., min_length=2, max_length=120)
    password: str = Field(..., min_length=8, max_length=128)
    can_import_excel: bool = False
    can_edit_own_records: bool = True


class StaffUpdateRequest(BaseModel):
    email: Optional[EmailStr] = None
    full_name: Optional[str] = Field(default=None, min_length=2, max_length=120)
    password: Optional[str] = Field(default=None, min_length=8, max_length=128)
    can_import_excel: Optional[bool] = None
    can_edit_own_records: Optional[bool] = None


class StaffStatusRequest(BaseModel):
    is_active: bool


class StaffResponse(BaseModel):
    id: int
    username: str
    email: str
    full_name: str
    role: str
    is_active: bool
    can_import_excel: bool
    can_edit_own_records: bool
    last_login_at: Optional[datetime] = None
    created_at: datetime


class PaginatedStaffResponse(BaseModel):
    items: List[StaffResponse]
    total: int
    page: int
    page_size: int

