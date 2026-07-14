"""
MVP Boost - Pages Router
HTMX-powered page routes
"""
from fastapi import APIRouter, Request
from fastapi.responses import HTMLResponse, RedirectResponse
from fastapi.templating import Jinja2Templates

from app.config import settings
from app.dependencies import OptionalUser

router = APIRouter()
templates = Jinja2Templates(directory="app/templates")


# ==============================================================================
# Template Context Helper
# ==============================================================================
def get_context(request: Request, user: OptionalUser = None, **kwargs) -> dict:
    """テンプレート用の共通コンテキストを生成"""
    return {
        "request": request,
        "user": user,
        "settings": settings,
        **kwargs,
    }


def get_dashboard_url(user: OptionalUser) -> str:
    """ユーザーのロールに応じたダッシュボードURLを返す"""
    if not user:
        return "/login"
    if user.role == "system_admin":
        return "/system-admin/dashboard"
    elif user.role == "employee":
        return "/employee/dashboard"
    else:
        return "/dashboard"


# ==============================================================================
# Public Pages
# ==============================================================================
@router.get("/", response_class=HTMLResponse)
async def home(request: Request, user: OptionalUser):
    """ホームページ"""
    return templates.TemplateResponse(
        request, "pages/home.html", get_context(request, user, title="ホーム")
    )


@router.get("/login", response_class=HTMLResponse)
async def login_page(request: Request, user: OptionalUser):
    """ログインページ"""
    # ログイン済みの場合はダッシュボードにリダイレクト
    if user:
        return RedirectResponse(url=get_dashboard_url(user), status_code=302)

    return templates.TemplateResponse(
        request, "pages/login.html", get_context(request, title="ログイン")
    )


@router.get("/signup")
async def signup_page(request: Request, user: OptionalUser):
    """サインアップページ - 管理者発行フローに変更のためログインにリダイレクト"""
    # ログイン済みの場合はダッシュボードにリダイレクト
    if user:
        return RedirectResponse(url=get_dashboard_url(user), status_code=302)

    # 管理者発行フローに変更したため、ログインページにリダイレクト
    return RedirectResponse(url="/login", status_code=302)


# ==============================================================================
# Legal Pages（法的ページ）
# ==============================================================================
@router.get("/privacy", response_class=HTMLResponse)
async def privacy_page(request: Request, user: OptionalUser):
    """プライバシーポリシー"""
    return templates.TemplateResponse(
        request,
        "pages/legal/privacy.html",
        get_context(request, user, title="プライバシーポリシー"),
    )


@router.get("/terms", response_class=HTMLResponse)
async def terms_page(request: Request, user: OptionalUser):
    """利用規約"""
    return templates.TemplateResponse(
        request,
        "pages/legal/terms.html",
        get_context(request, user, title="利用規約"),
    )


@router.get("/tokushoho", response_class=HTMLResponse)
async def tokushoho_page(request: Request, user: OptionalUser):
    """特定商取引法に基づく表記"""
    return templates.TemplateResponse(
        request,
        "pages/legal/tokushoho.html",
        get_context(request, user, title="特定商取引法に基づく表記"),
    )


@router.get("/dev/login", response_class=HTMLResponse)
async def dev_login_page(request: Request, user: OptionalUser):
    """開発用ログインページ（DEV_MASTER_KEY設定時のみ有効）"""
    if not settings.is_dev_mode:
        # 開発モードでない場合は通常のログインページにリダイレクト
        return RedirectResponse(url="/login", status_code=302)

    # ログイン済みの場合はダッシュボードにリダイレクト
    if user:
        return RedirectResponse(url=get_dashboard_url(user), status_code=302)

    return templates.TemplateResponse(
        request, "dev/login.html", get_context(request, title="開発用ログイン")
    )


# ==============================================================================
# Protected Pages
# ==============================================================================
@router.get("/dashboard", response_class=HTMLResponse)
async def dashboard(request: Request, user: OptionalUser):
    """ダッシュボード"""
    if not user:
        # 未認証の場合はログインページにリダイレクト指示
        return templates.TemplateResponse(
            request,
            "pages/login.html",
            get_context(request, title="ログイン", redirect_to="/dashboard"),
        )

    return templates.TemplateResponse(
        request,
        "pages/dashboard.html",
        get_context(request, user, title="ダッシュボード"),
    )


@router.get("/chat", response_class=HTMLResponse)
async def chat_page(request: Request, user: OptionalUser):
    """AIチャットページ"""
    if not user:
        return templates.TemplateResponse(
            request,
            "pages/login.html",
            get_context(request, title="ログイン", redirect_to="/chat"),
        )

    return templates.TemplateResponse(
        request,
        "pages/chat.html",
        get_context(request, user, title="AIチャット"),
    )


# ==============================================================================
# HTMX Partial Components
# ==============================================================================
@router.get("/components/user-menu", response_class=HTMLResponse)
async def user_menu_component(request: Request, user: OptionalUser):
    """ユーザーメニューコンポーネント（HTMX用）"""
    return templates.TemplateResponse(
        request, "components/user-menu.html", get_context(request, user)
    )


@router.get("/components/sidebar", response_class=HTMLResponse)
async def sidebar_component(request: Request, user: OptionalUser):
    """サイドバーコンポーネント（HTMX用）"""
    return templates.TemplateResponse(
        request, "components/sidebar.html", get_context(request, user)
    )
