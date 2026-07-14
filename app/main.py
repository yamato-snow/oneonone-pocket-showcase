"""
1on1ポケット - Main Application
小規模事業者向け1on1支援ツール
"""
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from sqladmin import Admin
from starlette.middleware.sessions import SessionMiddleware

from app.config import settings
from app.core.admin import get_admin_auth_backend, setup_admin
from app.core.database import close_db, engine
from app.core.firebase_auth import initialize_firebase
from app.routers import auth, conditions, employee_portal, employees, one_on_ones, pages, system_admin
from app.routers import settings as settings_router


@asynccontextmanager
async def lifespan(app: FastAPI):
    """アプリケーションのライフサイクル管理"""
    # ==========================================================================
    # Startup
    # ==========================================================================
    print(f"🚀 Starting {settings.APP_NAME} v{settings.APP_VERSION}")
    print(f"📍 Environment: {settings.ENVIRONMENT}")

    # Firebase初期化（認証用）
    try:
        initialize_firebase()
        print("🔥 Firebase Auth initialized")
    except Exception as e:
        print(f"⚠️ Firebase Auth skipped: {e}")

    # データベース接続確認
    print(f"🗄️ Database: Neon PostgreSQL")

    yield

    # ==========================================================================
    # Shutdown
    # ==========================================================================
    print("👋 Shutting down...")

    # データベース接続を閉じる
    await close_db()
    print("🗄️ Database connection closed")


# ==============================================================================
# FastAPI Application
# ==============================================================================
app = FastAPI(
    title=settings.APP_NAME,
    version=settings.APP_VERSION,
    description="1on1ポケット - 小規模事業者向け1on1支援ツール",
    lifespan=lifespan,
    docs_url="/docs" if settings.DEBUG else None,
    redoc_url="/redoc" if settings.DEBUG else None,
)

# ==============================================================================
# SQLAdmin (管理画面) - 認証付き
# ==============================================================================
admin = Admin(
    app,
    engine,
    title=f"{settings.APP_NAME} Admin",
    base_url="/admin",
    authentication_backend=get_admin_auth_backend(),
)
setup_admin(admin)

# ==============================================================================
# Middleware
# ==============================================================================
# セッションミドルウェア（SQLAdmin認証用）
app.add_middleware(
    SessionMiddleware,
    secret_key=settings.SECRET_KEY,
    session_cookie="admin_session",
    max_age=3600,  # 1時間
    same_site="lax",
    https_only=settings.ENVIRONMENT == "production",
)

# CORS設定: allow_credentials=True の場合、allow_origins=["*"] は危険
# 明示的にオリジンを指定する
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.allowed_origins_list,
    allow_credentials=True,
    allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
    allow_headers=["Authorization", "Content-Type", "HX-Request", "HX-Trigger"],
)

# ==============================================================================
# Static Files & Templates
# ==============================================================================
app.mount("/static", StaticFiles(directory="app/static"), name="static")

templates = Jinja2Templates(directory="app/templates")

# テンプレートにグローバル変数を追加
templates.env.globals["settings"] = settings

# ==============================================================================
# Routers
# ==============================================================================
# Auth
app.include_router(auth.router, tags=["Auth"])

# Employees (社員管理)
app.include_router(employees.router, tags=["Employees"])

# Conditions (コンディション管理)
app.include_router(conditions.router, tags=["Conditions"])

# OneOnOnes (1on1管理)
app.include_router(one_on_ones.router, tags=["OneOnOnes"])

# Pages (HTMX)
app.include_router(pages.router, tags=["Pages"])

# Settings (設定管理)
app.include_router(settings_router.router, tags=["Settings"])

# System Admin (システム管理)
app.include_router(system_admin.router, tags=["SystemAdmin"])

# Employee Portal (従業員ポータル)
app.include_router(employee_portal.router, tags=["EmployeePortal"])


# ==============================================================================
# Health Check (Cloud Run用)
# ==============================================================================
@app.get("/health", tags=["Health"])
async def health_check():
    """ヘルスチェックエンドポイント"""
    return {
        "status": "healthy",
        "app": settings.APP_NAME,
        "version": settings.APP_VERSION,
        "environment": settings.ENVIRONMENT,
        "database": "neon_postgresql",
    }


# ==============================================================================
# Error Handlers
# ==============================================================================
@app.exception_handler(404)
async def not_found_handler(request: Request, exc):
    """404エラーハンドラ"""
    # HTMXリクエストの場合はHTMLフラグメントを返す
    if request.headers.get("HX-Request"):
        return templates.TemplateResponse(
            request,
            "components/error.html",
            {"request": request, "message": "ページが見つかりません"},
            status_code=404,
        )
    # 通常リクエストの場合はエラーページを返す
    return templates.TemplateResponse(
        request,
        "pages/error.html",
        {"request": request, "message": "ページが見つかりません", "code": 404},
        status_code=404,
    )


@app.exception_handler(500)
async def internal_error_handler(request: Request, exc):
    """500エラーハンドラ"""
    return templates.TemplateResponse(
        request,
        "pages/error.html",
        {"request": request, "message": "サーバーエラーが発生しました", "code": 500},
        status_code=500,
    )
