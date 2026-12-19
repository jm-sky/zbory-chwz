"""Migration: move service-assignment memberships off the CHWZ org tenant.

`ChurchRepository._maybe_create_user_and_acl` used `church.tenant_id` (the CHWZ
organizational tenant) instead of the congregation's tenant (`church.id`) when
creating a `TenantMembershipDB` for an account created from a service
assignment (issue 041 Bug 2). Those users saw a fake "CHWZ" draft on the
congregation list and no "Edit" on their own congregation.

For every `member` membership on the org tenant whose user is linked to a
person, this adds a `member` membership for each congregation where that person
holds a church-scoped service assignment, then removes the org membership.
Memberships of users without such assignments are left alone (not created by
this code path). Idempotent: safe to run repeatedly.

Usage:
    python migrations/084_fix_service_account_tenant_memberships.py upgrade
    python migrations/084_fix_service_account_tenant_memberships.py downgrade
"""

import asyncio
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))

from sqlalchemy import select

from app.core.database import AsyncSessionLocal
from app.modules.auth.db_models import UserDB  # noqa: F401  (registers users table for FKs)
from app.modules.churches.db_models import PersonDB, ServiceAssignmentDB
from app.modules.churches.seed_data import CHWZ_ORG_TENANT_NAME
from app.modules.tenants.db_models import TenantDB, TenantMembershipDB


async def upgrade() -> None:
    print("Moving service-account memberships off the CHWZ org tenant...")

    async with AsyncSessionLocal() as db:
        org_tenant = (await db.execute(select(TenantDB).where(TenantDB.name == CHWZ_ORG_TENANT_NAME))).scalar_one_or_none()
        if org_tenant is None:
            print("  No CHWZ org tenant; nothing to do.")
            return

        org_memberships = (await db.execute(select(TenantMembershipDB).where(TenantMembershipDB.tenant_id == org_tenant.id, TenantMembershipDB.role == "member"))).scalars().all()

        moved = 0
        added = 0
        for membership in org_memberships:
            church_ids = (
                (
                    await db.execute(
                        select(ServiceAssignmentDB.scope_id)
                        .join(PersonDB, PersonDB.id == ServiceAssignmentDB.person_id)
                        .join(TenantDB, TenantDB.id == ServiceAssignmentDB.scope_id)
                        .where(
                            PersonDB.user_id == membership.user_id,
                            ServiceAssignmentDB.scope_type == "church",
                            TenantDB.id != org_tenant.id,
                        )
                        .distinct()
                    )
                )
                .scalars()
                .all()
            )
            if not church_ids:
                continue

            for church_id in church_ids:
                existing = await db.get(TenantMembershipDB, {"tenant_id": church_id, "user_id": membership.user_id})
                if existing is None:
                    db.add(TenantMembershipDB(tenant_id=church_id, user_id=membership.user_id, role="member"))
                    added += 1

            await db.delete(membership)
            moved += 1

        await db.commit()
        print(f"  Org memberships removed: {moved}")
        print(f"  Congregation memberships added: {added}")

    print("Migration 084 upgrade complete.")


async def downgrade() -> None:
    print("Migration 084 is a data repair; nothing to downgrade (no-op).")


if __name__ == "__main__":
    command = sys.argv[1] if len(sys.argv) > 1 else "upgrade"
    if command == "upgrade":
        asyncio.run(upgrade())
    elif command == "downgrade":
        asyncio.run(downgrade())
    else:
        print(f"Unknown command: {command}")
        sys.exit(1)
