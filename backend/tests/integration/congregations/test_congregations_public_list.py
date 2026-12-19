"""Public congregation list: geo fields, branches, and address-status filtering.

Covers `GET /api/congregations/detailed`, which backs the public list, its
country/province filters and the JSON/Markdown export.
"""

import os
from datetime import UTC, datetime

import pytest
import pytest_asyncio
from httpx import ASGITransport, AsyncClient
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

os.environ.setdefault("ENVIRONMENT", "test")
os.environ.setdefault("SECRET_KEY", "test-secret-key-min-32-characters-long-for-testing")
os.environ.setdefault("ALLOWED_HOSTS", '["localhost","127.0.0.1"]')
os.environ.setdefault("DATABASE_URL", "sqlite+aiosqlite:///:memory:")
os.environ.setdefault("DATABASE_POOL_SIZE", "1")
os.environ.setdefault("DATABASE_MAX_OVERFLOW", "0")

from app.common.id_utils import generate_id
from app.core.database import Base, get_db
from app.modules.auth.db_models import UserDB
from app.modules.auth.dependencies import get_current_user, get_optional_current_user
from app.modules.auth.models import User
from app.modules.churches.db_models import (
    BranchDB,
    ChurchDB,
    CommunityDB,
    PersonDB,
    ServiceAssignmentDB,
    ServiceTypeDB,
)
from app.modules.congregations.db_models import (
    CongregationAddressDB,
    CongregationServiceTimeDB,
)
from app.modules.tenants.db_models import TenantDB, TenantMembershipDB
from main import app

OWNER_ID = "user-owner"
MEMBER_ID = "user-member"
WROCLAW = "church-wroclaw"
MARKTREDWITZ = "church-marktredwitz"
DRAFT = "church-draft"

# A church row shares its id with the tenant, so the tenant id is also the
# church id used as an assignment/branch scope.


async def _seed(session: AsyncSession) -> None:
    now = datetime.now(UTC)
    community_id = generate_id()
    service_type_id = generate_id()

    session.add_all(
        [
            UserDB(id=OWNER_ID, email="owner@example.com", name="Owner"),
            UserDB(id=MEMBER_ID, email="member@example.com", name="Member"),
            CommunityDB(id=community_id, name="CHWZ", slug="chwz", created_at=now),
            ServiceTypeDB(
                id=service_type_id,
                slug="pastor",
                name="Pastor",
                scope_type="church",
                sort_order=10,
            ),
        ]
    )

    churches = [
        (WROCLAW, "ZBÓR WE WROCŁAWIU", "Wrocław", "dolnoslaskie", "PL", "published"),
        (MARKTREDWITZ, "ZBÓR W MARKTREDWITZ", "Marktredwitz", None, "DE", "published"),
        (DRAFT, "ZBÓR ROBOCZY", "Gdańsk", "pomorskie", "PL", "draft"),
    ]

    for church_id, name, city, province, country, status in churches:
        session.add(
            TenantDB(
                id=church_id,
                name=name,
                status="published",
                owner_id=OWNER_ID,
                created_at=now,
            )
        )
        session.add(
            ChurchDB(
                id=church_id,
                community_id=community_id,
                tenant_id=church_id,
                name=name,
                visibility="public",
                created_at=now,
            )
        )
        session.add(
            CongregationAddressDB(
                id=generate_id(),
                tenant_id=church_id,
                city=city,
                province=province,
                country=country,
                status=status,
                # Only Wrocław has coordinates, so tests can assert both the
                # "present and exposed" and "absent" shapes.
                latitude="51.1079" if church_id == WROCLAW else None,
                longitude="17.0385" if church_id == WROCLAW else None,
                geocode_status="manual" if church_id == WROCLAW else "pending",
                created_at=now,
                updated_at=now,
            )
        )

    session.add(
        CongregationServiceTimeDB(
            id=generate_id(),
            tenant_id=WROCLAW,
            day="niedziela",
            time="10:00",
            order=0,
            created_at=now,
        )
    )

    session.add_all(
        [
            BranchDB(
                id="branch-public",
                church_id=WROCLAW,
                name="Placówka Psie Pole",
                slug="psie-pole",
                visibility="public",
                created_at=now,
            ),
            BranchDB(
                id="branch-hidden",
                church_id=WROCLAW,
                name="Placówka Ukryta",
                slug="ukryta",
                visibility="hidden",
                created_at=now,
            ),
            # A branch of a congregation that is not published at all.
            BranchDB(
                id="branch-of-draft",
                church_id=DRAFT,
                name="Placówka Robocza",
                slug="robocza",
                visibility="public",
                created_at=now,
            ),
        ]
    )

    person = PersonDB(id=generate_id(), first_name="Jan", last_name="Kowalski")
    session.add(person)
    await session.flush()

    session.add(
        ServiceAssignmentDB(
            id=generate_id(),
            person_id=person.id,
            service_type_id=service_type_id,
            scope_type="church",
            scope_id=WROCLAW,
            profile_visibility="public",
            phone_visibility="public",
            email_visibility="authenticated",
            created_at=now,
        )
    )
    session.add(
        TenantMembershipDB(
            tenant_id=DRAFT,
            user_id=MEMBER_ID,
            role="member",
        )
    )
    await session.commit()


def _owner() -> User:
    return User(
        id=OWNER_ID,
        email="owner@example.com",
        name="Owner",
        isAdmin=False,
        isOwner=True,
        createdAt=datetime.now(UTC),
    )


def _member() -> User:
    return User(
        id=MEMBER_ID,
        email="member@example.com",
        name="Member",
        isAdmin=False,
        isOwner=False,
        createdAt=datetime.now(UTC),
    )


@pytest_asyncio.fixture
async def client():
    engine = create_async_engine("sqlite+aiosqlite:///:memory:")
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)

    session_factory = async_sessionmaker(engine, expire_on_commit=False)

    async def override_get_db():
        async with session_factory() as session:
            try:
                yield session
                await session.commit()
            except Exception:
                await session.rollback()
                raise

    app.dependency_overrides[get_db] = override_get_db

    async with session_factory() as session:
        await _seed(session)

    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as http_client:
        yield http_client

    app.dependency_overrides.clear()
    await engine.dispose()


async def _detailed(client: AsyncClient) -> dict[str, dict]:
    response = await client.get("/api/congregations/detailed")
    assert response.status_code == 200
    return {item["name"]: item for item in response.json()["congregations"]}


@pytest.mark.asyncio
async def test_detailed_list_is_public(client) -> None:
    response = await client.get("/api/congregations/detailed")
    assert response.status_code == 200


@pytest.mark.asyncio
async def test_exposes_country_and_province(client) -> None:
    items = await _detailed(client)

    assert items["ZBÓR WE WROCŁAWIU"]["country"] == "PL"
    assert items["ZBÓR WE WROCŁAWIU"]["province"] == "dolnoslaskie"
    assert items["ZBÓR W MARKTREDWITZ"]["country"] == "DE"
    assert items["ZBÓR W MARKTREDWITZ"]["province"] is None


@pytest.mark.asyncio
async def test_unpublished_address_is_excluded(client) -> None:
    items = await _detailed(client)
    assert "ZBÓR ROBOCZY" not in items


@pytest.mark.asyncio
async def test_exposes_coordinates_for_published_congregation(client) -> None:
    items = await _detailed(client)

    assert items["ZBÓR WE WROCŁAWIU"]["latitude"] == pytest.approx(51.1079)
    assert items["ZBÓR WE WROCŁAWIU"]["longitude"] == pytest.approx(17.0385)
    # Marktredwitz was seeded without coordinates.
    assert items["ZBÓR W MARKTREDWITZ"]["latitude"] is None
    assert items["ZBÓR W MARKTREDWITZ"]["longitude"] is None


@pytest.mark.asyncio
async def test_public_branch_is_listed_under_its_congregation(client) -> None:
    items = await _detailed(client)
    branch = items["Placówka Psie Pole"]

    assert branch["type"] == "branch"
    assert branch["parent_id"] == WROCLAW
    assert branch["parent_name"] == "ZBÓR WE WROCŁAWIU"
    # A branch has no address of its own; it inherits the congregation's, so
    # the country/province filters keep it next to its parent.
    assert branch["country"] == "PL"
    assert branch["province"] == "dolnoslaskie"
    assert branch["latitude"] == pytest.approx(51.1079)
    assert branch["longitude"] == pytest.approx(17.0385)


@pytest.mark.asyncio
async def test_hidden_branch_is_not_listed(client) -> None:
    items = await _detailed(client)
    assert "Placówka Ukryta" not in items


@pytest.mark.asyncio
async def test_branch_of_unpublished_congregation_is_not_listed(client) -> None:
    items = await _detailed(client)
    assert "Placówka Robocza" not in items


@pytest.mark.asyncio
async def test_congregation_keeps_its_service_times_and_contacts(client) -> None:
    items = await _detailed(client)
    church = items["ZBÓR WE WROCŁAWIU"]

    assert church["type"] == "church"
    assert church["service_times"] == [{"day": "niedziela", "time": "10:00", "description": None}]
    assert church["card_contacts"][0]["name"] == "Jan Kowalski"
    assert church["contact_name"] == "Jan Kowalski"
    # E-mail defaults to authenticated-only visibility.
    assert church["card_contacts"][0]["email"] is None


@pytest.mark.asyncio
async def test_draft_congregation_visible_for_owner(client) -> None:
    http_client = client
    app.dependency_overrides[get_optional_current_user] = _owner
    try:
        items = await _detailed(http_client)
        draft = items["ZBÓR ROBOCZY"]
        assert draft["status"] == "draft"
        assert draft["city"] == "Gdańsk"
    finally:
        app.dependency_overrides.pop(get_optional_current_user, None)


@pytest.mark.asyncio
async def test_draft_congregation_visible_for_member_of_that_tenant(client) -> None:
    http_client = client
    app.dependency_overrides[get_optional_current_user] = _member
    try:
        items = await _detailed(http_client)
        assert "ZBÓR ROBOCZY" in items
        assert items["ZBÓR ROBOCZY"]["status"] == "draft"
    finally:
        app.dependency_overrides.pop(get_optional_current_user, None)


# --- Address status <-> churches.visibility sync (issue 043) ---

FLOW = "church-flow"
FLOW_NAME = "ZBÓR PRZEPŁYWOWY"


@pytest_asyncio.fixture
async def flow():
    """Client plus session factory, with an extra hidden/draft congregation."""
    engine = create_async_engine("sqlite+aiosqlite:///:memory:")
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)

    session_factory = async_sessionmaker(engine, expire_on_commit=False)

    async def override_get_db():
        async with session_factory() as session:
            try:
                yield session
                await session.commit()
            except Exception:
                await session.rollback()
                raise

    app.dependency_overrides[get_db] = override_get_db
    app.dependency_overrides[get_current_user] = _owner

    async with session_factory() as session:
        await _seed(session)
        now = datetime.now(UTC)
        community_id = (await session.execute(select(CommunityDB.id))).scalar_one()
        session.add_all(
            [
                TenantDB(id=FLOW, name=FLOW_NAME, status="draft", owner_id=OWNER_ID, created_at=now),
                ChurchDB(id=FLOW, community_id=community_id, tenant_id=FLOW, name=FLOW_NAME, visibility="hidden", created_at=now),
                CongregationAddressDB(id=generate_id(), tenant_id=FLOW, city="Łódź", country="PL", status="draft", created_at=now, updated_at=now),
            ]
        )
        await session.commit()

    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as http_client:
        yield http_client, session_factory

    app.dependency_overrides.clear()
    await engine.dispose()


async def _list_as(client: AsyncClient, user: User | None) -> dict[str, dict]:
    if user is None:
        app.dependency_overrides.pop(get_optional_current_user, None)
    else:
        app.dependency_overrides[get_optional_current_user] = lambda: user
    try:
        return await _detailed(client)
    finally:
        app.dependency_overrides.pop(get_optional_current_user, None)


async def _patch_status(client: AsyncClient, status: str) -> None:
    response = await client.patch(f"/api/congregations/{FLOW}/address", json={"status": status})
    assert response.status_code == 200, response.text


async def _church_visibility(session_factory, tenant_id: str) -> str:
    async with session_factory() as session:
        return (await session.execute(select(ChurchDB.visibility).where(ChurchDB.id == tenant_id))).scalar_one()


@pytest.mark.asyncio
async def test_draft_to_published_via_patch_shows_on_guest_list(flow) -> None:
    client, session_factory = flow
    assert FLOW_NAME not in await _list_as(client, None)

    await _patch_status(client, "published")

    assert await _church_visibility(session_factory, FLOW) == "public"
    guest_items = await _list_as(client, None)
    assert guest_items[FLOW_NAME]["status"] == "published"
    assert guest_items[FLOW_NAME]["city"] == "Łódź"
    admin_items = await _list_as(client, _owner())
    assert admin_items[FLOW_NAME]["status"] == "published"


@pytest.mark.asyncio
async def test_published_to_draft_returns_200_and_hides_from_guest(flow) -> None:
    client, session_factory = flow
    await _patch_status(client, "published")
    assert FLOW_NAME in await _list_as(client, None)

    await _patch_status(client, "draft")

    assert await _church_visibility(session_factory, FLOW) == "hidden"
    assert FLOW_NAME not in await _list_as(client, None)
    admin_items = await _list_as(client, _owner())
    assert admin_items[FLOW_NAME]["status"] == "draft"
    assert admin_items[FLOW_NAME]["city"] == "Łódź"


@pytest.mark.asyncio
async def test_published_unverified_keeps_its_status(flow) -> None:
    client, session_factory = flow
    await _patch_status(client, "published_unverified")

    assert await _church_visibility(session_factory, FLOW) == "public"
    guest_items = await _list_as(client, None)
    assert guest_items[FLOW_NAME]["status"] == "published_unverified"


@pytest.mark.asyncio
async def test_need_verification_is_hidden_but_keeps_status_for_admin(flow) -> None:
    client, _ = flow
    await _patch_status(client, "need_verification")

    assert FLOW_NAME not in await _list_as(client, None)
    admin_items = await _list_as(client, _owner())
    assert admin_items[FLOW_NAME]["status"] == "need_verification"


@pytest.mark.asyncio
async def test_manual_desync_church_public_address_draft_does_not_500(flow) -> None:
    client, session_factory = flow
    async with session_factory() as session:
        church = await session.get(ChurchDB, FLOW)
        assert church is not None
        church.visibility = "public"
        await session.commit()

    assert FLOW_NAME not in await _list_as(client, None)
    admin_items = await _list_as(client, _owner())
    assert admin_items[FLOW_NAME]["status"] == "draft"
    # The seeded DRAFT congregation is itself desynced (church public, address draft).
    assert "ZBÓR ROBOCZY" not in await _list_as(client, None)


@pytest.mark.asyncio
async def test_church_public_without_address_does_not_500(flow) -> None:
    client, session_factory = flow
    async with session_factory() as session:
        church = await session.get(ChurchDB, FLOW)
        assert church is not None
        church.visibility = "public"
        address = (await session.execute(select(CongregationAddressDB).where(CongregationAddressDB.tenant_id == FLOW))).scalar_one()
        await session.delete(address)
        await session.commit()

    assert FLOW_NAME not in await _list_as(client, None)
    assert (await _list_as(client, _owner()))[FLOW_NAME]["status"] == "draft"


@pytest.mark.asyncio
async def test_delete_address_removes_congregation_from_public_list(flow) -> None:
    client, session_factory = flow
    await _patch_status(client, "published")
    assert FLOW_NAME in await _list_as(client, None)

    response = await client.delete(f"/api/congregations/{FLOW}/address")
    assert response.status_code == 204

    assert await _church_visibility(session_factory, FLOW) == "hidden"
    assert FLOW_NAME not in await _list_as(client, None)


@pytest.mark.asyncio
async def test_post_address_with_published_status_publishes_church(flow) -> None:
    client, session_factory = flow
    await client.delete(f"/api/congregations/{FLOW}/address")

    response = await client.post(
        f"/api/congregations/{FLOW}/address",
        json={"city": "Łódź", "country": "PL", "status": "published"},
    )
    assert response.status_code == 201, response.text

    assert await _church_visibility(session_factory, FLOW) == "public"
    assert (await _list_as(client, None))[FLOW_NAME]["status"] == "published"


# --- Legacy tenants.status writes reach the list (unpublish, admin publish) ---


async def _tenant_and_address_status(session_factory, tenant_id: str) -> tuple[str | None, str]:
    async with session_factory() as session:
        tenant_status = (await session.execute(select(TenantDB.status).where(TenantDB.id == tenant_id))).scalar_one()
        address_status = (await session.execute(select(CongregationAddressDB.status).where(CongregationAddressDB.tenant_id == tenant_id))).scalar_one()
        return tenant_status, address_status


@pytest.mark.asyncio
async def test_unpublish_from_list_removes_congregation_from_guest_list(flow) -> None:
    """The list's "unpublish" action PATCHes the tenant status only."""
    client, session_factory = flow
    assert "ZBÓR WE WROCŁAWIU" in await _list_as(client, None)

    response = await client.patch(f"/api/congregations/{WROCLAW}", json={"status": "draft"})
    assert response.status_code == 200, response.text

    assert await _tenant_and_address_status(session_factory, WROCLAW) == ("draft", "draft")
    assert await _church_visibility(session_factory, WROCLAW) == "hidden"
    guest_items = await _list_as(client, None)
    assert "ZBÓR WE WROCŁAWIU" not in guest_items
    assert "Placówka Psie Pole" not in guest_items
    owner_items = await _list_as(client, _owner())
    assert owner_items["ZBÓR WE WROCŁAWIU"]["status"] == "draft"


@pytest.mark.asyncio
async def test_tenant_status_publish_shows_on_guest_list(flow) -> None:
    client, session_factory = flow

    response = await client.patch(f"/api/congregations/{FLOW}", json={"status": "published_unverified"})
    assert response.status_code == 200, response.text

    assert await _tenant_and_address_status(session_factory, FLOW) == ("published_unverified", "published_unverified")
    guest_items = await _list_as(client, None)
    assert guest_items[FLOW_NAME]["status"] == "published_unverified"


@pytest.mark.asyncio
async def test_admin_publish_and_unpublish_reach_the_list(flow) -> None:
    client, _ = flow

    response = await client.patch(f"/api/admin/tenants/{FLOW}", json={"status": "published"})
    assert response.status_code == 200, response.text
    assert (await _list_as(client, None))[FLOW_NAME]["status"] == "published"

    response = await client.patch(f"/api/admin/tenants/{FLOW}", json={"status": "draft"})
    assert response.status_code == 200, response.text
    assert FLOW_NAME not in await _list_as(client, None)


@pytest.mark.asyncio
async def test_need_verification_tenant_status_leaves_address_alone(flow) -> None:
    client, session_factory = flow

    response = await client.patch(f"/api/congregations/{WROCLAW}", json={"status": "need_verification"})
    assert response.status_code == 200, response.text

    assert await _tenant_and_address_status(session_factory, WROCLAW) == ("need_verification", "published")
    assert "ZBÓR WE WROCŁAWIU" in await _list_as(client, None)


@pytest.mark.asyncio
async def test_address_status_change_is_mirrored_onto_tenant_status(flow) -> None:
    client, session_factory = flow

    await _patch_status(client, "published")

    assert await _tenant_and_address_status(session_factory, FLOW) == ("published", "published")
