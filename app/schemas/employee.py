"""
1on1ポケット - Employee Schemas
"""
from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, EmailStr, Field


class EmployeeBase(BaseModel):
    """社員の基本スキーマ"""

    name: str = Field(..., min_length=1, max_length=255, description="社員名")
    email: EmailStr = Field(..., description="メールアドレス")


class EmployeeCreate(EmployeeBase):
    """社員作成用スキーマ"""

    pass


class EmployeeUpdate(BaseModel):
    """社員更新用スキーマ"""

    name: str | None = Field(None, min_length=1, max_length=255)
    email: EmailStr | None = None
    status: str | None = Field(None, pattern="^(invited|active|inactive)$")


class EmployeeResponse(EmployeeBase):
    """社員レスポンス用スキーマ"""

    id: UUID
    company_id: UUID
    status: str
    invited_at: datetime | None = None
    joined_at: datetime | None = None
    created_at: datetime
    updated_at: datetime
    latest_condition: "ConditionBrief | None" = None
    password_reset_link: str | None = None

    model_config = {"from_attributes": True}


class ConditionBrief(BaseModel):
    """コンディション簡易スキーマ（社員一覧用）"""

    level: int
    level_label: str
    week_of: datetime
    comment: str | None = None


class EmployeeListResponse(BaseModel):
    """社員一覧レスポンス用スキーマ"""

    employees: list[EmployeeResponse]
    total: int


# Forward referenceの解決
EmployeeResponse.model_rebuild()
