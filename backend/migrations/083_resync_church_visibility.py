"""Migration: re-sync churches.visibility with congregation address status.

Migration 080 backfilled churches.visibility once, but later address status
changes did not update it (issue 043). This repairs rows that drifted since.
Idempotent: safe to run repeatedly.

Usage:
    python migrations/083_resync_church_visibility.py upgrade
    python migrations/083_resync_church_visibility.py downgrade
"""

import asyncio
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))

from sqlalchemy import func, select

from app.core.database import AsyncSessionLocal
from app.modules.churches.db_models import ChurchDB
from app.modules.congregations.db_models import CongregationAddressDB
from app.modules.tenants.db_models import TenantDB  # noqa: F401  (registers tenants table for FKs)

PUBLIC_STATUSES = ("published", "published_unverified")


async def upgrade() -> None:
    print("Re-syncing churches.visibility from address status...")

    async with AsyncSessionLocal() as db:
        before_public = await db.scalar(select(func.count()).select_from(ChurchDB).where(ChurchDB.visibility == "public"))
        print(f"  churches.visibility=public before: {before_public}")

        churches = (await db.execute(select(ChurchDB))).scalars().all()
        changed = 0

        for church in churches:
            address_result = await db.execute(select(CongregationAddressDB).where(CongregationAddressDB.tenant_id == church.id))
            address = address_result.scalar_one_or_none()
            expected = "public" if address and address.status in PUBLIC_STATUSES else "hidden"
            if church.visibility != expected:
                church.visibility = expected
                changed += 1

        await db.commit()

        after_public = await db.scalar(select(func.count()).select_from(ChurchDB).where(ChurchDB.visibility == "public"))
        print(f"  Rows corrected: {changed}")
        print(f"  churches.visibility=public after: {after_public}")

    print("Migration 083 upgrade complete.")


async def downgrade() -> None:
    print("Migration 083 is a data re-sync; nothing to downgrade (no-op).")


if __name__ == "__main__":
    command = sys.argv[1] if len(sys.argv) > 1 else "upgrade"
    if command == "upgrade":
        asyncio.run(upgrade())
    elif command == "downgrade":
        asyncio.run(downgrade())
    else:
        print(f"Unknown command: {command}")
        sys.exit(1)
