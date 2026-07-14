"""
1on1ポケット - Boss Schemas
"""
from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, EmailStr, Field


class BossBase(BaseModel):
    """社長の基本スキーマ"""

    name: str = Field(..., min_length=1, max_length=255, description="社長名")
    email: EmailStr = Field(..., description="メールアドレス")


class BossCreate(BossBase):
    """社長作成用スキーマ"""

    password: str = Field(..., min_length=8, description="パスワード（8文字以上）")


class BossUpdate(BaseModel):
    """社長更新用スキーマ"""

    name: str | None = Field(None, min_length=1, max_length=255)
    notify_type: str | None = Field(None, pattern="^(email|line)$")
    notify_target: str | None = None


class BossResponse(BossBase):
    """社長レスポンス用スキーマ"""

    id: UUID
    company_id: UUID
    notify_type: str
    notify_target: str | None = None
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}
