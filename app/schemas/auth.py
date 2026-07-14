"""
1on1ポケット - Auth Schemas
"""
from uuid import UUID

from pydantic import BaseModel, EmailStr, Field


class LoginRequest(BaseModel):
    """ログインリクエスト"""

    email: EmailStr
    password: str = Field(..., min_length=1)


class TokenResponse(BaseModel):
    """トークンレスポンス"""

    access_token: str
    token_type: str = "bearer"
    expires_in: int


class CurrentUser(BaseModel):
    """現在のユーザー情報"""

    id: UUID
    email: str
    name: str
    role: str  # system_admin, boss, employee
    company_id: UUID | None = None
    firebase_uid: str


class PasswordResetRequest(BaseModel):
    """パスワードリセットリクエスト"""

    email: EmailStr


class PasswordResetConfirm(BaseModel):
    """パスワードリセット確認"""

    token: str
    new_password: str = Field(..., min_length=8)
