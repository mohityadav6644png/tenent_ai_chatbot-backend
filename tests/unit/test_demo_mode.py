"""
Unit tests for public resume demo mode, one-click demo login, rate limits, and sandbox protections.
"""

from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock

import pytest
from fastapi.testclient import TestClient

from app.core.config import settings
from app.core.exceptions import RateLimitedError, ValidationError
from app.infrastructure.db.chat_repo import MongoChatRepository
from app.main import app
from app.modules.company_files.service import CompanyFilesService
from app.modules.tenants.service import TenantService
from app.modules.users.service import UserService


@pytest.fixture
def demo_client(monkeypatch):
    monkeypatch.setattr(settings, "DEMO_MODE", True)
    return TestClient(app)


def test_health_exposes_demo_mode_flag(demo_client, monkeypatch):
    monkeypatch.setattr(
        "app.api.v1.endpoints.health.check_db_health",
        AsyncMock(return_value=True),
    )
    resp = demo_client.get("/v1/health")
    assert resp.status_code == 200
    body = resp.json()
    assert body["demo_mode"] is True


def test_demo_login_returns_tokens_when_enabled(demo_client, monkeypatch):
    mock_auth = MagicMock()
    mock_auth.demo_login = AsyncMock(
        return_value=(
            {
                "id": "demo-emp-1",
                "name": "Demo Employee",
                "email": "demo@example.com",
                "role": "employee",
                "company_name": "Acme Traders",
                "is_verified": True,
            },
            "jwt-access-token",
            "jwt-refresh-token",
            "csrf-token-val",
        )
    )
    from app.api.deps import get_auth_service

    app.dependency_overrides[get_auth_service] = lambda: mock_auth
    try:
        resp = demo_client.post("/v1/auth/demo-login", json={"role": "employee"})
        assert resp.status_code == 200
        body = resp.json()
        assert body["access_token"] == "jwt-access-token"
        assert body["user"]["role"] == "employee"
        mock_auth.demo_login.assert_awaited_once()
    finally:
        app.dependency_overrides.clear()


def test_demo_login_disabled_returns_404(monkeypatch):
    monkeypatch.setattr(settings, "DEMO_MODE", False)
    client = TestClient(app)
    resp = client.post("/v1/auth/demo-login", json={"role": "employee"})
    assert resp.status_code == 404


def test_demo_login_rejects_super_admin_role(demo_client):
    resp = demo_client.post("/v1/auth/demo-login", json={"role": "super_admin"})
    assert resp.status_code == 422


@pytest.mark.asyncio
async def test_demo_tenant_cannot_be_suspended_in_demo_mode(monkeypatch):
    monkeypatch.setattr(settings, "DEMO_MODE", True)
    monkeypatch.setattr(settings, "ENVIRONMENT", "production")
    svc = TenantService(repo=MagicMock(), audit=MagicMock())
    with pytest.raises(ValidationError, match="cannot be suspended"):
        await svc.suspend_tenant(settings.DEMO_TENANT_ID)


@pytest.mark.asyncio
async def test_demo_user_cannot_be_deactivated_in_demo_mode(monkeypatch):
    monkeypatch.setattr(settings, "DEMO_MODE", True)
    monkeypatch.setattr(settings, "ENVIRONMENT", "production")
    repo = MagicMock()
    repo.get_company_user_by_id = AsyncMock(
        return_value={"_id": "u1", "email": "demo@example.com", "role": "employee"}
    )
    svc = UserService(repo=repo)
    with pytest.raises(ValidationError, match="cannot be deactivated"):
        await svc.deactivate_user("c1", "u1", "admin1")


@pytest.mark.asyncio
async def test_demo_protected_file_cannot_be_deleted_in_demo_mode(monkeypatch):
    monkeypatch.setattr(settings, "DEMO_MODE", True)
    monkeypatch.setattr(settings, "ENVIRONMENT", "production")
    repo = MagicMock()
    repo.get_file_by_id = AsyncMock(
        return_value={"_id": "f1", "slug": "sales_orders", "is_demo_protected": True}
    )
    svc = CompanyFilesService(
        repo=repo,
        parser=MagicMock(),
        tenant_repo=MagicMock(),
        cache=MagicMock(),
    )
    with pytest.raises(ValidationError, match="cannot be deleted"):
        await svc.delete_file("c1", "u1", "f1")


@pytest.mark.asyncio
async def test_demo_rate_limit_enforces_ip_and_stricter_user_cap(monkeypatch):
    monkeypatch.setattr(settings, "DEMO_MODE", True)
    monkeypatch.setattr(settings, "ENVIRONMENT", "production")
    monkeypatch.setattr(settings, "DEMO_RATE_LIMIT_IP_PER_MINUTE", 2)
    monkeypatch.setattr(settings, "DEMO_RATE_LIMIT_USER_PER_MINUTE", 10)

    counters = {}

    class FakeCache:
        async def incr(self, key):
            counters[key] = counters.get(key, 0) + 1
            return counters[key]

        async def expire(self, key, ttl):
            return True

    repo = MongoChatRepository()
    repo._cache = FakeCache()
    repo.get_tenant = AsyncMock(
        return_value=SimpleNamespace(get=lambda k, d=None: d)
    )
    repo.get_tenant = AsyncMock(return_value={"monthly_query_limit": 10000, "queries_month": 0})

    await repo.check_and_increment_rate_limits(settings.DEMO_TENANT_ID, "u1", client_ip="1.2.3.4")
    await repo.check_and_increment_rate_limits(settings.DEMO_TENANT_ID, "u1", client_ip="1.2.3.4")
    with pytest.raises(RateLimitedError, match="Demo IP rate limit"):
        await repo.check_and_increment_rate_limits(settings.DEMO_TENANT_ID, "u1", client_ip="1.2.3.4")


def test_verify_email_invalid_token_returns_400():
    client = TestClient(app)
    resp = client.post("/v1/auth/verify-email", json={"token": "not-a-valid-jwt"})
    assert resp.status_code == 400
    assert "Invalid or expired" in resp.json()["detail"]


def test_api_prefixed_forgot_password_bypasses_csrf(monkeypatch):
    mock_auth = MagicMock()
    mock_auth.forgot_password = AsyncMock(return_value=None)
    from app.api.deps import get_auth_service

    app.dependency_overrides[get_auth_service] = lambda: mock_auth
    try:
        client = TestClient(app)
        resp = client.post("/api/v1/auth/forgot-password", json={"email": "asha@acme.in"})
        assert resp.status_code == 200
        mock_auth.forgot_password.assert_awaited_once_with(email="asha@acme.in")
    finally:
        app.dependency_overrides.clear()
