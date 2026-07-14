"""
1on1ポケット - Authentication Service
Firebase Auth連携と認可処理
"""
import logging
from typing import Literal
from uuid import UUID

from fastapi import Depends, HTTPException, Request, status
from firebase_admin import auth
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import settings
from app.core.database import get_db
from app.models import Boss, Employee, SystemAdmin
from app.schemas.auth import CurrentUser

logger = logging.getLogger(__name__)

UserRole = Literal["system_admin", "boss", "employee"]


def _check_dev_master_key(request: Request) -> dict | None:
    """
    開発用マスターキーをチェック（ヘッダーまたはCookie）

    ローカル開発環境でFirebase認証をバイパスするための機能。
    本番環境では DEV_MASTER_KEY を設定しないこと。

    Headers:
        X-Dev-Master-Key: <master_key>
        X-Dev-User-Email: <email> (optional)
        X-Dev-User-Role: <role> (optional)

    Cookie:
        dev_auth: JSON {master_key, email, role}

    Returns:
        dict: 開発用ユーザー情報 or None（マスターキー不使用時）
    """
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
            "role": role,
            "is_dev_user": True,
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
                    "role": role,
                    "is_dev_user": True,
                }
        except (json.JSONDecodeError, TypeError):
            pass

    return None


async def get_firebase_user(request: Request) -> dict:
    """
    リクエストからFirebaseユーザー情報を取得

    認証の優先順位:
    1. 開発モードのマスターキー（開発環境のみ）
    2. Authorization: Bearer <token> ヘッダー
    3. session Cookie（ページ遷移用）

    開発モードではマスターキーでバイパス可能
    """
    # 開発用マスターキーチェック（開発環境のみ）
    dev_user = _check_dev_master_key(request)
    if dev_user:
        return dev_user

    # 1. Authorization ヘッダーをチェック
    auth_header = request.headers.get("Authorization")
    token = None

    if auth_header and auth_header.startswith("Bearer "):
        token = auth_header.split(" ")[1]
    else:
        # 2. session Cookie をチェック（ページ遷移用）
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
        return decoded_token
    except auth.ExpiredIdTokenError:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="トークンの有効期限が切れています",
        )
    except auth.InvalidIdTokenError:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="無効なトークンです",
        )
    except Exception as e:
        logger.error(f"Token verification failed: {e}")
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="認証に失敗しました",
        )


async def _get_or_create_dev_user(
    dev_user: dict,
    db: AsyncSession,
) -> CurrentUser:
    """
    開発用ユーザーを取得または作成

    1. まずDBに該当メールのユーザーがいるか検索
    2. いなければ仮のユーザー情報を返す（DBには作成しない）
    3. DB接続エラー時はフォールバック仮ユーザーを返す
    """
    from uuid import uuid4

    email = dev_user["email"]
    role = dev_user["role"]
    firebase_uid = dev_user["uid"]

    # フォールバック用の仮ユーザーを生成するヘルパー
    def create_fallback_user() -> CurrentUser:
        return CurrentUser(
            id=uuid4(),
            email=email,
            name=f"Dev {role.title()}",
            role=role,
            company_id=uuid4() if role != "system_admin" else None,
            firebase_uid=firebase_uid,
        )

    # DB接続が失敗する可能性があるためtry-exceptでラップ
    try:
        # SystemAdminを検索
        if role == "system_admin":
            result = await db.execute(
                select(SystemAdmin).where(SystemAdmin.email == email)
            )
            admin = result.scalar_one_or_none()
            if admin:
                return CurrentUser(
                    id=admin.id,
                    email=admin.email,
                    name=admin.name or "Dev Admin",
                    role="system_admin",
                    company_id=None,
                    firebase_uid=firebase_uid,
                )
            # 存在しない場合は仮のCurrentUserを返す
            return create_fallback_user()

        # Bossを検索
        if role == "boss":
            result = await db.execute(
                select(Boss).where(Boss.email == email)
            )
            boss = result.scalar_one_or_none()
            if boss:
                return CurrentUser(
                    id=boss.id,
                    email=boss.email,
                    name=boss.name,
                    role="boss",
                    company_id=boss.company_id,
                    firebase_uid=firebase_uid,
                )
            # 最初のBossを取得（開発用フォールバック）
            result = await db.execute(select(Boss).limit(1))
            boss = result.scalar_one_or_none()
            if boss:
                return CurrentUser(
                    id=boss.id,
                    email=boss.email,
                    name=boss.name,
                    role="boss",
                    company_id=boss.company_id,
                    firebase_uid=firebase_uid,
                )
            # Bossがいない場合は仮のCurrentUserを返す
            return create_fallback_user()

        # Employeeを検索
        result = await db.execute(
            select(Employee).where(Employee.email == email)
        )
        employee = result.scalar_one_or_none()
        if employee:
            return CurrentUser(
                id=employee.id,
                email=employee.email,
                name=employee.name,
                role="employee",
                company_id=employee.company_id,
                firebase_uid=firebase_uid,
            )
        # 最初のEmployeeを取得（開発用フォールバック）
        result = await db.execute(
            select(Employee).where(Employee.status == "active").limit(1)
        )
        employee = result.scalar_one_or_none()
        if employee:
            return CurrentUser(
                id=employee.id,
                email=employee.email,
                name=employee.name,
                role="employee",
                company_id=employee.company_id,
                firebase_uid=firebase_uid,
            )
        # Employeeがいない場合は仮のCurrentUserを返す
        return create_fallback_user()

    except Exception as e:
        # DB接続エラー時はフォールバックユーザーを返す
        logger.warning(f"DEV MODE: DB connection failed, using fallback user: {e}")
        return create_fallback_user()


async def get_current_user(
    request: Request,
    db: AsyncSession = Depends(get_db),
) -> CurrentUser:
    """
    現在のユーザーを取得

    1. Firebaseトークンを検証（開発モードではマスターキーでバイパス可能）
    2. firebase_uidでDB内のユーザーを検索
    3. ロール（system_admin/boss/employee）を特定
    """
    firebase_user = await get_firebase_user(request)
    firebase_uid = firebase_user["uid"]

    # 開発用ユーザーの場合はDBを検索せずに仮ユーザーを返す
    if firebase_user.get("is_dev_user"):
        return await _get_or_create_dev_user(firebase_user, db)

    # SystemAdminを検索
    result = await db.execute(
        select(SystemAdmin).where(
            SystemAdmin.firebase_uid == firebase_uid,
            SystemAdmin.is_active == True,  # noqa: E712
        )
    )
    admin = result.scalar_one_or_none()
    if admin:
        return CurrentUser(
            id=admin.id,
            email=admin.email,
            name=admin.name,
            role="system_admin",
            company_id=None,
            firebase_uid=firebase_uid,
        )

    # Bossを検索
    result = await db.execute(
        select(Boss).where(Boss.firebase_uid == firebase_uid)
    )
    boss = result.scalar_one_or_none()
    if boss:
        return CurrentUser(
            id=boss.id,
            email=boss.email,
            name=boss.name,
            role="boss",
            company_id=boss.company_id,
            firebase_uid=firebase_uid,
        )

    # Employeeを検索
    result = await db.execute(
        select(Employee).where(
            Employee.firebase_uid == firebase_uid,
            Employee.status == "active",
        )
    )
    employee = result.scalar_one_or_none()
    if employee:
        return CurrentUser(
            id=employee.id,
            email=employee.email,
            name=employee.name,
            role="employee",
            company_id=employee.company_id,
            firebase_uid=firebase_uid,
        )

    raise HTTPException(
        status_code=status.HTTP_404_NOT_FOUND,
        detail="ユーザーが見つかりません",
    )


def require_role(*allowed_roles: UserRole):
    """
    ロールベースアクセス制御のデコレータ

    使用例:
        @app.get("/admin")
        async def admin_only(
            current_user: CurrentUser = Depends(require_role("system_admin"))
        ):
            ...
    """

    async def role_checker(
        current_user: CurrentUser = Depends(get_current_user),
    ) -> CurrentUser:
        # System Admin は常にアクセス可能
        if current_user.role == "system_admin":
            return current_user
        if current_user.role not in allowed_roles:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="この操作を行う権限がありません",
            )
        return current_user

    return role_checker


def require_same_company(company_id: UUID):
    """
    同一テナント確認

    社長/社員が自社のデータのみアクセスできるようにする
    """

    async def company_checker(
        current_user: CurrentUser = Depends(get_current_user),
    ) -> CurrentUser:
        # 統合管理者は全テナントアクセス可
        if current_user.role == "system_admin":
            return current_user

        # 他のロールは自社のみ
        if current_user.company_id != company_id:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="他社のデータにはアクセスできません",
            )
        return current_user

    return company_checker


async def create_firebase_user(email: str, password: str, display_name: str) -> str:
    """
    Firebaseにユーザーを作成

    Returns:
        firebase_uid: 作成されたユーザーのUID
    """
    try:
        user = auth.create_user(
            email=email,
            password=password,
            display_name=display_name,
        )
        return user.uid
    except auth.EmailAlreadyExistsError:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="このメールアドレスは既に使用されています",
        )
    except Exception as e:
        logger.error(f"Firebase user creation failed: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="ユーザーの作成に失敗しました",
        )


async def delete_firebase_user(firebase_uid: str) -> None:
    """Firebaseからユーザーを削除"""
    try:
        auth.delete_user(firebase_uid)
    except auth.UserNotFoundError:
        pass  # 既に削除済み
    except Exception as e:
        logger.error(f"Firebase user deletion failed: {e}")


async def send_password_reset_email(email: str) -> None:
    """パスワードリセットメールを送信"""
    try:
        link = auth.generate_password_reset_link(email)
        # TODO: SendGrid経由でメール送信
        logger.info(f"Password reset link generated for {email}: {link}")
    except auth.UserNotFoundError:
        # セキュリティのため、ユーザーが存在しなくてもエラーにしない
        pass
    except Exception as e:
        logger.error(f"Password reset email failed: {e}")
