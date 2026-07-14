"""
1on1ポケット - OneOnOnes Router
1on1管理のエンドポイント
"""
import json
from datetime import datetime
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.responses import HTMLResponse
from fastapi.templating import Jinja2Templates
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.models import Boss, Condition, Employee, OneOnOne
from app.schemas.auth import CurrentUser
from app.schemas.one_on_one import (
    AIQuestionResponse,
    OneOnOneCreate,
    OneOnOneListResponse,
    OneOnOneResponse,
    OneOnOneUpdate,
)
from app.config import settings
from app.services.ai_questions import generate_questions
from app.services.auth_service import get_current_user, require_role

router = APIRouter()
templates = Jinja2Templates(directory="app/templates")
templates.env.globals["settings"] = settings


# =============================================================================
# ページ（HTMX）- 社長用
# =============================================================================
@router.get("/one-on-ones", response_class=HTMLResponse)
async def one_on_ones_page(
    request: Request,
    current_user: CurrentUser = Depends(require_role("boss")),
    db: AsyncSession = Depends(get_db),
):
    """1on1履歴一覧ページ"""
    # 社長情報を取得
    result = await db.execute(
        select(Boss).where(Boss.id == current_user.id)
    )
    boss = result.scalar_one_or_none()
    if not boss:
        raise HTTPException(status_code=404, detail="社長情報が見つかりません")

    # 1on1履歴を取得
    result = await db.execute(
        select(OneOnOne, Employee)
        .join(Employee, OneOnOne.employee_id == Employee.id)
        .where(OneOnOne.boss_id == boss.id)
        .order_by(OneOnOne.created_at.desc())
        .limit(20)
    )
    one_on_ones_with_employees = result.all()

    return templates.TemplateResponse(
        request,
        "boss/one_on_one_history.html",
        {
            "request": request,
            "current_user": current_user,
            "user": current_user,
            "one_on_ones": one_on_ones_with_employees,
        },
    )


@router.get("/one-on-one/{employee_id}", response_class=HTMLResponse)
async def one_on_one_page(
    request: Request,
    employee_id: UUID,
    current_user: CurrentUser = Depends(require_role("boss")),
    db: AsyncSession = Depends(get_db),
):
    """1on1実施画面"""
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

    # 社長情報を取得
    result = await db.execute(
        select(Boss).where(Boss.id == current_user.id)
    )
    boss = result.scalar_one_or_none()
    if not boss:
        raise HTTPException(status_code=404, detail="社長情報が見つかりません")

    # 直近のコンディション履歴を取得
    result = await db.execute(
        select(Condition)
        .where(Condition.employee_id == employee_id)
        .order_by(Condition.week_of.desc())
        .limit(4)
    )
    recent_conditions = list(result.scalars().all())

    # 過去の1on1履歴を取得
    result = await db.execute(
        select(OneOnOne)
        .where(
            OneOnOne.boss_id == boss.id,
            OneOnOne.employee_id == employee_id,
        )
        .order_by(OneOnOne.created_at.desc())
        .limit(5)
    )
    past_one_on_ones = list(result.scalars().all())

    return templates.TemplateResponse(
        request,
        "boss/one_on_one.html",
        {
            "request": request,
            "current_user": current_user,
            "user": current_user,
            "employee": employee,
            "recent_conditions": recent_conditions,
            "past_one_on_ones": past_one_on_ones,
        },
    )


# =============================================================================
# API - 1on1 CRUD
# =============================================================================
@router.get("/api/v1/one-on-ones", response_model=OneOnOneListResponse)
async def list_one_on_ones(
    current_user: CurrentUser = Depends(require_role("boss")),
    db: AsyncSession = Depends(get_db),
    limit: int = 20,
):
    """1on1一覧を取得"""
    result = await db.execute(
        select(Boss).where(Boss.id == current_user.id)
    )
    boss = result.scalar_one_or_none()
    if not boss:
        raise HTTPException(status_code=404, detail="社長情報が見つかりません")

    result = await db.execute(
        select(OneOnOne, Employee)
        .join(Employee, OneOnOne.employee_id == Employee.id)
        .where(OneOnOne.boss_id == boss.id)
        .order_by(OneOnOne.created_at.desc())
        .limit(limit)
    )
    rows = result.all()

    return OneOnOneListResponse(
        one_on_ones=[
            OneOnOneResponse(
                id=oo.id,
                boss_id=oo.boss_id,
                employee_id=oo.employee_id,
                ai_questions=oo.ai_questions,
                memo=oo.memo,
                conducted_at=oo.conducted_at,
                created_at=oo.created_at,
                updated_at=oo.updated_at,
                employee_name=emp.name,
            )
            for oo, emp in rows
        ],
        total=len(rows),
    )


@router.post("/api/v1/one-on-ones", response_model=OneOnOneResponse, status_code=201)
async def create_one_on_one(
    data: OneOnOneCreate,
    current_user: CurrentUser = Depends(require_role("boss")),
    db: AsyncSession = Depends(get_db),
):
    """1on1を作成"""
    # 社長情報を取得
    result = await db.execute(
        select(Boss).where(Boss.id == current_user.id)
    )
    boss = result.scalar_one_or_none()
    if not boss:
        raise HTTPException(status_code=404, detail="社長情報が見つかりません")

    # 社員が自社に所属しているか確認
    result = await db.execute(
        select(Employee).where(
            Employee.id == data.employee_id,
            Employee.company_id == current_user.company_id,
        )
    )
    employee = result.scalar_one_or_none()
    if not employee:
        raise HTTPException(status_code=404, detail="社員が見つかりません")

    one_on_one = OneOnOne(
        boss_id=boss.id,
        employee_id=data.employee_id,
        memo=data.memo,
        conducted_at=datetime.now(),
    )
    db.add(one_on_one)
    await db.commit()
    await db.refresh(one_on_one)

    return OneOnOneResponse(
        id=one_on_one.id,
        boss_id=one_on_one.boss_id,
        employee_id=one_on_one.employee_id,
        ai_questions=one_on_one.ai_questions,
        memo=one_on_one.memo,
        conducted_at=one_on_one.conducted_at,
        created_at=one_on_one.created_at,
        updated_at=one_on_one.updated_at,
        employee_name=employee.name,
    )


@router.get("/api/v1/one-on-ones/{one_on_one_id}", response_model=OneOnOneResponse)
async def get_one_on_one(
    one_on_one_id: UUID,
    current_user: CurrentUser = Depends(require_role("boss")),
    db: AsyncSession = Depends(get_db),
):
    """1on1詳細を取得"""
    result = await db.execute(
        select(Boss).where(Boss.id == current_user.id)
    )
    boss = result.scalar_one_or_none()
    if not boss:
        raise HTTPException(status_code=404, detail="社長情報が見つかりません")

    result = await db.execute(
        select(OneOnOne, Employee)
        .join(Employee, OneOnOne.employee_id == Employee.id)
        .where(
            OneOnOne.id == one_on_one_id,
            OneOnOne.boss_id == boss.id,
        )
    )
    row = result.first()
    if not row:
        raise HTTPException(status_code=404, detail="1on1が見つかりません")

    oo, emp = row
    return OneOnOneResponse(
        id=oo.id,
        boss_id=oo.boss_id,
        employee_id=oo.employee_id,
        ai_questions=oo.ai_questions,
        memo=oo.memo,
        conducted_at=oo.conducted_at,
        created_at=oo.created_at,
        updated_at=oo.updated_at,
        employee_name=emp.name,
    )


@router.patch("/api/v1/one-on-ones/{one_on_one_id}", response_model=OneOnOneResponse)
async def update_one_on_one(
    one_on_one_id: UUID,
    data: OneOnOneUpdate,
    current_user: CurrentUser = Depends(require_role("boss")),
    db: AsyncSession = Depends(get_db),
):
    """1on1を更新（メモ保存）"""
    result = await db.execute(
        select(Boss).where(Boss.id == current_user.id)
    )
    boss = result.scalar_one_or_none()
    if not boss:
        raise HTTPException(status_code=404, detail="社長情報が見つかりません")

    result = await db.execute(
        select(OneOnOne, Employee)
        .join(Employee, OneOnOne.employee_id == Employee.id)
        .where(
            OneOnOne.id == one_on_one_id,
            OneOnOne.boss_id == boss.id,
        )
    )
    row = result.first()
    if not row:
        raise HTTPException(status_code=404, detail="1on1が見つかりません")

    oo, emp = row

    if data.memo is not None:
        oo.memo = data.memo
    if data.ai_questions is not None:
        oo.ai_questions = data.ai_questions
    if data.conducted_at is not None:
        oo.conducted_at = data.conducted_at

    await db.commit()
    await db.refresh(oo)

    return OneOnOneResponse(
        id=oo.id,
        boss_id=oo.boss_id,
        employee_id=oo.employee_id,
        ai_questions=oo.ai_questions,
        memo=oo.memo,
        conducted_at=oo.conducted_at,
        created_at=oo.created_at,
        updated_at=oo.updated_at,
        employee_name=emp.name,
    )


# =============================================================================
# API - AI質問提案
# =============================================================================
@router.post(
    "/api/v1/one-on-ones/ai-questions",
    response_model=AIQuestionResponse,
)
async def generate_ai_questions(
    employee_id: UUID,
    current_user: CurrentUser = Depends(require_role("boss")),
    db: AsyncSession = Depends(get_db),
):
    """AI質問を生成"""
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

    # 直近のコンディション履歴を取得
    result = await db.execute(
        select(Condition)
        .where(Condition.employee_id == employee_id)
        .order_by(Condition.week_of.desc())
        .limit(4)
    )
    recent_conditions = list(result.scalars().all())

    # AI質問を生成
    ai_result = await generate_questions(employee, recent_conditions)

    return AIQuestionResponse(
        questions=ai_result["questions"],
        context=ai_result.get("context"),
    )


@router.post(
    "/api/v1/one-on-ones/{one_on_one_id}/ai-questions",
    response_model=AIQuestionResponse,
)
async def generate_ai_questions_for_one_on_one(
    one_on_one_id: UUID,
    current_user: CurrentUser = Depends(require_role("boss")),
    db: AsyncSession = Depends(get_db),
):
    """既存の1on1にAI質問を生成して保存"""
    result = await db.execute(
        select(Boss).where(Boss.id == current_user.id)
    )
    boss = result.scalar_one_or_none()
    if not boss:
        raise HTTPException(status_code=404, detail="社長情報が見つかりません")

    result = await db.execute(
        select(OneOnOne, Employee)
        .join(Employee, OneOnOne.employee_id == Employee.id)
        .where(
            OneOnOne.id == one_on_one_id,
            OneOnOne.boss_id == boss.id,
        )
    )
    row = result.first()
    if not row:
        raise HTTPException(status_code=404, detail="1on1が見つかりません")

    oo, employee = row

    # 直近のコンディション履歴を取得
    result = await db.execute(
        select(Condition)
        .where(Condition.employee_id == employee.id)
        .order_by(Condition.week_of.desc())
        .limit(4)
    )
    recent_conditions = list(result.scalars().all())

    # AI質問を生成
    ai_result = await generate_questions(employee, recent_conditions)

    # 1on1に保存
    oo.ai_questions = json.dumps(ai_result, ensure_ascii=False)
    await db.commit()

    return AIQuestionResponse(
        questions=ai_result["questions"],
        context=ai_result.get("context"),
    )
