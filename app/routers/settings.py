"""
1on1ポケット - Settings Router
通知設定などのエンドポイント
"""
from fastapi import APIRouter, Depends, Request
from fastapi.responses import HTMLResponse
from fastapi.templating import Jinja2Templates
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.models import Boss
from app.schemas.auth import CurrentUser
from app.schemas.settings import (
    NotificationSettingsResponse,
    NotificationSettingsUpdate,
    TestNotificationRequest,
    TestNotificationResponse,
)
from app.config import settings
from app.services.auth_service import require_role
from app.services.notification import get_notification_service

router = APIRouter()
templates = Jinja2Templates(directory="app/templates")
templates.env.globals["settings"] = settings


# =============================================================================
# ページ（HTMX）- 社長用
# =============================================================================
@router.get("/settings", response_class=HTMLResponse)
async def settings_page(
    request: Request,
    current_user: CurrentUser = Depends(require_role("boss")),
    db: AsyncSession = Depends(get_db),
):
    """設定画面"""
    # 社長情報を取得
    result = await db.execute(select(Boss).where(Boss.id == current_user.id))
    boss = result.scalar_one_or_none()

    # 通知サービスの設定状況
    notification_service = get_notification_service()

    return templates.TemplateResponse(
        request,
        "boss/settings.html",
        {
            "request": request,
            "current_user": current_user,
            "user": current_user,
            "boss": boss,
            "line_configured": notification_service.line.is_configured,
            "email_configured": notification_service.email.is_configured,
        },
    )


# =============================================================================
# API - 通知設定
# =============================================================================
@router.get("/api/v1/settings/notifications", response_model=NotificationSettingsResponse)
async def get_notification_settings(
    current_user: CurrentUser = Depends(require_role("boss")),
    db: AsyncSession = Depends(get_db),
):
    """通知設定を取得"""
    result = await db.execute(select(Boss).where(Boss.id == current_user.id))
    boss = result.scalar_one_or_none()

    notification_service = get_notification_service()

    return NotificationSettingsResponse(
        notify_type=boss.notify_type if boss else "email",
        notify_target=boss.notify_target if boss else None,
        email=boss.email if boss else current_user.email,
        line_configured=notification_service.line.is_configured,
        email_configured=notification_service.email.is_configured,
    )


@router.patch("/api/v1/settings/notifications", response_model=NotificationSettingsResponse)
async def update_notification_settings(
    data: NotificationSettingsUpdate,
    current_user: CurrentUser = Depends(require_role("boss")),
    db: AsyncSession = Depends(get_db),
):
    """通知設定を更新"""
    result = await db.execute(select(Boss).where(Boss.id == current_user.id))
    boss = result.scalar_one_or_none()

    if boss:
        boss.notify_type = data.notify_type
        boss.notify_target = data.notify_target
        await db.commit()
        await db.refresh(boss)

    notification_service = get_notification_service()

    return NotificationSettingsResponse(
        notify_type=boss.notify_type if boss else "email",
        notify_target=boss.notify_target if boss else None,
        email=boss.email if boss else current_user.email,
        line_configured=notification_service.line.is_configured,
        email_configured=notification_service.email.is_configured,
    )


@router.post("/api/v1/settings/notifications/test", response_model=TestNotificationResponse)
async def test_notification(
    data: TestNotificationRequest,
    current_user: CurrentUser = Depends(require_role("boss")),
    db: AsyncSession = Depends(get_db),
):
    """テスト通知を送信"""
    result = await db.execute(select(Boss).where(Boss.id == current_user.id))
    boss = result.scalar_one_or_none()

    notification_service = get_notification_service()

    if data.type == "line":
        if not notification_service.line.is_configured:
            return TestNotificationResponse(
                success=False,
                message="LINE通知が設定されていません",
            )
        if not boss or not boss.notify_target:
            return TestNotificationResponse(
                success=False,
                message="LINE User IDが設定されていません",
            )
        success = await notification_service.line.send_message(
            boss.notify_target,
            "【1on1ポケット】テスト通知です。通知設定が正しく動作しています。",
        )
    else:
        if not notification_service.email.is_configured:
            return TestNotificationResponse(
                success=False,
                message="メール通知が設定されていません",
            )
        target_email = boss.notify_target if boss and boss.notify_target else current_user.email
        success = await notification_service.email.send_email(
            to_email=target_email,
            subject="【1on1ポケット】テスト通知",
            html_content="<p>テスト通知です。通知設定が正しく動作しています。</p>",
            text_content="テスト通知です。通知設定が正しく動作しています。",
        )

    if success:
        return TestNotificationResponse(
            success=True,
            message="テスト通知を送信しました",
        )
    else:
        return TestNotificationResponse(
            success=False,
            message="通知の送信に失敗しました。設定を確認してください",
        )
