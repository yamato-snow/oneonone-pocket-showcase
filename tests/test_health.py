"""
MVP Boost - Health Check Tests
"""
from unittest.mock import patch

from fastapi.testclient import TestClient


def test_health_check(client: TestClient):
    """Test health check endpoint returns healthy status"""
    response = client.get("/health")

    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "healthy"
    assert "app" in data
    assert "version" in data
    assert "environment" in data
    assert data["database"] == "neon_postgresql"


def test_health_check_response_format(client: TestClient):
    """Test health check response format"""
    response = client.get("/health")

    assert response.status_code == 200
    data = response.json()

    # Check all required fields exist
    required_fields = ["status", "app", "version", "environment", "database"]
    for field in required_fields:
        assert field in data, f"Missing field: {field}"


def test_health_check_no_auth_required(unauthenticated_client: TestClient):
    """Test health check works without authentication"""
    response = unauthenticated_client.get("/health")

    assert response.status_code == 200
    assert response.json()["status"] == "healthy"
