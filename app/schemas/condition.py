"""
1on1ポケット - Condition Schemas
"""
from datetime import date, datetime
from uuid import UUID

from pydantic import BaseModel, Field


class ConditionBase(BaseModel):
    """コンディションの基本スキーマ"""

    level: int = Field(..., ge=1, le=3, description="1=不調, 2=普通, 3=好調")
    comment: str | None = Field(None, max_length=100, description="一言コメント")


class ConditionCreate(ConditionBase):
    """コンディション作成用スキーマ"""

    pass


class ConditionResponse(ConditionBase):
    """コンディションレスポンス用スキーマ"""

    id: UUID
    employee_id: UUID
    week_of: date
    level_label: str
    created_at: datetime

    model_config = {"from_attributes": True}


class ConditionListResponse(BaseModel):
    """コンディション一覧レスポンス用スキーマ"""

    conditions: list[ConditionResponse]
    total: int


class ConditionSummary(BaseModel):
    """コンディションサマリー（ダッシュボード用）"""

    total_employees: int
    responded_count: int
    response_rate: float
    good_count: int  # 好調
    normal_count: int  # 普通
    bad_count: int  # 不調


class EmployeeCondition(BaseModel):
    """社員別コンディション（ダッシュボード用）"""

    employee_id: UUID
    employee_name: str
    level: int | None = None
    level_label: str = "未回答"
    comment: str | None = None
    week_of: date | None = None
