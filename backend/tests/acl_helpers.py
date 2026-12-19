"""Seed helpers for tests that hit ACL-guarded congregation endpoints.

Since the move to ACL (`user_role_assignments`), a legacy `TenantMembershipDB`
alone no longer grants `church.edit`: `verify_tenant_access` needs a church row
(id == tenant id) and `PermissionService` needs a role assignment with seeded
permissions.
"""

from datetime import UTC, datetime

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.common.id_utils import generate_id
from app.modules.churches.acl_models import UserRoleAssignmentDB
from app.modules.churches.acl_seed import ROLE_SCOPE_FOR_CHURCH, ensure_acl_roles
from app.modules.churches.db_models import ChurchDB, CommunityDB

TEST_COMMUNITY_SLUG = "chwz-test"


async def get_or_create_test_community(session: AsyncSession) -> str:
    community_id = (await session.execute(select(CommunityDB.id).where(CommunityDB.slug == TEST_COMMUNITY_SLUG))).scalar_one_or_none()
    if community_id is not None:
        return community_id
    community = CommunityDB(id=generate_id(), name="CHWZ", slug=TEST_COMMUNITY_SLUG, created_at=datetime.now(UTC))
    session.add(community)
    await session.flush()
    return community.id


async def seed_church(session: AsyncSession, tenant_id: str, *, name: str, visibility: str = "public") -> ChurchDB:
    """Add the church row that shares its id with an already-added tenant."""
    community_id = await get_or_create_test_community(session)
    church = ChurchDB(
        id=tenant_id,
        community_id=community_id,
        tenant_id=tenant_id,
        name=name,
        visibility=visibility,
        created_at=datetime.now(UTC),
    )
    session.add(church)
    await session.flush()
    return church


async def grant_church_role(session: AsyncSession, user_id: str, church_id: str, role: str = "pastor") -> None:
    """Assign an ACL role (default: pastor → church.edit) scoped to one church."""
    scope_type = ROLE_SCOPE_FOR_CHURCH[role]
    if scope_type != "church":
        raise ValueError(f"grant_church_role only supports church-scoped roles, got {role!r}")
    roles = await ensure_acl_roles(session)
    session.add(
        UserRoleAssignmentDB(
            id=generate_id(),
            user_id=user_id,
            role_id=roles[role].id,
            scope_type="church",
            scope_id=church_id,
        )
    )
    await session.flush()
