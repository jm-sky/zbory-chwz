"""Every API route must reject anonymous callers unless it is explicitly public.

Regression guard for the 2026-12-21 audit finding: ``/api/logs/*`` and
``/api/stats/users`` were mounted without any auth dependency, so anyone could
read application logs, inject entries and wipe them via ``DELETE /api/logs/cleanup``.

The test walks ``app.routes`` and calls each endpoint with no credentials (CSRF token supplied by the autouse
fixture in ``tests/integration/conftest.py``, so auth — not CSRF — is what answers). A new
endpoint that forgets ``CurrentUser`` / ``AdminOrOwnerUser`` fails here until it
is either protected or consciously added to ``PUBLIC_ROUTES`` below.
"""

import os
import re
from collections.abc import AsyncGenerator

import pytest
import pytest_asyncio
from fastapi.routing import APIRoute
from httpx import ASGITransport, AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

os.environ.setdefault("ENVIRONMENT", "test")
os.environ.setdefault("SECRET_KEY", "test-secret-key-min-32-characters-long-for-testing")
os.environ.setdefault("ALLOWED_HOSTS", '["localhost","127.0.0.1"]')
os.environ.setdefault("DATABASE_URL", "sqlite+aiosqlite:///:memory:")
os.environ.setdefault("DATABASE_POOL_SIZE", "1")
os.environ.setdefault("DATABASE_MAX_OVERFLOW", "0")

from app.core.database import Base, get_db
from main import app

# (METHOD, path template) pairs reachable without authentication — by design.
PUBLIC_ROUTES: set[tuple[str, str]] = {
    # Infrastructure
    ("GET", "/api/health"),
    ("GET", "/api/auth/csrf-token"),
    # Anonymous auth flows (credentials / one-time tokens are the authorization)
    ("POST", "/api/auth/login"),
    ("POST", "/api/auth/register"),
    ("POST", "/api/auth/forgot-password"),
    ("POST", "/api/auth/reset-password"),
    ("POST", "/api/auth/email/verify"),
    ("POST", "/api/auth/email/resend"),
    ("POST", "/api/auth/accept-invite"),
    ("POST", "/api/auth/oauth/auth-url"),
    ("POST", "/api/auth/oauth/callback/{provider}"),
    # Second factor during login (guarded by the short-lived 2FA challenge token)
    ("POST", "/api/two-factor/totp/verify-login"),
    ("POST", "/api/two-factor/webauthn/authenticate/initiate"),
    ("POST", "/api/two-factor/webauthn/authenticate/complete"),
    # Public directory — visibility-filtered per viewer (see test_congregation_detail.py)
    ("GET", "/api/congregations"),
    ("GET", "/api/congregations/detailed"),
    ("GET", "/api/congregations/{tenant_id}/detail"),
    # Share link: the unguessable token is the grant
    ("GET", "/api/share/{token}"),
    # Opt-in public user profile (403 unless the user made it public)
    ("GET", "/api/users/{user_id}/public"),
}

DUMMY_ID = "01JZZZZZZZZZZZZZZZZZZZZZZZ"


def _api_routes() -> list[tuple[str, str]]:
    """All (METHOD, path) pairs under /api.

    FastAPI >= ~0.16x keeps included routers lazily (private ``_IncludedRouter``), so
    iterating ``app.routes`` no longer sees them. The OpenAPI schema is the stable,
    version-independent source; the ``APIRoute`` walk is kept on top because it also
    catches ``include_in_schema=False`` routes on versions where it still works.
    """
    pairs: set[tuple[str, str]] = set()
    for path, operations in app.openapi()["paths"].items():
        if path.startswith("/api/"):
            pairs.update((method.upper(), path) for method in operations)
    for route in app.routes:
        if isinstance(route, APIRoute) and route.path.startswith("/api/"):
            pairs.update((method, route.path) for method in route.methods - {"HEAD", "OPTIONS"})
    return sorted(pairs)


ALL_ROUTES = _api_routes()
PROTECTED_ROUTES = [r for r in ALL_ROUTES if r not in PUBLIC_ROUTES]


@pytest_asyncio.fixture
async def anon_client() -> AsyncGenerator[AsyncClient, None]:
    engine = create_async_engine("sqlite+aiosqlite:///:memory:")
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    session_factory = async_sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)

    async def override_get_db() -> AsyncGenerator[AsyncSession, None]:
        async with session_factory() as session:
            yield session

    app.dependency_overrides[get_db] = override_get_db
    transport = ASGITransport(app=app, raise_app_exceptions=False)
    async with AsyncClient(transport=transport, base_url="http://localhost") as client:
        yield client
    app.dependency_overrides.pop(get_db, None)
    await engine.dispose()


def test_route_discovery_found_the_api() -> None:
    # Guards against the whole suite silently degrading to zero parametrized cases.
    assert len(ALL_ROUTES) >= 100, f"only {len(ALL_ROUTES)} /api routes discovered"


def test_public_allowlist_has_no_stale_entries() -> None:
    stale = PUBLIC_ROUTES - set(ALL_ROUTES)
    assert not stale, f"PUBLIC_ROUTES lists routes that no longer exist: {sorted(stale)}"


@pytest.mark.asyncio
@pytest.mark.parametrize(("method", "path"), PROTECTED_ROUTES, ids=[f"{m} {p}" for m, p in PROTECTED_ROUTES])
async def test_route_rejects_anonymous(anon_client: AsyncClient, method: str, path: str) -> None:
    url = re.sub(r"\{[^}]+\}", DUMMY_ID, path)
    kwargs: dict[str, object] = {}
    if method in {"POST", "PUT", "PATCH"}:
        kwargs["json"] = {}
    response = await anon_client.request(method, url, **kwargs)
    # Exactly 401: a 403 here could just be the CSRF middleware rejecting the request,
    # which would let an unprotected endpoint pass without its auth ever being checked.
    assert response.status_code == 401, f"{method} {path} answered {response.status_code} ({response.text[:120]}) to an anonymous caller. " "Protect it (CurrentUser / AdminOrOwnerUser) or add it to PUBLIC_ROUTES with a reason."
