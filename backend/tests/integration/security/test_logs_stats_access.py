"""Logs and stats endpoints are admin/owner only (audit 2026-12-21, finding S1)."""

from collections.abc import AsyncGenerator
from datetime import UTC, datetime

import pytest
import pytest_asyncio
from httpx import ASGITransport, AsyncClient

from app.modules.auth.dependencies import get_current_user
from app.modules.auth.models import User
from main import app

ENDPOINTS = [
    ("GET", "/api/logs/"),
    ("GET", "/api/logs/errors"),
    ("POST", "/api/logs/"),
    ("DELETE", "/api/logs/cleanup?days=1"),
    ("GET", "/api/stats/users"),
]


def _user(*, is_admin: bool = False, is_owner: bool = False) -> User:
    return User(
        id="user-regular",
        email="regular@example.com",
        name="Regular",
        isAdmin=is_admin,
        isOwner=is_owner,
        createdAt=datetime.now(UTC),
    )


@pytest_asyncio.fixture
async def client() -> AsyncGenerator[AsyncClient, None]:
    transport = ASGITransport(app=app, raise_app_exceptions=False)
    async with AsyncClient(transport=transport, base_url="http://localhost") as c:
        yield c
    app.dependency_overrides.pop(get_current_user, None)


@pytest.mark.asyncio
@pytest.mark.parametrize(("method", "url"), ENDPOINTS)
async def test_anonymous_is_rejected(client: AsyncClient, method: str, url: str) -> None:
    kwargs = {"json": {"level": "INFO", "message": "x"}} if method == "POST" else {}
    response = await client.request(method, url, **kwargs)
    assert response.status_code == 401


@pytest.mark.asyncio
@pytest.mark.parametrize(("method", "url"), ENDPOINTS)
async def test_regular_user_is_forbidden(client: AsyncClient, method: str, url: str) -> None:
    app.dependency_overrides[get_current_user] = lambda: _user()
    kwargs = {"json": {"level": "INFO", "message": "x"}} if method == "POST" else {}
    response = await client.request(method, url, **kwargs)
    assert response.status_code == 403
