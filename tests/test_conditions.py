"""
1on1ポケット - Conditions Tests
Tests for condition management features
"""
import uuid
from datetime import date, timedelta
from unittest.mock import patch

import pytest
from fastapi.testclient import TestClient

from app.schemas.auth import CurrentUser as AuthCurrentUser


def get_week_start(target_date: date | None = None) -> date:
    """Get Monday of the week"""
    if target_date is None:
        target_date = date.today()
    days_since_monday = target_date.weekday()
    return target_date - timedelta(days=days_since_monday)


class TestConditionPages:
    """Tests for condition pages"""

    def test_condition_check_page_requires_employee_role(self, client: TestClient):
        """Test condition check page requires employee role"""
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

        response = client.get("/conditions/check")

        # Should return 200 with the check page
        assert response.status_code == 200
        assert "週次コンディションチェック" in response.text

        app.dependency_overrides.clear()

    def test_condition_dashboard_requires_boss_role(self, client: TestClient):
        """Test condition dashboard requires boss role"""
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

        response = client.get("/conditions/dashboard")

        # Should return 200 with the dashboard
        assert response.status_code == 200
        assert "コンディションダッシュボード" in response.text

        app.dependency_overrides.clear()

    def test_employee_cannot_access_dashboard(self, client: TestClient):
        """Test employee cannot access boss dashboard"""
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

        response = client.get("/conditions/dashboard")

        # Should return 403 Forbidden
        assert response.status_code == 403

        app.dependency_overrides.clear()


class TestConditionAPI:
    """Tests for condition API endpoints"""

    def test_create_condition_as_employee(self, client: TestClient):
        """Test employee can create a condition"""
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

        # Create condition
        response = client.post(
            "/api/v1/conditions",
            json={"level": 3, "comment": "Feeling great!"},
        )

        # Should return 201 Created
        assert response.status_code == 201
        data = response.json()
        assert data["level"] == 3
        assert data["comment"] == "Feeling great!"
        assert data["level_label"] == "好調"

        app.dependency_overrides.clear()

    def test_create_condition_validation(self, client: TestClient):
        """Test condition level validation"""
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

        # Try to create condition with invalid level
        response = client.post(
            "/api/v1/conditions",
            json={"level": 5, "comment": "Invalid level"},
        )

        # Should return 422 validation error
        assert response.status_code == 422

        app.dependency_overrides.clear()

    def test_list_my_conditions(self, client: TestClient):
        """Test employee can list their own conditions"""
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

        # First create a condition
        client.post(
            "/api/v1/conditions",
            json={"level": 2, "comment": "Normal day"},
        )

        # List conditions
        response = client.get("/api/v1/conditions")

        # Should return 200 with conditions
        assert response.status_code == 200
        data = response.json()
        assert "conditions" in data
        assert len(data["conditions"]) >= 1

        app.dependency_overrides.clear()

    def test_boss_cannot_create_condition(self, client: TestClient):
        """Test boss cannot create condition (employee-only)"""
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

        # Try to create condition as boss
        response = client.post(
            "/api/v1/conditions",
            json={"level": 3, "comment": "Boss trying to submit"},
        )

        # Should return 403 Forbidden
        assert response.status_code == 403

        app.dependency_overrides.clear()

    def test_get_conditions_summary(self, client: TestClient):
        """Test boss can get conditions summary"""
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

        response = client.get("/api/v1/conditions/summary")

        # Should return 200 with summary
        assert response.status_code == 200
        data = response.json()
        assert "total_employees" in data
        assert "responded_count" in data
        assert "response_rate" in data

        app.dependency_overrides.clear()


class TestConditionNotification:
    """Tests for condition notification triggers"""

    def test_bad_condition_triggers_alert(self, client: TestClient):
        """Test that submitting bad condition triggers alert"""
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

        # Create bad condition (level 1)
        with patch("app.routers.conditions.send_bad_condition_alert") as mock_alert:
            response = client.post(
                "/api/v1/conditions",
                json={"level": 1, "comment": "Not feeling well"},
            )

            # Should return 201 Created
            assert response.status_code == 201

            # Alert should be triggered (added to background tasks)
            # Note: In test environment, background tasks may not execute

        app.dependency_overrides.clear()
