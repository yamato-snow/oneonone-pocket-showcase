"""
1on1ポケット - Company Schemas
"""
from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, Field


class CompanyBase(BaseModel):
    """会社の基本スキーマ"""

    name: str = Field(..., min_length=1, max_length=255, description="会社名")


class CompanyCreate(CompanyBase):
    """会社作成用スキーマ"""

    boss_email: str = Field(..., description="社長のメールアドレス")
    boss_name: str = Field(..., min_length=1, max_length=255, description="社長の名前")


class CompanyUpdate(BaseModel):
    """会社更新用スキーマ"""

    name: str | None = Field(None, min_length=1, max_length=255)
    status: str | None = Field(None, pattern="^(active|suspended|deleted)$")


class CompanyResponse(CompanyBase):
    """会社レスポンス用スキーマ"""

    id: UUID
    status: str
    created_at: datetime
    updated_at: datetime
    employee_count: int = 0
    boss_count: int = 0

    model_config = {"from_attributes": True}


class CompanyListResponse(BaseModel):
    """会社一覧レスポンス用スキーマ"""

    companies: list[CompanyResponse]
    total: int
