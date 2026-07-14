"""
1on1ポケット - OneOnOne Schemas
"""
from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, Field


class OneOnOneBase(BaseModel):
    """1on1の基本スキーマ"""

    memo: str | None = Field(None, description="1on1メモ")


class OneOnOneCreate(OneOnOneBase):
    """1on1作成用スキーマ"""

    employee_id: UUID


class OneOnOneUpdate(BaseModel):
    """1on1更新用スキーマ"""

    memo: str | None = None
    ai_questions: str | None = None
    conducted_at: datetime | None = None


class OneOnOneResponse(OneOnOneBase):
    """1on1レスポンス用スキーマ"""

    id: UUID
    boss_id: UUID
    employee_id: UUID
    ai_questions: str | None = None
    conducted_at: datetime | None = None
    created_at: datetime
    updated_at: datetime
    employee_name: str | None = None

    model_config = {"from_attributes": True}


class OneOnOneListResponse(BaseModel):
    """1on1一覧レスポンス用スキーマ"""

    one_on_ones: list[OneOnOneResponse]
    total: int


class AIQuestionRequest(BaseModel):
    """AI質問提案リクエスト"""

    employee_id: UUID
    condition_level: int | None = None
    condition_comment: str | None = None


class AIQuestionResponse(BaseModel):
    """AI質問提案レスポンス"""

    questions: list[str]
    context: str | None = None
