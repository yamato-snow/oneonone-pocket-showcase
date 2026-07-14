"""
1on1ポケット - SQLAdmin Configuration
管理画面の自動生成設定
"""
from sqladmin import Admin, ModelView
from sqladmin.authentication import AuthenticationBackend
from starlette.requests import Request
from starlette.responses import RedirectResponse

from app.config import settings
from app.models import Boss, Company, Condition, Employee, OneOnOne, Subscription, SystemAdmin


class AdminAuthBackend(AuthenticationBackend):
    """
    SQLAdmin用の認証バックエンド

    統合管理者のみ管理画面にアクセス可能
    """

    async def login(self, request: Request) -> bool:
        """ログイン処理"""
        from firebase_admin import auth

        form = await request.form()
        token = form.get("token")

        if not token:
            return False

        try:
            # Firebase トークン検証
            decoded = auth.verify_id_token(str(token))
            if decoded:
                # セッションにユーザー情報を保存
                request.session.update({
                    "admin_uid": decoded.get("uid"),
                    "admin_email": decoded.get("email"),
                })
                return True
        except Exception:
            pass

        return False

    async def logout(self, request: Request) -> bool:
        """ログアウト処理"""
        request.session.clear()
        return True

    async def authenticate(self, request: Request) -> RedirectResponse | bool:
        """
        認証チェック

        セッションにadmin_uidが存在し、SystemAdminテーブルに登録されていることを確認
        """
        from sqlalchemy import select

        from app.core.database import async_session_maker

        admin_uid = request.session.get("admin_uid")

        if not admin_uid:
            return RedirectResponse(url="/admin/login", status_code=302)

        # DBからSystemAdminを確認
        try:
            async with async_session_maker() as db:
                stmt = select(SystemAdmin).where(SystemAdmin.firebase_uid == admin_uid)
                result = await db.execute(stmt)
                admin = result.scalar_one_or_none()

                if not admin or not admin.is_active:
                    request.session.clear()
                    return RedirectResponse(url="/admin/login", status_code=302)
        except Exception:
            request.session.clear()
            return RedirectResponse(url="/admin/login", status_code=302)

        return True


def get_admin_auth_backend() -> AdminAuthBackend:
    """認証バックエンドのインスタンスを取得"""
    return AdminAuthBackend(secret_key=settings.SECRET_KEY)


class SystemAdminAdmin(ModelView, model=SystemAdmin):
    """統合管理者管理画面"""

    column_list = [
        SystemAdmin.id,
        SystemAdmin.email,
        SystemAdmin.name,
        SystemAdmin.is_active,
        SystemAdmin.created_at,
    ]
    column_searchable_list = [SystemAdmin.email, SystemAdmin.name]
    column_sortable_list = [SystemAdmin.id, SystemAdmin.email, SystemAdmin.created_at]
    column_default_sort = ("created_at", True)

    form_columns = ["name", "email", "is_active"]

    name = "System Admin"
    name_plural = "System Admins"
    icon = "fa-solid fa-user-shield"


class CompanyAdmin(ModelView, model=Company):
    """会社管理画面"""

    column_list = [
        Company.id,
        Company.name,
        Company.status,
        Company.created_at,
    ]
    column_searchable_list = [Company.name]
    column_sortable_list = [Company.id, Company.name, Company.created_at]
    column_default_sort = ("created_at", True)

    form_columns = ["name", "status"]

    name = "Company"
    name_plural = "Companies"
    icon = "fa-solid fa-building"


class SubscriptionAdmin(ModelView, model=Subscription):
    """サブスクリプション管理画面"""

    column_list = [
        Subscription.id,
        Subscription.company_id,
        Subscription.plan,
        Subscription.billing_status,
        Subscription.created_at,
    ]
    column_sortable_list = [Subscription.id, Subscription.created_at]
    column_default_sort = ("created_at", True)

    form_columns = ["plan", "billing_status", "current_period_start", "current_period_end"]

    name = "Subscription"
    name_plural = "Subscriptions"
    icon = "fa-solid fa-credit-card"


class BossAdmin(ModelView, model=Boss):
    """社長管理画面"""

    column_list = [
        Boss.id,
        Boss.name,
        Boss.email,
        Boss.company_id,
        Boss.notify_type,
        Boss.created_at,
    ]
    column_searchable_list = [Boss.name, Boss.email]
    column_sortable_list = [Boss.id, Boss.name, Boss.created_at]
    column_default_sort = ("created_at", True)

    form_columns = ["name", "email", "notify_type", "notify_target"]

    name = "Boss"
    name_plural = "Bosses"
    icon = "fa-solid fa-user-tie"


class EmployeeAdmin(ModelView, model=Employee):
    """社員管理画面"""

    column_list = [
        Employee.id,
        Employee.name,
        Employee.email,
        Employee.company_id,
        Employee.status,
        Employee.created_at,
    ]
    column_searchable_list = [Employee.name, Employee.email]
    column_sortable_list = [Employee.id, Employee.name, Employee.created_at]
    column_default_sort = ("created_at", True)

    form_columns = ["name", "email", "status"]

    name = "Employee"
    name_plural = "Employees"
    icon = "fa-solid fa-users"


class ConditionAdmin(ModelView, model=Condition):
    """コンディション管理画面"""

    column_list = [
        Condition.id,
        Condition.employee_id,
        Condition.level,
        Condition.comment,
        Condition.week_of,
        Condition.created_at,
    ]
    column_sortable_list = [Condition.id, Condition.week_of, Condition.created_at]
    column_default_sort = ("created_at", True)

    name = "Condition"
    name_plural = "Conditions"
    icon = "fa-solid fa-face-smile"


class OneOnOneAdmin(ModelView, model=OneOnOne):
    """1on1管理画面"""

    column_list = [
        OneOnOne.id,
        OneOnOne.boss_id,
        OneOnOne.employee_id,
        OneOnOne.conducted_at,
        OneOnOne.created_at,
    ]
    column_sortable_list = [OneOnOne.id, OneOnOne.conducted_at, OneOnOne.created_at]
    column_default_sort = ("created_at", True)

    # 長いテキストを省略表示
    column_formatters = {
        OneOnOne.memo: lambda m, a: (
            m.memo[:100] + "..." if m.memo and len(m.memo) > 100 else m.memo
        )
    }

    name = "1on1"
    name_plural = "1on1s"
    icon = "fa-solid fa-comments"


def setup_admin(admin: Admin) -> None:
    """
    SQLAdminにモデルビューを登録
    """
    admin.add_view(SystemAdminAdmin)
    admin.add_view(CompanyAdmin)
    admin.add_view(SubscriptionAdmin)
    admin.add_view(BossAdmin)
    admin.add_view(EmployeeAdmin)
    admin.add_view(ConditionAdmin)
    admin.add_view(OneOnOneAdmin)
