"""
1on1ポケット - Employees Router
社員管理のエンドポイント
"""
from datetime import datetime
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Request, status
from fastapi.responses import HTMLResponse
from fastapi.templating import Jinja2Templates
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from firebase_admin import auth

from app.core.database import get_db
from app.models import Company, Employee
from app.schemas.auth import CurrentUser
from app.schemas.employee import (
    EmployeeCreate,
    EmployeeListResponse,
    EmployeeResponse,
    EmployeeUpdate,
)
from app.config import settings
from app.services.auth_service import (
    create_firebase_user,
    delete_firebase_user,
    get_current_user,
    require_role,
)

import logging

logger = logging.getLogger(__name__)

router = APIRouter()
templates = Jinja2Templates(directory="app/templates")
templates.env.globals["settings"] = settings


# =============================================================================
# ページ（HTMX）
# =============================================================================
@router.get("/employees", response_class=HTMLResponse)
async def employees_page(
    request: Request,
    current_user: CurrentUser = Depends(require_role("boss")),
):
    """社員一覧ページ"""
    return templates.TemplateResponse(
        request,
        "boss/employees.html",
        {"request": request, "current_user": current_user, "user": current_user},
    )


@router.get("/employees/new", response_class=HTMLResponse)
async def new_employee_page(
    request: Request,
    current_user: CurrentUser = Depends(require_role("boss")),
):
    """社員登録ページ"""
    return templates.TemplateResponse(
        request,
        "boss/employee_form.html",
        {"request": request, "current_user": current_user, "user": current_user, "employee": None},
    )


@router.get("/employees/{employee_id}/edit", response_class=HTMLResponse)
async def edit_employee_page(
    request: Request,
    employee_id: UUID,
    current_user: CurrentUser = Depends(require_role("boss")),
    db: AsyncSession = Depends(get_db),
):
    """社員編集ページ"""
    result = await db.execute(
        select(Employee).where(
            Employee.id == employee_id,
            Employee.company_id == current_user.company_id,
        )
    )
    employee = result.scalar_one_or_none()
    if not employee:
        raise HTTPException(status_code=404, detail="社員が見つかりません")

    return templates.TemplateResponse(
        request,
        "boss/employee_form.html",
        {"request": request, "current_user": current_user, "user": current_user, "employee": employee},
    )


# =============================================================================
# API
# =============================================================================
@router.get("/api/v1/employees", response_model=EmployeeListResponse)
async def list_employees(
    current_user: CurrentUser = Depends(require_role("boss")),
    db: AsyncSession = Depends(get_db),
):
    """社員一覧を取得"""
    result = await db.execute(
        select(Employee)
        .where(Employee.company_id == current_user.company_id)
        .order_by(Employee.created_at.desc())
    )
    employees = result.scalars().all()

    # Employeeモデルをレスポンス用に変換
    employee_responses = [
        EmployeeResponse(
            id=e.id,
            company_id=e.company_id,
            name=e.name,
            email=e.email,
            status=e.status,
            invited_at=e.invited_at,
            joined_at=e.joined_at,
            created_at=e.created_at,
            updated_at=e.updated_at,
        )
        for e in employees
    ]

    return EmployeeListResponse(
        employees=employee_responses,
        total=len(employee_responses),
    )


@router.get("/api/v1/employees/{employee_id}", response_model=EmployeeResponse)
async def get_employee(
    employee_id: UUID,
    current_user: CurrentUser = Depends(require_role("boss")),
    db: AsyncSession = Depends(get_db),
):
    """社員詳細を取得"""
    result = await db.execute(
        select(Employee).where(
            Employee.id == employee_id,
            Employee.company_id == current_user.company_id,
        )
    )
    employee = result.scalar_one_or_none()
    if not employee:
        raise HTTPException(status_code=404, detail="社員が見つかりません")

    return EmployeeResponse(
        id=employee.id,
        company_id=employee.company_id,
        name=employee.name,
        email=employee.email,
        status=employee.status,
        invited_at=employee.invited_at,
        joined_at=employee.joined_at,
        created_at=employee.created_at,
        updated_at=employee.updated_at,
    )


@router.post("/api/v1/employees", response_model=EmployeeResponse, status_code=201)
async def create_employee(
    data: EmployeeCreate,
    current_user: CurrentUser = Depends(require_role("boss")),
    db: AsyncSession = Depends(get_db),
):
    """社員を登録（招待）"""
    # メールアドレスの重複チェック
    result = await db.execute(
        select(func.count()).where(Employee.email == data.email)
    )
    if result.scalar() > 0:
        raise HTTPException(
            status_code=400,
            detail="このメールアドレスは既に登録されています",
        )

    # Firebaseユーザーを作成
    try:
        firebase_user = auth.create_user(
            email=data.email,
            display_name=data.name,
            email_verified=False,
        )
        firebase_uid = firebase_user.uid
        logger.info(f"Firebase user created: {data.email} ({firebase_uid})")
    except auth.EmailAlreadyExistsError:
        # Firebaseに既存ユーザーがいる場合はそのUIDを取得
        firebase_user = auth.get_user_by_email(data.email)
        firebase_uid = firebase_user.uid
        logger.info(f"Firebase user already exists: {data.email} ({firebase_uid})")

    # 社員を作成（招待状態）
    employee = Employee(
        company_id=current_user.company_id,
        firebase_uid=firebase_uid,
        name=data.name,
        email=data.email,
        status="invited",
        invited_at=datetime.now(),
    )
    db.add(employee)
    await db.commit()
    await db.refresh(employee)

    # パスワードリセットリンクを生成
    password_reset_link = None
    try:
        password_reset_link = auth.generate_password_reset_link(data.email)
        logger.info(f"Password reset link generated for {data.email}")
    except Exception as e:
        logger.warning(f"Failed to generate password reset link: {e}")

    return EmployeeResponse(
        id=employee.id,
        company_id=employee.company_id,
        name=employee.name,
        email=employee.email,
        status=employee.status,
        invited_at=employee.invited_at,
        joined_at=employee.joined_at,
        created_at=employee.created_at,
        updated_at=employee.updated_at,
        password_reset_link=password_reset_link,
    )


@router.patch("/api/v1/employees/{employee_id}", response_model=EmployeeResponse)
async def update_employee(
    employee_id: UUID,
    data: EmployeeUpdate,
    current_user: CurrentUser = Depends(require_role("boss")),
    db: AsyncSession = Depends(get_db),
):
    """社員を更新"""
    result = await db.execute(
        select(Employee).where(
            Employee.id == employee_id,
            Employee.company_id == current_user.company_id,
        )
    )
    employee = result.scalar_one_or_none()
    if not employee:
        raise HTTPException(status_code=404, detail="社員が見つかりません")

    # 更新
    if data.name is not None:
        employee.name = data.name
    if data.email is not None:
        # メールアドレスの重複チェック
        result = await db.execute(
            select(func.count()).where(
                Employee.email == data.email,
                Employee.id != employee_id,
            )
        )
        if result.scalar() > 0:
            raise HTTPException(
                status_code=400,
                detail="このメールアドレスは既に登録されています",
            )
        employee.email = data.email
    if data.status is not None:
        employee.status = data.status

    await db.commit()
    await db.refresh(employee)

    return EmployeeResponse(
        id=employee.id,
        company_id=employee.company_id,
        name=employee.name,
        email=employee.email,
        status=employee.status,
        invited_at=employee.invited_at,
        joined_at=employee.joined_at,
        created_at=employee.created_at,
        updated_at=employee.updated_at,
    )


@router.delete("/api/v1/employees/{employee_id}", status_code=204)
async def delete_employee(
    employee_id: UUID,
    current_user: CurrentUser = Depends(require_role("boss")),
    db: AsyncSession = Depends(get_db),
):
    """社員を削除"""
    result = await db.execute(
        select(Employee).where(
            Employee.id == employee_id,
            Employee.company_id == current_user.company_id,
        )
    )
    employee = result.scalar_one_or_none()
    if not employee:
        raise HTTPException(status_code=404, detail="社員が見つかりません")

    # Firebaseユーザーも削除
    if employee.firebase_uid:
        await delete_firebase_user(employee.firebase_uid)

    await db.delete(employee)
    await db.commit()


@router.post("/api/v1/employees/{employee_id}/resend-invite")
async def resend_invite(
    employee_id: UUID,
    current_user: CurrentUser = Depends(require_role("boss")),
    db: AsyncSession = Depends(get_db),
):
    """招待メールを再送信"""
    result = await db.execute(
        select(Employee).where(
            Employee.id == employee_id,
            Employee.company_id == current_user.company_id,
            Employee.status == "invited",
        )
    )
    employee = result.scalar_one_or_none()
    if not employee:
        raise HTTPException(status_code=404, detail="招待中の社員が見つかりません")

    # パスワードリセットリンクを再生成（Firebaseが自動でメール送信）
    try:
        password_reset_link = auth.generate_password_reset_link(employee.email)
        logger.info(f"Password reset link regenerated for {employee.email}")
    except Exception as e:
        logger.error(f"Failed to generate password reset link: {e}")
        raise HTTPException(
            status_code=500,
            detail="招待メールの送信に失敗しました。しばらく待ってから再試行してください。"
        )

    # 招待日時を更新
    employee.invited_at = datetime.now()
    await db.commit()

    return {"message": "招待メールを再送信しました", "password_reset_link": password_reset_link}
