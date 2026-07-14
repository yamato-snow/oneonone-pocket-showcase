"""
1on1ポケット - Auth Router
認証関連のAPIエンドポイント
"""
import json
import logging

from fastapi import APIRouter, Depends, HTTPException, Request, Response
from firebase_admin import auth
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import settings
from app.core.database import get_db
from app.dependencies import AuthenticatedUser
from app.models import Boss, Company, Employee, SystemAdmin

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/v1/auth", tags=["Auth"])

# 開発用認証Cookie名
DEV_AUTH_COOKIE = "dev_auth"
# 本番用セッションCookie名
SESSION_COOKIE = "session"


# =============================================================================
# API
# =============================================================================
@router.get("/me")
async def get_me(user: AuthenticatedUser):
    """現在のユーザー情報を取得"""
    return {
        "uid": user.uid,
        "email": user.email,
        "name": user.name,
        "picture": user.picture,
        "email_verified": user.email_verified,
    }


@router.post("/session")
async def create_session(
    request: Request,
    response: Response,
    db: AsyncSession = Depends(get_db),
):
    """
    Firebase IDトークンからセッションCookieを作成

    ページ遷移時にも認証を維持するために使用。
    フロントエンドはFirebaseログイン後にこのエンドポイントを呼び出す。
    """
    auth_header = request.headers.get("Authorization")
    if not auth_header or not auth_header.startswith("Bearer "):
        raise HTTPException(status_code=401, detail="Authorization header required")

    id_token = auth_header.split(" ")[1]

    try:
        decoded_token = auth.verify_id_token(id_token)
        firebase_uid = decoded_token["uid"]

        # ユーザーのロールを特定
        role = None

        # SystemAdminを検索
        result = await db.execute(
            select(SystemAdmin).where(
                SystemAdmin.firebase_uid == firebase_uid,
                SystemAdmin.is_active == True,  # noqa: E712
            )
        )
        if result.scalar_one_or_none():
            role = "system_admin"

        # Bossを検索
        if not role:
            result = await db.execute(
                select(Boss).where(Boss.firebase_uid == firebase_uid)
            )
            if result.scalar_one_or_none():
                role = "boss"

        # Employeeを検索
        if not role:
            result = await db.execute(
                select(Employee).where(
                    Employee.firebase_uid == firebase_uid,
                    Employee.status == "active",
                )
            )
            if result.scalar_one_or_none():
                role = "employee"

        if not role:
            raise HTTPException(status_code=404, detail="User not found in database")

        # セッションCookieを作成（Firebase IDトークンをそのまま保存）
        # 注意: 本番環境ではFirebase Session Cookieを使用することを推奨
        response.set_cookie(
            key=SESSION_COOKIE,
            value=id_token,
            httponly=True,
            secure=True,  # HTTPS only
            samesite="lax",
            max_age=60 * 60,  # 1時間（IDトークンの有効期限と同じ）
        )

        # ロールに応じたリダイレクト先を返す
        redirect_url = "/dashboard"
        if role == "system_admin":
            redirect_url = "/system-admin/dashboard"
        elif role == "employee":
            redirect_url = "/employee/dashboard"

        logger.info(f"Session created for {decoded_token.get('email')} ({role})")

        return {
            "status": "ok",
            "role": role,
            "redirect_url": redirect_url,
        }

    except auth.ExpiredIdTokenError:
        raise HTTPException(status_code=401, detail="Token expired")
    except auth.InvalidIdTokenError:
        raise HTTPException(status_code=401, detail="Invalid token")
    except HTTPException:
        # HTTPExceptionはそのままre-raise
        raise
    except Exception as e:
        logger.error(f"Session creation failed: {e}")
        raise HTTPException(status_code=500, detail="Session creation failed")


@router.post("/logout")
async def logout(response: Response):
    """ログアウト - セッションCookieを削除"""
    response.delete_cookie(key=SESSION_COOKIE)
    return {"status": "ok"}


# =============================================================================
# 開発用認証（DEV_MASTER_KEY設定時のみ有効）
# =============================================================================
@router.post("/dev/login")
async def dev_login(
    request: Request,
    response: Response,
):
    """
    開発用ログイン - Cookieベースの認証

    リクエストボディ:
        master_key: マスターキー
        role: ロール (boss/employee/system_admin)
        email: メールアドレス (オプション)
    """
    if not settings.is_dev_mode:
        raise HTTPException(status_code=404, detail="Not found")

    try:
        body = await request.json()
    except Exception:
        raise HTTPException(status_code=400, detail="Invalid JSON") from None

    master_key = body.get("master_key")
    if master_key != settings.DEV_MASTER_KEY:
        raise HTTPException(status_code=401, detail="Invalid master key")

    role = body.get("role", settings.DEV_USER_ROLE)
    email = body.get("email", settings.DEV_USER_EMAIL)

    # Cookie に認証情報を保存
    cookie_value = json.dumps({
        "master_key": master_key,
        "role": role,
        "email": email,
    })

    response.set_cookie(
        key=DEV_AUTH_COOKIE,
        value=cookie_value,
        httponly=True,
        samesite="lax",
        max_age=60 * 60 * 24,  # 24時間
    )

    logger.warning(f"DEV MODE: Cookie auth set for {email} ({role})")

    return {"status": "ok", "email": email, "role": role}


@router.post("/dev/logout")
async def dev_logout(response: Response):
    """開発用ログアウト - Cookieを削除"""
    response.delete_cookie(key=DEV_AUTH_COOKIE)
    return {"status": "ok"}


@router.get("/dev/users")
async def dev_list_users(
    role: str = "employee",
    db: AsyncSession = Depends(get_db),
):
    """
    開発用: 指定ロールのユーザー一覧を取得

    ログイン画面で社員を選択するために使用
    """
    if not settings.is_dev_mode:
        raise HTTPException(status_code=404, detail="Not found")

    users = []

    if role == "system_admin":
        result = await db.execute(select(SystemAdmin))
        for admin in result.scalars().all():
            users.append({
                "id": str(admin.id),
                "email": admin.email,
                "name": admin.name or "管理者",
            })

    elif role == "boss":
        result = await db.execute(
            select(Boss, Company).join(Company, Boss.company_id == Company.id)
        )
        for boss, company in result.all():
            users.append({
                "id": str(boss.id),
                "email": boss.email,
                "name": boss.name,
                "company_name": company.name,
            })

    elif role == "employee":
        result = await db.execute(
            select(Employee, Company)
            .join(Company, Employee.company_id == Company.id)
            .where(Employee.status == "active")
        )
        for emp, company in result.all():
            users.append({
                "id": str(emp.id),
                "email": emp.email,
                "name": emp.name,
                "company_name": company.name,
            })

    return {"users": users, "role": role}
