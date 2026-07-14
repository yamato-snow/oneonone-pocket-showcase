"""
1on1ポケット - Conditions Router
コンディション管理のエンドポイント
"""
import logging
from datetime import date, timedelta
from uuid import UUID

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Request
from fastapi.responses import HTMLResponse
from fastapi.templating import Jinja2Templates
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.models import Boss, Condition, Employee
from app.schemas.auth import CurrentUser
from app.schemas.condition import (
    ConditionCreate,
    ConditionListResponse,
    ConditionResponse,
    ConditionSummary,
    EmployeeCondition,
)
from app.config import settings
from app.services.auth_service import get_current_user, require_role
from app.services.notification import get_notification_service

logger = logging.getLogger(__name__)

router = APIRouter()
templates = Jinja2Templates(directory="app/templates")
templates.env.globals["settings"] = settings


def get_week_start(target_date: date | None = None) -> date:
    """指定日の週の月曜日を取得（デフォルトは今週）"""
    if target_date is None:
        target_date = date.today()
    # 月曜日を0とした場合の曜日番号
    days_since_monday = target_date.weekday()
    return target_date - timedelta(days=days_since_monday)


# =============================================================================
# ページ（HTMX）- 社員用
# =============================================================================
@router.get("/conditions/check", response_class=HTMLResponse)
async def condition_check_page(
    request: Request,
    current_user: CurrentUser = Depends(require_role("employee")),
    db: AsyncSession = Depends(get_db),
):
    """週次コンディションチェック画面（社員用）"""
    week_of = get_week_start()

    # 今週の回答を確認
    result = await db.execute(
        select(Condition).where(
            Condition.employee_id == current_user.id,
            Condition.week_of == week_of,
        )
    )
    existing_condition = result.scalar_one_or_none()

    return templates.TemplateResponse(
        request,
        "employee/condition_check.html",
        {
            "request": request,
            "current_user": current_user,
            "user": current_user,
            "week_of": week_of,
            "existing_condition": existing_condition,
        },
    )


# =============================================================================
# ページ（HTMX）- 社長用
# =============================================================================
@router.get("/conditions/dashboard", response_class=HTMLResponse)
async def conditions_dashboard_page(
    request: Request,
    current_user: CurrentUser = Depends(require_role("boss")),
    db: AsyncSession = Depends(get_db),
):
    """コンディションダッシュボード（社長用）"""
    week_of = get_week_start()

    # 自社の社員一覧を取得
    result = await db.execute(
        select(Employee).where(
            Employee.company_id == current_user.company_id,
            Employee.status == "active",
        )
    )
    employees = result.scalars().all()

    # 今週のコンディション一覧を取得
    result = await db.execute(
        select(Condition).where(
            Condition.employee_id.in_([e.id for e in employees]),
            Condition.week_of == week_of,
        )
    )
    conditions = {c.employee_id: c for c in result.scalars().all()}

    # 社員別コンディションデータを作成
    employee_conditions = []
    good_count = 0
    normal_count = 0
    bad_count = 0

    for emp in employees:
        cond = conditions.get(emp.id)
        if cond:
            if cond.level == 3:
                good_count += 1
            elif cond.level == 2:
                normal_count += 1
            elif cond.level == 1:
                bad_count += 1

            employee_conditions.append(
                EmployeeCondition(
                    employee_id=emp.id,
                    employee_name=emp.name,
                    level=cond.level,
                    level_label=cond.level_label,
                    comment=cond.comment,
                    week_of=cond.week_of,
                )
            )
        else:
            employee_conditions.append(
                EmployeeCondition(
                    employee_id=emp.id,
                    employee_name=emp.name,
                )
            )

    # サマリーを作成
    summary = ConditionSummary(
        total_employees=len(employees),
        responded_count=len(conditions),
        response_rate=len(conditions) / len(employees) * 100 if employees else 0,
        good_count=good_count,
        normal_count=normal_count,
        bad_count=bad_count,
    )

    return templates.TemplateResponse(
        request,
        "boss/conditions.html",
        {
            "request": request,
            "current_user": current_user,
            "user": current_user,
            "week_of": week_of,
            "summary": summary,
            "employee_conditions": employee_conditions,
        },
    )


# =============================================================================
# API - 社員用
# =============================================================================
async def send_bad_condition_alert(
    company_id: UUID,
    employee_name: str,
    condition_level: int,
    condition_comment: str | None,
):
    """不調アラートをバックグラウンドで送信"""
    from app.core.database import async_session_maker

    try:
        async with async_session_maker() as db:
            # 社長を取得
            result = await db.execute(
                select(Boss).where(Boss.company_id == company_id)
            )
            boss = result.scalar_one_or_none()

            if boss:
                notification_service = get_notification_service()
                await notification_service.send_alert(
                    boss_notify_type=boss.notify_type,
                    boss_notify_target=boss.notify_target,
                    boss_email=boss.email,
                    employee_name=employee_name,
                    condition_level=condition_level,
                    condition_comment=condition_comment,
                )
                logger.info(f"Sent bad condition alert for {employee_name} to {boss.email}")
    except Exception as e:
        logger.error(f"Failed to send bad condition alert: {e}")


@router.post("/api/v1/conditions", response_model=ConditionResponse, status_code=201)
async def create_condition(
    data: ConditionCreate,
    background_tasks: BackgroundTasks,
    current_user: CurrentUser = Depends(require_role("employee")),
    db: AsyncSession = Depends(get_db),
):
    """コンディションを登録（社員用）"""
    week_of = get_week_start()

    # 社員情報を取得
    result = await db.execute(
        select(Employee).where(Employee.id == current_user.id)
    )
    employee = result.scalar_one_or_none()
    employee_name = employee.name if employee else current_user.email

    # 今週既に回答済みか確認
    result = await db.execute(
        select(Condition).where(
            Condition.employee_id == current_user.id,
            Condition.week_of == week_of,
        )
    )
    existing = result.scalar_one_or_none()

    if existing:
        # 既存の回答を更新
        was_bad = existing.level == 1
        existing.level = data.level
        existing.comment = data.comment
        await db.commit()
        await db.refresh(existing)

        # 新たに不調になった場合のみアラート
        if data.level == 1 and not was_bad:
            background_tasks.add_task(
                send_bad_condition_alert,
                current_user.company_id,
                employee_name,
                data.level,
                data.comment,
            )

        return ConditionResponse(
            id=existing.id,
            employee_id=existing.employee_id,
            level=existing.level,
            comment=existing.comment,
            week_of=existing.week_of,
            level_label=existing.level_label,
            created_at=existing.created_at,
        )

    # 新規作成
    condition = Condition(
        employee_id=current_user.id,
        level=data.level,
        comment=data.comment,
        week_of=week_of,
    )
    db.add(condition)
    await db.commit()
    await db.refresh(condition)

    # 不調の場合はアラートを送信
    if data.level == 1:
        background_tasks.add_task(
            send_bad_condition_alert,
            current_user.company_id,
            employee_name,
            data.level,
            data.comment,
        )

    return ConditionResponse(
        id=condition.id,
        employee_id=condition.employee_id,
        level=condition.level,
        comment=condition.comment,
        week_of=condition.week_of,
        level_label=condition.level_label,
        created_at=condition.created_at,
    )


@router.get("/api/v1/conditions", response_model=ConditionListResponse)
async def list_my_conditions(
    current_user: CurrentUser = Depends(require_role("employee")),
    db: AsyncSession = Depends(get_db),
    limit: int = 12,
):
    """自分のコンディション履歴を取得（社員用）"""
    result = await db.execute(
        select(Condition)
        .where(Condition.employee_id == current_user.id)
        .order_by(Condition.week_of.desc())
        .limit(limit)
    )
    conditions = result.scalars().all()

    return ConditionListResponse(
        conditions=[
            ConditionResponse(
                id=c.id,
                employee_id=c.employee_id,
                level=c.level,
                comment=c.comment,
                week_of=c.week_of,
                level_label=c.level_label,
                created_at=c.created_at,
            )
            for c in conditions
        ],
        total=len(conditions),
    )


# =============================================================================
# API - 社長用
# =============================================================================
@router.get(
    "/api/v1/employees/{employee_id}/conditions",
    response_model=ConditionListResponse,
)
async def list_employee_conditions(
    employee_id: UUID,
    current_user: CurrentUser = Depends(require_role("boss")),
    db: AsyncSession = Depends(get_db),
    limit: int = 12,
):
    """社員のコンディション履歴を取得（社長用）"""
    # 社員が自社に所属しているか確認
    result = await db.execute(
        select(Employee).where(
            Employee.id == employee_id,
            Employee.company_id == current_user.company_id,
        )
    )
    employee = result.scalar_one_or_none()
    if not employee:
        raise HTTPException(status_code=404, detail="社員が見つかりません")

    # コンディション履歴を取得
    result = await db.execute(
        select(Condition)
        .where(Condition.employee_id == employee_id)
        .order_by(Condition.week_of.desc())
        .limit(limit)
    )
    conditions = result.scalars().all()

    return ConditionListResponse(
        conditions=[
            ConditionResponse(
                id=c.id,
                employee_id=c.employee_id,
                level=c.level,
                comment=c.comment,
                week_of=c.week_of,
                level_label=c.level_label,
                created_at=c.created_at,
            )
            for c in conditions
        ],
        total=len(conditions),
    )


@router.get("/api/v1/conditions/summary", response_model=ConditionSummary)
async def get_conditions_summary(
    current_user: CurrentUser = Depends(require_role("boss")),
    db: AsyncSession = Depends(get_db),
):
    """今週のコンディションサマリーを取得（社長用）"""
    week_of = get_week_start()

    # 自社の社員一覧を取得
    result = await db.execute(
        select(Employee).where(
            Employee.company_id == current_user.company_id,
            Employee.status == "active",
        )
    )
    employees = result.scalars().all()

    # 今週のコンディション一覧を取得
    result = await db.execute(
        select(Condition).where(
            Condition.employee_id.in_([e.id for e in employees]),
            Condition.week_of == week_of,
        )
    )
    conditions = list(result.scalars().all())

    good_count = sum(1 for c in conditions if c.level == 3)
    normal_count = sum(1 for c in conditions if c.level == 2)
    bad_count = sum(1 for c in conditions if c.level == 1)

    return ConditionSummary(
        total_employees=len(employees),
        responded_count=len(conditions),
        response_rate=len(conditions) / len(employees) * 100 if employees else 0,
        good_count=good_count,
        normal_count=normal_count,
        bad_count=bad_count,
    )
