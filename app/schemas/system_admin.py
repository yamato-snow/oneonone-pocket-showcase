"""
1on1ポケット - SystemAdmin Schemas
"""
from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, EmailStr, Field


class SystemAdminBase(BaseModel):
    """統合管理者の基本スキーマ"""

    name: str = Field(..., min_length=1, max_length=255, description="管理者名")
    email: EmailStr = Field(..., description="メールアドレス")


class SystemAdminCreate(SystemAdminBase):
    """統合管理者作成用スキーマ"""

    password: str = Field(..., min_length=8, description="パスワード（8文字以上）")


class SystemAdminResponse(SystemAdminBase):
    """統合管理者レスポンス用スキーマ"""

    id: UUID
    is_active: bool
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}


class SystemStatsResponse(BaseModel):
    """システム統計レスポンス用スキーマ"""

    total_companies: int
    active_companies: int
    total_bosses: int
    total_employees: int
