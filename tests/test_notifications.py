"""
1on1ポケット - Notification Tests
Tests for notification service
"""
import uuid
from unittest.mock import AsyncMock, patch

import pytest
from fastapi.testclient import TestClient

from app.schemas.auth import CurrentUser as AuthCurrentUser


class TestNotificationService:
    """Tests for notification service"""

    @pytest.mark.asyncio
    async def test_line_service_not_configured(self):
        """Test LINE service reports not configured when credentials missing"""
        with patch("app.services.notification.settings") as mock_settings:
            mock_settings.LINE_CHANNEL_ACCESS_TOKEN = ""
            mock_settings.LINE_CHANNEL_SECRET = ""

            from app.services.notification import LINENotificationService

            service = LINENotificationService()
            assert not service.is_configured

    @pytest.mark.asyncio
    async def test_sendgrid_service_not_configured(self):
        """Test SendGrid service reports not configured when API key missing"""
        with patch("app.services.notification.settings") as mock_settings:
            mock_settings.SENDGRID_API_KEY = ""

            from app.services.notification import SendGridEmailService

            service = SendGridEmailService()
            assert not service.is_configured

    @pytest.mark.asyncio
    async def test_send_alert_with_email(self):
        """Test send_alert sends email notification"""
        from app.services.notification import NotificationService

        service = NotificationService()

        with patch.object(service.email, "send_email", new_callable=AsyncMock) as mock_send:
            mock_send.return_value = True

            result = await service.send_alert(
                boss_notify_type="email",
                boss_notify_target="boss@example.com",
                boss_email="boss@example.com",
                employee_name="Test Employee",
                condition_level=1,
                condition_comment="Not feeling well",
            )

            # Email should be sent
            mock_send.assert_called_once()
            assert result is True

    @pytest.mark.asyncio
    async def test_send_alert_with_line(self):
        """Test send_alert sends LINE notification"""
        from app.services.notification import NotificationService

        service = NotificationService()

        with patch.object(service.line, "send_message", new_callable=AsyncMock) as mock_send:
            mock_send.return_value = True

            result = await service.send_alert(
                boss_notify_type="line",
                boss_notify_target="U1234567890",
                boss_email="boss@example.com",
                employee_name="Test Employee",
                condition_level=1,
                condition_comment="Not feeling well",
            )

            # LINE should be sent
            mock_send.assert_called_once()
            assert result is True

    @pytest.mark.asyncio
    async def test_send_alert_line_fallback_to_email(self):
        """Test send_alert falls back to email when LINE fails"""
        from app.services.notification import NotificationService

        service = NotificationService()

        with (
            patch.object(service.line, "send_message", new_callable=AsyncMock) as mock_line,
            patch.object(service.email, "send_email", new_callable=AsyncMock) as mock_email,
        ):
            mock_line.return_value = False  # LINE fails
            mock_email.return_value = True  # Email succeeds

            result = await service.send_alert(
                boss_notify_type="line",
                boss_notify_target="U1234567890",
                boss_email="boss@example.com",
                employee_name="Test Employee",
                condition_level=1,
                condition_comment="Not feeling well",
            )

            # Both should be called (LINE first, then email fallback)
            mock_line.assert_called_once()
            mock_email.assert_called_once()
            assert result is True

    @pytest.mark.asyncio
    async def test_send_reminder(self):
        """Test send_reminder sends email"""
        from app.services.notification import NotificationService

        service = NotificationService()

        with patch.object(service.email, "send_email", new_callable=AsyncMock) as mock_send:
            mock_send.return_value = True

            result = await service.send_reminder(
                employee_email="employee@example.com",
                employee_name="Test Employee",
            )

            mock_send.assert_called_once()
            assert result is True

    @pytest.mark.asyncio
    async def test_send_invitation(self):
        """Test send_invitation sends email"""
        from app.services.notification import NotificationService

        service = NotificationService()

        with patch.object(service.email, "send_email", new_callable=AsyncMock) as mock_send:
            mock_send.return_value = True

            result = await service.send_invitation(
                employee_email="new_employee@example.com",
                employee_name="New Employee",
                company_name="Test Company",
                invitation_link="https://example.com/invite/abc123",
            )

            mock_send.assert_called_once()
            assert result is True


class TestSettingsAPI:
    """Tests for settings API endpoints"""

    def test_settings_page_requires_boss_role(self, client: TestClient):
        """Test settings page requires boss role"""
        from app.main import app
        from app.services.auth_service import get_current_user

        # Create a mock boss user
        company_id = uuid.uuid4()
        boss_id = uuid.uuid4()
        mock_boss = AuthCurrentUser(
            id=boss_id,
            email="boss@example.com",
            name="Test Boss",
            role="boss",
            company_id=company_id,
            firebase_uid="test-firebase-uid-boss",
        )

        app.dependency_overrides[get_current_user] = lambda: mock_boss

        response = client.get("/settings")

        # Should return 200 with the settings page
        assert response.status_code == 200
        assert "設定" in response.text

        app.dependency_overrides.clear()

    def test_employee_cannot_access_settings(self, client: TestClient):
        """Test employee cannot access settings"""
        from app.main import app
        from app.services.auth_service import get_current_user

        # Create a mock employee user
        company_id = uuid.uuid4()
        employee_id = uuid.uuid4()
        mock_employee = AuthCurrentUser(
            id=employee_id,
            email="employee@example.com",
            name="Test Employee",
            role="employee",
            company_id=company_id,
            firebase_uid="test-firebase-uid-employee",
        )

        app.dependency_overrides[get_current_user] = lambda: mock_employee

        response = client.get("/settings")

        # Should return 403 Forbidden
        assert response.status_code == 403

        app.dependency_overrides.clear()

    def test_get_notification_settings(self, client: TestClient):
        """Test get notification settings"""
        from app.main import app
        from app.services.auth_service import get_current_user

        # Create a mock boss user
        company_id = uuid.uuid4()
        boss_id = uuid.uuid4()
        mock_boss = AuthCurrentUser(
            id=boss_id,
            email="boss@example.com",
            name="Test Boss",
            role="boss",
            company_id=company_id,
            firebase_uid="test-firebase-uid-boss",
        )

        app.dependency_overrides[get_current_user] = lambda: mock_boss

        response = client.get("/api/v1/settings/notifications")

        # Should return 200 with settings
        assert response.status_code == 200
        data = response.json()
        assert "notify_type" in data
        assert "line_configured" in data
        assert "email_configured" in data

        app.dependency_overrides.clear()

    def test_update_notification_settings(self, client: TestClient):
        """Test update notification settings"""
        from app.main import app
        from app.services.auth_service import get_current_user

        # Create a mock boss user
        company_id = uuid.uuid4()
        boss_id = uuid.uuid4()
        mock_boss = AuthCurrentUser(
            id=boss_id,
            email="boss@example.com",
            name="Test Boss",
            role="boss",
            company_id=company_id,
            firebase_uid="test-firebase-uid-boss",
        )

        app.dependency_overrides[get_current_user] = lambda: mock_boss

        response = client.patch(
            "/api/v1/settings/notifications",
            json={"notify_type": "email", "notify_target": "other@example.com"},
        )

        # Should return 200
        assert response.status_code == 200
        data = response.json()
        assert data["notify_type"] == "email"

        app.dependency_overrides.clear()
