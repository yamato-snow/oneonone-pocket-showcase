"""
1on1ポケット - System Admin Router
システム管理者向けエンドポイント（ダッシュボード、企業管理）
"""
import logging
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Request, status
from fastapi.responses import HTMLResponse
from fastapi.templating import Jinja2Templates
from firebase_admin import auth
from pydantic import BaseModel, EmailStr, Field
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import settings
from app.core.database import get_db
from app.models import Boss, Company, Employee, Subscription
from app.schemas.auth import CurrentUser
from app.schemas.company import CompanyListResponse, CompanyResponse, CompanyUpdate
from app.schemas.system_admin import SystemStatsResponse
from app.services.auth_service import require_role

logger = logging.getLogger(__name__)

router = APIRouter()
templates = Jinja2Templates(directory="app/templates")
templates.env.globals["settings"] = settings


# =============================================================================
# ページ（HTMX）- システム管理者用
# =============================================================================
@router.get("/system-admin/dashboard", response_class=HTMLResponse)
async def system_admin_dashboard(
    request: Request,
    current_user: CurrentUser = Depends(require_role("system_admin")),
    db: AsyncSession = Depends(get_db),
):
    """システム管理ダッシュボード"""
    # 統計情報を取得
    total_companies = await db.scalar(select(func.count(Company.id))) or 0
    active_companies = (
        await db.scalar(
            select(func.count(Company.id)).where(Company.status == "active")
        )
        or 0
    )
    total_bosses = await db.scalar(select(func.count(Boss.id))) or 0
    total_employees = await db.scalar(select(func.count(Employee.id))) or 0

    # アクティブ率を計算
    active_rate = (
        round((active_companies / total_companies) * 100, 1) if total_companies > 0 else 0
    )

    return templates.TemplateResponse(
        request,
        "system_admin/dashboard.html",
        {
            "request": request,
            "current_user": current_user,
            "user": current_user,
            "stats": {
                "total_companies": total_companies,
                "active_companies": active_companies,
                "total_bosses": total_bosses,
                "total_employees": total_employees,
                "active_rate": active_rate,
            },
        },
    )


@router.get("/system-admin/companies", response_class=HTMLResponse)
async def companies_page(
    request: Request,
    current_user: CurrentUser = Depends(require_role("system_admin")),
):
    """企業一覧ページ"""
    return templates.TemplateResponse(
        request,
        "system_admin/companies.html",
        {"request": request, "current_user": current_user, "user": current_user},
    )


@router.get("/system-admin/companies/new", response_class=HTMLResponse)
async def new_company_page(
    request: Request,
    current_user: CurrentUser = Depends(require_role("system_admin")),
):
    """企業新規登録ページ"""
    return templates.TemplateResponse(
        request,
        "system_admin/company_form.html",
        {
            "request": request,
            "current_user": current_user,
            "user": current_user,
        },
    )


@router.get("/system-admin/companies/{company_id}", response_class=HTMLResponse)
async def company_detail_page(
    request: Request,
    company_id: UUID,
    current_user: CurrentUser = Depends(require_role("system_admin")),
    db: AsyncSession = Depends(get_db),
):
    """企業詳細ページ"""
    # 企業を取得
    result = await db.execute(select(Company).where(Company.id == company_id))
    company = result.scalar_one_or_none()
    if not company:
        raise HTTPException(status_code=404, detail="企業が見つかりません")

    # 関連データを取得
    bosses_result = await db.execute(
        select(Boss).where(Boss.company_id == company_id)
    )
    bosses = bosses_result.scalars().all()

    employees_result = await db.execute(
        select(Employee).where(Employee.company_id == company_id)
    )
    employees = employees_result.scalars().all()

    # サブスクリプション情報を取得
    subscription_result = await db.execute(
        select(Subscription).where(Subscription.company_id == company_id)
    )
    subscription = subscription_result.scalar_one_or_none()

    return templates.TemplateResponse(
        request,
        "system_admin/company_detail.html",
        {
            "request": request,
            "current_user": current_user,
            "user": current_user,
            "company": company,
            "bosses": bosses,
            "employees": employees,
            "subscription": subscription,
        },
    )


@router.get("/system-admin/settings", response_class=HTMLResponse)
async def system_settings_page(
    request: Request,
    current_user: CurrentUser = Depends(require_role("system_admin")),
):
    """システム設定ページ（プレースホルダー）"""
    return templates.TemplateResponse(
        request,
        "system_admin/settings.html",
        {
            "request": request,
            "current_user": current_user,
            "user": current_user,
            "app_version": settings.APP_VERSION,
            "environment": settings.ENVIRONMENT,
        },
    )


# =============================================================================
# API - システム統計
# =============================================================================
@router.get("/api/v1/system-admin/stats", response_model=SystemStatsResponse)
async def get_system_stats(
    current_user: CurrentUser = Depends(require_role("system_admin")),
    db: AsyncSession = Depends(get_db),
):
    """システム統計を取得"""
    total_companies = await db.scalar(select(func.count(Company.id))) or 0
    active_companies = (
        await db.scalar(
            select(func.count(Company.id)).where(Company.status == "active")
        )
        or 0
    )
    total_bosses = await db.scalar(select(func.count(Boss.id))) or 0
    total_employees = await db.scalar(select(func.count(Employee.id))) or 0

    return SystemStatsResponse(
        total_companies=total_companies,
        active_companies=active_companies,
        total_bosses=total_bosses,
        total_employees=total_employees,
    )


# =============================================================================
# API - 企業管理
# =============================================================================
@router.get("/api/v1/system-admin/companies", response_model=CompanyListResponse)
async def list_companies(
    current_user: CurrentUser = Depends(require_role("system_admin")),
    db: AsyncSession = Depends(get_db),
    search: str | None = None,
    status_filter: str | None = None,
):
    """企業一覧を取得"""
    query = select(Company)

    if search:
        query = query.where(Company.name.ilike(f"%{search}%"))
    if status_filter:
        query = query.where(Company.status == status_filter)

    query = query.order_by(Company.created_at.desc())
    result = await db.execute(query)
    companies = result.scalars().all()

    # 全企業のBoss数とEmployee数を一括取得（N+1クエリ問題を回避）
    company_ids = [c.id for c in companies]

    boss_counts: dict = {}
    emp_counts: dict = {}

    if company_ids:
        # Boss数を一括取得
        boss_counts_result = await db.execute(
            select(Boss.company_id, func.count(Boss.id).label("count"))
            .where(Boss.company_id.in_(company_ids))
            .group_by(Boss.company_id)
        )
        boss_counts = {row.company_id: row.count for row in boss_counts_result}

        # Employee数を一括取得
        emp_counts_result = await db.execute(
            select(Employee.company_id, func.count(Employee.id).label("count"))
            .where(Employee.company_id.in_(company_ids))
            .group_by(Employee.company_id)
        )
        emp_counts = {row.company_id: row.count for row in emp_counts_result}

    company_responses = [
        CompanyResponse(
            id=company.id,
            name=company.name,
            status=company.status,
            created_at=company.created_at,
            updated_at=company.updated_at,
            boss_count=boss_counts.get(company.id, 0),
            employee_count=emp_counts.get(company.id, 0),
        )
        for company in companies
    ]

    return CompanyListResponse(
        companies=company_responses,
        total=len(company_responses),
    )


@router.patch(
    "/api/v1/system-admin/companies/{company_id}", response_model=CompanyResponse
)
async def update_company(
    company_id: UUID,
    data: CompanyUpdate,
    current_user: CurrentUser = Depends(require_role("system_admin")),
    db: AsyncSession = Depends(get_db),
):
    """企業を更新（ステータス変更など）"""
    result = await db.execute(select(Company).where(Company.id == company_id))
    company = result.scalar_one_or_none()
    if not company:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="企業が見つかりません"
        )

    if data.name is not None:
        company.name = data.name
    if data.status is not None:
        company.status = data.status

    await db.commit()
    await db.refresh(company)

    # Boss数とEmployee数を取得
    boss_count = (
        await db.scalar(
            select(func.count(Boss.id)).where(Boss.company_id == company.id)
        )
        or 0
    )
    emp_count = (
        await db.scalar(
            select(func.count(Employee.id)).where(Employee.company_id == company.id)
        )
        or 0
    )

    return CompanyResponse(
        id=company.id,
        name=company.name,
        status=company.status,
        created_at=company.created_at,
        updated_at=company.updated_at,
        boss_count=boss_count,
        employee_count=emp_count,
    )


# =============================================================================
# API - 企業新規登録（会社＋社長）
# =============================================================================
class CompanyCreateRequest(BaseModel):
    """会社＋社長 新規登録リクエスト"""

    company_name: str = Field(..., min_length=1, max_length=255, description="会社名")
    boss_name: str = Field(..., min_length=1, max_length=255, description="社長の名前")
    boss_email: EmailStr = Field(..., description="社長のメールアドレス")


class CompanyCreateResponse(BaseModel):
    """会社＋社長 登録レスポンス"""

    company_id: UUID
    company_name: str
    boss_id: UUID
    boss_email: str
    password_reset_link: str | None = None
    message: str


@router.post("/api/v1/system-admin/companies", response_model=CompanyCreateResponse)
async def create_company_with_boss(
    data: CompanyCreateRequest,
    current_user: CurrentUser = Depends(require_role("system_admin")),
    db: AsyncSession = Depends(get_db),
):
    """
    会社と社長を新規登録

    1. Firebaseユーザーを作成
    2. DBにCompanyレコードを作成
    3. DBにBossレコードを作成（firebase_uid紐付け）
    4. パスワードリセットリンクを生成
    """
    # 既存のメールアドレスをチェック
    existing_boss = await db.execute(
        select(Boss).where(Boss.email == data.boss_email)
    )
    if existing_boss.scalar_one_or_none():
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="このメールアドレスは既に登録されています",
        )

    try:
        # 1. Firebaseユーザーを作成
        try:
            firebase_user = auth.create_user(
                email=data.boss_email,
                display_name=data.boss_name,
                email_verified=False,
            )
            firebase_uid = firebase_user.uid
            logger.info(f"Firebase user created: {data.boss_email} ({firebase_uid})")
        except auth.EmailAlreadyExistsError:
            # Firebaseに既存ユーザーがいる場合はそのUIDを取得
            firebase_user = auth.get_user_by_email(data.boss_email)
            firebase_uid = firebase_user.uid
            logger.info(f"Firebase user already exists: {data.boss_email} ({firebase_uid})")

        # 2. Companyレコードを作成
        company = Company(name=data.company_name, status="active")
        db.add(company)
        await db.flush()  # IDを取得するためにflush

        # 3. Bossレコードを作成
        boss = Boss(
            company_id=company.id,
            firebase_uid=firebase_uid,
            name=data.boss_name,
            email=data.boss_email,
            notify_type="email",
            notify_target=data.boss_email,
        )
        db.add(boss)

        await db.commit()
        await db.refresh(company)
        await db.refresh(boss)

        # 4. パスワードリセットリンクを生成
        password_reset_link = None
        try:
            password_reset_link = auth.generate_password_reset_link(data.boss_email)
            logger.info(f"Password reset link generated for {data.boss_email}")
        except Exception as e:
            logger.warning(f"Failed to generate password reset link: {e}")

        return CompanyCreateResponse(
            company_id=company.id,
            company_name=company.name,
            boss_id=boss.id,
            boss_email=boss.email,
            password_reset_link=password_reset_link,
            message="会社と社長アカウントを登録しました。社長にパスワード設定リンクを送信してください。",
        )

    except Exception as e:
        await db.rollback()
        logger.error(f"Company creation failed: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"登録に失敗しました: {str(e)}",
        )
