"""
1on1ポケット - Employee Portal Router
従業員向けエンドポイント（ダッシュボード、1on1履歴閲覧）
"""
from datetime import date, timedelta
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.responses import HTMLResponse
from fastapi.templating import Jinja2Templates
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import settings
from app.core.database import get_db
from app.models import Boss, Condition, OneOnOne
from app.schemas.auth import CurrentUser
from app.services.auth_service import require_role

router = APIRouter()
templates = Jinja2Templates(directory="app/templates")
templates.env.globals["settings"] = settings


def get_week_start(target_date: date | None = None) -> date:
    """指定日の週の月曜日を取得"""
    if target_date is None:
        target_date = date.today()
    days_since_monday = target_date.weekday()
    return target_date - timedelta(days=days_since_monday)


# =============================================================================
# ページ（HTMX）- 従業員用
# =============================================================================
@router.get("/employee/dashboard", response_class=HTMLResponse)
async def employee_dashboard(
    request: Request,
    current_user: CurrentUser = Depends(require_role("employee")),
    db: AsyncSession = Depends(get_db),
):
    """従業員ダッシュボード"""
    # 自分のコンディション履歴を取得（直近12週）
    conditions_result = await db.execute(
        select(Condition)
        .where(Condition.employee_id == current_user.id)
        .order_by(Condition.week_of.desc())
        .limit(12)
    )
    conditions = conditions_result.scalars().all()

    # 今週のコンディション確認
    week_of = get_week_start()
    this_week_condition = next(
        (c for c in conditions if c.week_of == week_of), None
    )

    # 自分の1on1履歴を取得（直近5件）
    one_on_ones_result = await db.execute(
        select(OneOnOne, Boss)
        .join(Boss, OneOnOne.boss_id == Boss.id)
        .where(OneOnOne.employee_id == current_user.id)
        .order_by(OneOnOne.created_at.desc())
        .limit(5)
    )
    one_on_ones = one_on_ones_result.all()

    return templates.TemplateResponse(
        request,
        "employee/dashboard.html",
        {
            "request": request,
            "current_user": current_user,
            "user": current_user,
            "conditions": list(conditions)[:4],  # 直近4週分
            "this_week_condition": this_week_condition,
            "week_of": week_of,
            "one_on_ones": one_on_ones,
        },
    )


@router.get("/employee/one-on-ones", response_class=HTMLResponse)
async def employee_one_on_one_history(
    request: Request,
    current_user: CurrentUser = Depends(require_role("employee")),
    db: AsyncSession = Depends(get_db),
):
    """従業員の1on1履歴一覧"""
    result = await db.execute(
        select(OneOnOne, Boss)
        .join(Boss, OneOnOne.boss_id == Boss.id)
        .where(OneOnOne.employee_id == current_user.id)
        .order_by(OneOnOne.created_at.desc())
        .limit(20)
    )
    one_on_ones = result.all()

    return templates.TemplateResponse(
        request,
        "employee/one_on_one_history.html",
        {
            "request": request,
            "current_user": current_user,
            "user": current_user,
            "one_on_ones": one_on_ones,
        },
    )


@router.get("/employee/one-on-ones/{one_on_one_id}", response_class=HTMLResponse)
async def employee_one_on_one_detail(
    request: Request,
    one_on_one_id: UUID,
    current_user: CurrentUser = Depends(require_role("employee")),
    db: AsyncSession = Depends(get_db),
):
    """1on1詳細表示（従業員用）"""
    result = await db.execute(
        select(OneOnOne, Boss)
        .join(Boss, OneOnOne.boss_id == Boss.id)
        .where(
            OneOnOne.id == one_on_one_id,
            OneOnOne.employee_id == current_user.id,  # 自分の1on1のみ閲覧可能
        )
    )
    row = result.first()
    if not row:
        raise HTTPException(status_code=404, detail="1on1が見つかりません")

    one_on_one, boss = row

    return templates.TemplateResponse(
        request,
        "employee/one_on_one_detail.html",
        {
            "request": request,
            "current_user": current_user,
            "user": current_user,
            "one_on_one": one_on_one,
            "boss": boss,
        },
    )
