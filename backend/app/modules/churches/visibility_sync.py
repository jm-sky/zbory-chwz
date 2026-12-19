"""Keep `churches.visibility` in sync with the congregation address status.

The public congregation list classifies a congregation as published by
`churches.visibility == "public"`, while the status it displays comes from
`congregation_addresses.status`. The address status is the source of truth, so
every code path that changes it (or deletes the address) must call
`sync_church_visibility_from_address`.
"""

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.churches.db_models import ChurchDB
from app.modules.congregations.db_models import CongregationAddressDB

PUBLIC_ADDRESS_STATUSES = ("published", "published_unverified")


async def sync_church_visibility_from_address(db: AsyncSession, tenant_id: str) -> None:
    """Set `churches.visibility` from the tenant's address status.

    "public" when the address exists with a public status, otherwise "hidden".
    No-op when the tenant has no church row (church id == tenant id). Flushes
    but does not commit, so the caller's transaction stays atomic.
    """
    church = await db.get(ChurchDB, tenant_id)
    if church is None:
        return

    address = (await db.execute(select(CongregationAddressDB).where(CongregationAddressDB.tenant_id == tenant_id))).scalar_one_or_none()
    church.visibility = "public" if address is not None and address.status in PUBLIC_ADDRESS_STATUSES else "hidden"
    await db.flush()
