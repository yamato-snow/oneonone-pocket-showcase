"""
1on1ポケット - OneOnOne Tests
Tests for 1on1 management features
"""
import uuid
from unittest.mock import AsyncMock, patch

import pytest
from fastapi.testclient import TestClient

from app.schemas.auth import CurrentUser as AuthCurrentUser


class TestOneOnOnePages:
    """Tests for 1on1 pages"""

    def test_one_on_ones_history_page_requires_boss_role(self, client: TestClient):
        """Test 1on1 history page requires boss role"""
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

        response = client.get("/one-on-ones")

        # Should return 200 (with page) or 404 (boss not found in DB)
        # The key is that it's NOT 403 (authorization passed)
        assert response.status_code in [200, 404]

        app.dependency_overrides.clear()

    def test_employee_cannot_access_one_on_ones_history(self, client: TestClient):
        """Test employee cannot access 1on1 history"""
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

        response = client.get("/one-on-ones")

        # Should return 403 Forbidden
        assert response.status_code == 403

        app.dependency_overrides.clear()


class TestOneOnOneAPI:
    """Tests for 1on1 API endpoints"""

    def test_list_one_on_ones(self, client: TestClient):
        """Test boss can list 1on1s"""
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

        response = client.get("/api/v1/one-on-ones")

        # Should return 200 (may be empty if no boss record)
        # Note: In production, boss record would exist
        assert response.status_code in [200, 404]

        app.dependency_overrides.clear()

    def test_employee_cannot_list_one_on_ones(self, client: TestClient):
        """Test employee cannot list 1on1s"""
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

        response = client.get("/api/v1/one-on-ones")

        # Should return 403 Forbidden
        assert response.status_code == 403

        app.dependency_overrides.clear()


class TestAIQuestions:
    """Tests for AI question generation"""

    def test_ai_questions_endpoint_requires_boss(self, client: TestClient):
        """Test AI questions endpoint requires boss role"""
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

        response = client.post(
            f"/api/v1/one-on-ones/ai-questions?employee_id={uuid.uuid4()}"
        )

        # Should return 403 Forbidden
        assert response.status_code == 403

        app.dependency_overrides.clear()

    def test_ai_questions_requires_valid_employee(self, client: TestClient):
        """Test AI questions requires valid employee ID"""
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

        # Try with non-existent employee
        response = client.post(
            f"/api/v1/one-on-ones/ai-questions?employee_id={uuid.uuid4()}"
        )

        # Should return 404 Not Found
        assert response.status_code == 404

        app.dependency_overrides.clear()


class TestAIQuestionsService:
    """Tests for AI questions service"""

    @pytest.mark.asyncio
    async def test_generate_questions_returns_list(self):
        """Test generate_questions returns a list of questions"""
        from app.models import Employee
        from app.services.ai_questions import generate_questions

        # Create mock employee
        employee = Employee(
            id=uuid.uuid4(),
            company_id=uuid.uuid4(),
            name="Test Employee",
            email="test@example.com",
            status="active",
        )

        # Mock the LLM service
        with patch("app.services.ai_questions.get_llm_service") as mock_llm:
            mock_service = AsyncMock()
            mock_service.chat = AsyncMock(
                return_value='["質問1：最近の仕事はいかがですか？", "質問2：困っていることはありますか？", "質問3：サポートが必要なことはありますか？"]'
            )
            mock_llm.return_value = mock_service

            result = await generate_questions(employee, [])

            assert "questions" in result
            assert isinstance(result["questions"], list)
            assert len(result["questions"]) > 0

    @pytest.mark.asyncio
    async def test_generate_questions_handles_error(self):
        """Test generate_questions handles LLM errors gracefully"""
        from app.models import Employee
        from app.services.ai_questions import generate_questions

        # Create mock employee
        employee = Employee(
            id=uuid.uuid4(),
            company_id=uuid.uuid4(),
            name="Test Employee",
            email="test@example.com",
            status="active",
        )

        # Mock the LLM service to raise an error
        with patch("app.services.ai_questions.get_llm_service") as mock_llm:
            mock_service = AsyncMock()
            mock_service.chat = AsyncMock(side_effect=Exception("API Error"))
            mock_llm.return_value = mock_service

            result = await generate_questions(employee, [])

            # Should return fallback questions
            assert "questions" in result
            assert len(result["questions"]) > 0
