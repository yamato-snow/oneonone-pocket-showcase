"""
1on1ポケット - Settings Schemas
通知設定などのスキーマ
"""
from typing import Literal

from pydantic import BaseModel, EmailStr, Field


class NotificationSettingsResponse(BaseModel):
    """通知設定レスポンス"""

    notify_type: Literal["email", "line"] = Field(
        ...,
        description="通知タイプ（email または line）",
    )
    notify_target: str | None = Field(
        None,
        description="通知先（LINE user ID またはメールアドレス）",
    )
    email: str = Field(
        ...,
        description="登録メールアドレス（フォールバック用）",
    )
    line_configured: bool = Field(
        ...,
        description="LINE通知が利用可能か",
    )
    email_configured: bool = Field(
        ...,
        description="メール通知が利用可能か",
    )


class NotificationSettingsUpdate(BaseModel):
    """通知設定更新"""

    notify_type: Literal["email", "line"] = Field(
        ...,
        description="通知タイプ（email または line）",
    )
    notify_target: str | None = Field(
        None,
        description="通知先（LINE user ID またはメールアドレス）",
        max_length=255,
    )


class TestNotificationRequest(BaseModel):
    """テスト通知リクエスト"""

    type: Literal["email", "line"] = Field(
        ...,
        description="テストする通知タイプ",
    )


class TestNotificationResponse(BaseModel):
    """テスト通知レスポンス"""

    success: bool
    message: str
