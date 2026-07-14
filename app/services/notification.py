"""
1on1ポケット - Notification Service
LINE Messaging API & SendGrid Email 通知サービス
"""
import logging
from typing import Any

import httpx

from app.config import settings

logger = logging.getLogger(__name__)


class NotificationError(Exception):
    """通知送信エラー"""

    pass


class LINENotificationService:
    """LINE Messaging API 通知サービス"""

    BASE_URL = "https://api.line.me/v2/bot/message/push"

    def __init__(self):
        self.access_token = settings.LINE_CHANNEL_ACCESS_TOKEN
        self.channel_secret = settings.LINE_CHANNEL_SECRET

    @property
    def is_configured(self) -> bool:
        """LINE APIが設定されているか"""
        return bool(self.access_token and self.channel_secret)

    async def send_message(self, user_id: str, message: str) -> bool:
        """
        LINEメッセージを送信

        Args:
            user_id: LINE User ID
            message: 送信メッセージ

        Returns:
            送信成功: True, 失敗: False
        """
        if not self.is_configured:
            logger.warning("LINE API is not configured")
            return False

        headers = {
            "Content-Type": "application/json",
            "Authorization": f"Bearer {self.access_token}",
        }

        payload = {
            "to": user_id,
            "messages": [{"type": "text", "text": message}],
        }

        try:
            async with httpx.AsyncClient() as client:
                response = await client.post(
                    self.BASE_URL,
                    json=payload,
                    headers=headers,
                    timeout=30.0,
                )
                if response.status_code == 200:
                    logger.info(f"LINE message sent to {user_id}")
                    return True
                else:
                    logger.error(
                        f"LINE API error: {response.status_code} - {response.text}"
                    )
                    return False
        except httpx.TimeoutException:
            logger.error("LINE API timeout")
            return False
        except Exception as e:
            logger.error(f"LINE API error: {e}")
            return False


class SendGridEmailService:
    """SendGrid メール通知サービス"""

    BASE_URL = "https://api.sendgrid.com/v3/mail/send"

    def __init__(self):
        self.api_key = settings.SENDGRID_API_KEY
        self.from_email = settings.SENDGRID_FROM_EMAIL
        self.from_name = settings.SENDGRID_FROM_NAME

    @property
    def is_configured(self) -> bool:
        """SendGrid APIが設定されているか"""
        return bool(self.api_key)

    async def send_email(
        self,
        to_email: str,
        subject: str,
        html_content: str,
        text_content: str | None = None,
    ) -> bool:
        """
        メールを送信

        Args:
            to_email: 送信先メールアドレス
            subject: 件名
            html_content: HTML本文
            text_content: テキスト本文（オプション）

        Returns:
            送信成功: True, 失敗: False
        """
        if not self.is_configured:
            logger.warning("SendGrid API is not configured")
            return False

        headers = {
            "Content-Type": "application/json",
            "Authorization": f"Bearer {self.api_key}",
        }

        content = [{"type": "text/html", "value": html_content}]
        if text_content:
            content.insert(0, {"type": "text/plain", "value": text_content})

        payload = {
            "personalizations": [{"to": [{"email": to_email}]}],
            "from": {"email": self.from_email, "name": self.from_name},
            "subject": subject,
            "content": content,
        }

        try:
            async with httpx.AsyncClient() as client:
                response = await client.post(
                    self.BASE_URL,
                    json=payload,
                    headers=headers,
                    timeout=30.0,
                )
                # SendGrid returns 202 for successful queue
                if response.status_code in (200, 202):
                    logger.info(f"Email sent to {to_email}")
                    return True
                else:
                    logger.error(
                        f"SendGrid API error: {response.status_code} - {response.text}"
                    )
                    return False
        except httpx.TimeoutException:
            logger.error("SendGrid API timeout")
            return False
        except Exception as e:
            logger.error(f"SendGrid API error: {e}")
            return False


class NotificationService:
    """統合通知サービス"""

    def __init__(self):
        self.line = LINENotificationService()
        self.email = SendGridEmailService()

    async def send_alert(
        self,
        boss_notify_type: str,
        boss_notify_target: str | None,
        boss_email: str,
        employee_name: str,
        condition_level: int,
        condition_comment: str | None = None,
    ) -> bool:
        """
        不調アラートを社長に送信

        Args:
            boss_notify_type: 通知タイプ（email/line）
            boss_notify_target: 通知先（LINE user ID or email）
            boss_email: 社長のメールアドレス（フォールバック用）
            employee_name: 社員名
            condition_level: コンディションレベル (1=不調, 2=普通, 3=好調)
            condition_comment: コンディションコメント

        Returns:
            送信成功: True, 失敗: False
        """
        # メッセージ作成
        level_text = {1: "不調", 2: "普通", 3: "好調"}.get(condition_level, "不明")
        emoji = {1: "😢", 2: "😐", 3: "😊"}.get(condition_level, "❓")

        message = f"""【1on1ポケット】コンディションアラート

{employee_name}さんのコンディションが「{level_text}」{emoji}です。

{f"コメント: {condition_comment}" if condition_comment else ""}

1on1の実施をご検討ください。
"""

        # 通知送信
        if boss_notify_type == "line" and boss_notify_target:
            result = await self.line.send_message(boss_notify_target, message.strip())
            if result:
                return True
            # LINE失敗時はメールにフォールバック
            logger.warning("LINE notification failed, falling back to email")

        # メール送信
        target_email = boss_notify_target if boss_notify_type == "email" else boss_email
        html_content = f"""
<div style="font-family: sans-serif; max-width: 600px; margin: 0 auto;">
    <h2 style="color: #dc3545;">コンディションアラート</h2>
    <p><strong>{employee_name}</strong>さんのコンディションが「<strong>{level_text}</strong>」{emoji}です。</p>
    {f'<p style="background: #f8f9fa; padding: 10px; border-radius: 4px;">コメント: {condition_comment}</p>' if condition_comment else ''}
    <p>1on1の実施をご検討ください。</p>
    <hr style="border: none; border-top: 1px solid #eee; margin: 20px 0;">
    <p style="color: #6c757d; font-size: 12px;">このメールは1on1ポケットから自動送信されています。</p>
</div>
"""
        return await self.email.send_email(
            to_email=target_email,
            subject=f"【1on1ポケット】{employee_name}さんのコンディションアラート",
            html_content=html_content,
            text_content=message.strip(),
        )

    async def send_reminder(
        self,
        employee_email: str,
        employee_name: str,
    ) -> bool:
        """
        週次コンディション入力リマインドを社員に送信

        Args:
            employee_email: 社員のメールアドレス
            employee_name: 社員名

        Returns:
            送信成功: True, 失敗: False
        """
        subject = "【1on1ポケット】今週のコンディションを入力してください"

        html_content = f"""
<div style="font-family: sans-serif; max-width: 600px; margin: 0 auto;">
    <h2 style="color: #0d6efd;">コンディション入力のお願い</h2>
    <p>{employee_name}さん、こんにちは。</p>
    <p>今週のコンディションの入力をお願いします。</p>
    <p>以下のリンクから入力できます：</p>
    <p>
        <a href="{settings.ALLOWED_ORIGINS.split(',')[0]}/conditions/check"
           style="display: inline-block; background: #0d6efd; color: white; padding: 10px 20px; text-decoration: none; border-radius: 4px;">
            コンディションを入力する
        </a>
    </p>
    <hr style="border: none; border-top: 1px solid #eee; margin: 20px 0;">
    <p style="color: #6c757d; font-size: 12px;">このメールは1on1ポケットから自動送信されています。</p>
</div>
"""

        text_content = f"""
【1on1ポケット】コンディション入力のお願い

{employee_name}さん、こんにちは。
今週のコンディションの入力をお願いします。

以下のリンクから入力できます：
{settings.ALLOWED_ORIGINS.split(',')[0]}/conditions/check
"""

        return await self.email.send_email(
            to_email=employee_email,
            subject=subject,
            html_content=html_content,
            text_content=text_content.strip(),
        )

    async def send_invitation(
        self,
        employee_email: str,
        employee_name: str,
        company_name: str,
        invitation_link: str,
    ) -> bool:
        """
        社員招待メールを送信

        Args:
            employee_email: 社員のメールアドレス
            employee_name: 社員名
            company_name: 会社名
            invitation_link: 招待リンク

        Returns:
            送信成功: True, 失敗: False
        """
        subject = f"【1on1ポケット】{company_name}への招待"

        html_content = f"""
<div style="font-family: sans-serif; max-width: 600px; margin: 0 auto;">
    <h2 style="color: #0d6efd;">{company_name}への招待</h2>
    <p>{employee_name}さん、こんにちは。</p>
    <p><strong>{company_name}</strong>から1on1ポケットへの招待が届いています。</p>
    <p>以下のリンクから登録を完了してください：</p>
    <p>
        <a href="{invitation_link}"
           style="display: inline-block; background: #198754; color: white; padding: 10px 20px; text-decoration: none; border-radius: 4px;">
            招待を承認する
        </a>
    </p>
    <p style="color: #6c757d; font-size: 12px;">このリンクは7日間有効です。</p>
    <hr style="border: none; border-top: 1px solid #eee; margin: 20px 0;">
    <p style="color: #6c757d; font-size: 12px;">このメールは1on1ポケットから自動送信されています。</p>
</div>
"""

        text_content = f"""
【1on1ポケット】{company_name}への招待

{employee_name}さん、こんにちは。
{company_name}から1on1ポケットへの招待が届いています。

以下のリンクから登録を完了してください：
{invitation_link}

このリンクは7日間有効です。
"""

        return await self.email.send_email(
            to_email=employee_email,
            subject=subject,
            html_content=html_content,
            text_content=text_content.strip(),
        )


def get_notification_service() -> NotificationService:
    """通知サービスインスタンスを取得"""
    return NotificationService()
