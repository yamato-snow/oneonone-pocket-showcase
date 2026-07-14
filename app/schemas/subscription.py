"""
1on1ポケット - Subscription Schemas
"""
from datetime import date, datetime
from uuid import UUID

from pydantic import BaseModel, Field


class SubscriptionBase(BaseModel):
    """サブスクリプションの基本スキーマ"""

    plan: str = Field(
        default="free",
        pattern="^(free|standard|premium)$",
        description="プラン",
    )


class SubscriptionUpdate(BaseModel):
    """サブスクリプション更新用スキーマ"""

    plan: str | None = Field(None, pattern="^(free|standard|premium)$")
    billing_status: str | None = Field(None, pattern="^(active|past_due|canceled)$")


class SubscriptionResponse(SubscriptionBase):
    """サブスクリプションレスポンス用スキーマ"""

    id: UUID
    company_id: UUID
    billing_status: str
    current_period_start: date | None = None
    current_period_end: date | None = None
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}
