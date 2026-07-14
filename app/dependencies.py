"""
1on1ポケット - Dependencies
Firebase Authentication & Database Dependencies
"""
import logging
from typing import Annotated

from fastapi import Cookie, Depends, HTTPException, Request, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from firebase_admin import auth
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import settings
from app.core.database import get_db

logger = logging.getLogger(__name__)


def _check_dev_master_key_header(request: Request) -> dict | None:
    """開発用マスターキーをチェック（dependencies用）- ヘッダーまたはCookie"""
    if not settings.is_dev_mode:
        return None

    # 1. ヘッダーからチェック
    master_key = request.headers.get("X-Dev-Master-Key")
    if master_key and master_key == settings.DEV_MASTER_KEY:
        email = request.headers.get("X-Dev-User-Email", settings.DEV_USER_EMAIL)
        role = request.headers.get("X-Dev-User-Role", settings.DEV_USER_ROLE)
        logger.warning(f"DEV MODE (header): Bypassing Firebase auth for {email} ({role})")
        return {
            "uid": f"dev-{role}-uid",
            "email": email,
            "name": f"Dev {role.title()}",
            "role": role,
        }

    # 2. Cookieからチェック
    import json
    dev_auth_cookie = request.cookies.get("dev_auth")
    if dev_auth_cookie:
        try:
            cookie_data = json.loads(dev_auth_cookie)
            if cookie_data.get("master_key") == settings.DEV_MASTER_KEY:
                email = cookie_data.get("email", settings.DEV_USER_EMAIL)
                role = cookie_data.get("role", settings.DEV_USER_ROLE)
                logger.warning(f"DEV MODE (cookie): Bypassing Firebase auth for {email} ({role})")
                return {
                    "uid": f"dev-{role}-uid",
                    "email": email,
                    "name": f"Dev {role.title()}",
                    "role": role,
                }
        except (json.JSONDecodeError, TypeError):
            pass

    return None

# ==============================================================================
# Security Schemes
# ==============================================================================
bearer_scheme = HTTPBearer(auto_error=False)


# ==============================================================================
# User Model (Firebase Token Info)
# ==============================================================================
class CurrentUser:
    """認証済みユーザー情報（Firebase Token）"""

    def __init__(
        self,
        uid: str,
        email: str | None = None,
        name: str | None = None,
        picture: str | None = None,
        email_verified: bool = False,
        role: str | None = None,
    ):
        self.uid = uid
        self.email = email
        self.name = name
        self.picture = picture
        self.email_verified = email_verified
        self.role = role

    def __repr__(self):
        return f"CurrentUser(uid={self.uid}, email={self.email}, role={self.role})"


# ==============================================================================
# Database Session Dependency
# ==============================================================================
DBSession = Annotated[AsyncSession, Depends(get_db)]


# ==============================================================================
# Authentication Dependencies
# ==============================================================================
async def get_current_user(
    request: Request,
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer_scheme),
    db: AsyncSession = Depends(get_db),
) -> CurrentUser:
    """
    Firebase IDトークンを検証して現在のユーザーを取得

    認証ソース:
    1. 開発用マスターキー（Cookie/ヘッダー）
    2. Authorization: Bearer <token> ヘッダー
    3. session Cookie（ページ遷移用）

    Usage:
        @router.get("/protected")
        async def protected_route(user: CurrentUser = Depends(get_current_user)):
            return {"uid": user.uid}
    """
    from sqlalchemy import select
    from app.models import Boss, Employee, SystemAdmin

    # 開発用マスターキーチェック
    dev_user = _check_dev_master_key_header(request)
    if dev_user:
        return CurrentUser(
            uid=dev_user["uid"],
            email=dev_user["email"],
            name=dev_user["name"],
            email_verified=True,
            role=dev_user["role"],
        )

    # トークンを取得（Bearer または session Cookie）
    token = None
    if credentials:
        token = credentials.credentials
    else:
        # session Cookie をチェック
        session_cookie = request.cookies.get("session")
        if session_cookie:
            token = session_cookie

    if not token:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="認証が必要です",
            headers={"WWW-Authenticate": "Bearer"},
        )

    try:
        decoded_token = auth.verify_id_token(token)
        firebase_uid = decoded_token["uid"]

        # DBからロールを取得
        role = None
        name = decoded_token.get("name")

        # SystemAdminを検索
        result = await db.execute(
            select(SystemAdmin).where(
                SystemAdmin.firebase_uid == firebase_uid,
                SystemAdmin.is_active == True,  # noqa: E712
            )
        )
        admin = result.scalar_one_or_none()
        if admin:
            role = "system_admin"
            name = admin.name or name

        # Bossを検索
        if not role:
            result = await db.execute(
                select(Boss).where(Boss.firebase_uid == firebase_uid)
            )
            boss = result.scalar_one_or_none()
            if boss:
                role = "boss"
                name = boss.name or name

        # Employeeを検索
        if not role:
            result = await db.execute(
                select(Employee).where(
                    Employee.firebase_uid == firebase_uid,
                    Employee.status == "active",
                )
            )
            employee = result.scalar_one_or_none()
            if employee:
                role = "employee"
                name = employee.name or name

        return CurrentUser(
            uid=firebase_uid,
            email=decoded_token.get("email"),
            name=name,
            picture=decoded_token.get("picture"),
            email_verified=decoded_token.get("email_verified", False),
            role=role,
        )
    except auth.InvalidIdTokenError:
        logger.warning("Authentication failed: invalid token")
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="無効なトークンです",
            headers={"WWW-Authenticate": "Bearer"},
        )
    except auth.ExpiredIdTokenError:
        logger.info("Authentication failed: expired token")
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="トークンの有効期限が切れています",
            headers={"WWW-Authenticate": "Bearer"},
        )
    except Exception as e:
        # 詳細なエラー情報はログに記録し、ユーザーには汎用メッセージを返す
        logger.exception(f"Authentication error: {e}")
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="認証に失敗しました",
            headers={"WWW-Authenticate": "Bearer"},
        )


async def get_optional_user(
    request: Request,
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer_scheme),
    db: AsyncSession = Depends(get_db),
) -> CurrentUser | None:
    """
    オプショナル認証（未認証でもアクセス可能）

    認証ソース:
    1. 開発用マスターキー（Cookie/ヘッダー）
    2. Authorization: Bearer <token> ヘッダー
    3. session Cookie（ページ遷移用）

    Usage:
        @router.get("/public")
        async def public_route(user: CurrentUser | None = Depends(get_optional_user)):
            if user:
                return {"message": f"Hello, {user.email}"}
            return {"message": "Hello, Guest"}
    """
    from sqlalchemy import select
    from app.models import Boss, Employee, SystemAdmin

    # 開発用マスターキーチェック
    dev_user = _check_dev_master_key_header(request)
    if dev_user:
        return CurrentUser(
            uid=dev_user["uid"],
            email=dev_user["email"],
            name=dev_user["name"],
            email_verified=True,
            role=dev_user["role"],
        )

    # トークンを取得（Bearer または session Cookie）
    token = None
    if credentials:
        token = credentials.credentials
    else:
        # session Cookie をチェック
        session_cookie = request.cookies.get("session")
        if session_cookie:
            token = session_cookie

    if not token:
        return None

    try:
        decoded_token = auth.verify_id_token(token)
        firebase_uid = decoded_token["uid"]

        # DBからロールを取得
        role = None
        name = decoded_token.get("name")

        # SystemAdminを検索
        result = await db.execute(
            select(SystemAdmin).where(
                SystemAdmin.firebase_uid == firebase_uid,
                SystemAdmin.is_active == True,  # noqa: E712
            )
        )
        admin = result.scalar_one_or_none()
        if admin:
            role = "system_admin"
            name = admin.name or name

        # Bossを検索
        if not role:
            result = await db.execute(
                select(Boss).where(Boss.firebase_uid == firebase_uid)
            )
            boss = result.scalar_one_or_none()
            if boss:
                role = "boss"
                name = boss.name or name

        # Employeeを検索
        if not role:
            result = await db.execute(
                select(Employee).where(
                    Employee.firebase_uid == firebase_uid,
                    Employee.status == "active",
                )
            )
            employee = result.scalar_one_or_none()
            if employee:
                role = "employee"
                name = employee.name or name

        return CurrentUser(
            uid=firebase_uid,
            email=decoded_token.get("email"),
            name=name,
            picture=decoded_token.get("picture"),
            email_verified=decoded_token.get("email_verified", False),
            role=role,
        )
    except Exception as e:
        logger.debug(f"Optional auth failed: {e}")
        return None


async def get_user_from_cookie(
    request: Request,
    session: Annotated[str | None, Cookie(alias="__session")] = None,
) -> CurrentUser | None:
    """
    Cookieからセッショントークンを取得（SSR用）

    Firebase Hostingを使う場合、__session Cookieのみが転送される
    """
    if not session:
        return None

    try:
        decoded_token = auth.verify_session_cookie(session)
        return CurrentUser(
            uid=decoded_token["uid"],
            email=decoded_token.get("email"),
            name=decoded_token.get("name"),
            picture=decoded_token.get("picture"),
            email_verified=decoded_token.get("email_verified", False),
        )
    except Exception:
        return None


# ==============================================================================
# Type Aliases for Dependency Injection
# ==============================================================================
AuthenticatedUser = Annotated[CurrentUser, Depends(get_current_user)]
OptionalUser = Annotated[CurrentUser | None, Depends(get_optional_user)]
CookieUser = Annotated[CurrentUser | None, Depends(get_user_from_cookie)]
