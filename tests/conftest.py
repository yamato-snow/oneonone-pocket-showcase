"""
1on1ポケット - Test Configuration
Pytest fixtures for testing
"""
from collections.abc import AsyncGenerator
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
import pytest_asyncio
from fastapi.testclient import TestClient
from httpx import ASGITransport, AsyncClient
from sqlalchemy import JSON, event, text
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from app.core.database import Base
from app.dependencies import CurrentUser


# ==============================================================================
# Test Database (SQLite in-memory with JSONB -> JSON mapping)
# ==============================================================================
TEST_DATABASE_URL = "sqlite+aiosqlite:///:memory:"

# Override JSONB with JSON for SQLite testing before importing models
for table in Base.metadata.tables.values():
    for column in table.columns:
        if isinstance(column.type, JSONB):
            column.type = JSON()


# ==============================================================================
# Mock User
# ==============================================================================
@pytest.fixture
def mock_firebase_user() -> CurrentUser:
    """Create mock Firebase user"""
    return CurrentUser(
        uid="test-uid-123",
        email="test@example.com",
        name="Test User",
        picture="https://example.com/photo.jpg",
        email_verified=True,
    )


# ==============================================================================
# App Client Fixtures
# ==============================================================================
@pytest.fixture
def client(mock_firebase_user: CurrentUser) -> TestClient:
    """Create test client with mocked dependencies"""
    from app.core.database import get_db
    from app.dependencies import get_current_user, get_optional_user
    from app.main import app

    # Create new engine for each test
    engine = create_async_engine("sqlite+aiosqlite:///:memory:", echo=False)
    session_maker = async_sessionmaker(
        engine,
        class_=AsyncSession,
        expire_on_commit=False,
    )

    async def override_get_db():
        async with engine.begin() as conn:
            await conn.run_sync(Base.metadata.create_all)
        async with session_maker() as session:
            try:
                yield session
                await session.commit()
            except Exception:
                await session.rollback()
                raise

    async def override_get_current_user():
        return mock_firebase_user

    async def override_get_optional_user():
        return mock_firebase_user

    app.dependency_overrides[get_db] = override_get_db
    app.dependency_overrides[get_current_user] = override_get_current_user
    app.dependency_overrides[get_optional_user] = override_get_optional_user

    with patch("app.core.firebase_auth.initialize_firebase"):
        yield TestClient(app)

    app.dependency_overrides.clear()


@pytest.fixture
def unauthenticated_client() -> TestClient:
    """Create test client without authentication"""
    from app.core.database import get_db
    from app.dependencies import get_optional_user
    from app.main import app

    # Create new engine for each test
    engine = create_async_engine("sqlite+aiosqlite:///:memory:", echo=False)
    session_maker = async_sessionmaker(
        engine,
        class_=AsyncSession,
        expire_on_commit=False,
    )

    async def override_get_db():
        async with engine.begin() as conn:
            await conn.run_sync(Base.metadata.create_all)
        async with session_maker() as session:
            try:
                yield session
                await session.commit()
            except Exception:
                await session.rollback()
                raise

    async def override_get_optional_user():
        return None

    app.dependency_overrides[get_db] = override_get_db
    app.dependency_overrides[get_optional_user] = override_get_optional_user

    with patch("app.core.firebase_auth.initialize_firebase"):
        yield TestClient(app)

    app.dependency_overrides.clear()


# ==============================================================================
# LLM Mock
# ==============================================================================
@pytest.fixture
def mock_llm_service():
    """Mock LLM service for AI tests"""
    mock = MagicMock()
    mock.provider = "openai"
    mock.chat = AsyncMock(return_value="This is a test response from AI.")

    async def mock_stream(*args, **kwargs):
        for chunk in ["Hello", " ", "World", "!"]:
            yield chunk

    mock.chat_stream = mock_stream

    return mock
