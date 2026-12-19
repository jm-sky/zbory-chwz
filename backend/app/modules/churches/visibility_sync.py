"""Keep `churches.visibility` in sync with the congregation address status.

The public congregation list classifies a congregation as published by
`churches.visibility == "public"`, while the status it displays comes from
`congregation_addresses.status`. The address status is the source of truth, so
every code path that changes it (or deletes the address) must call
`sync_church_visibility_from_address`.

`tenants.status` is a legacy copy of the same flag that several UI actions still
write (list "unpublish", admin publish/unpublish, tenant PATCH). Writes to it go
through `apply_tenant_status_to_address` so they reach the address (and so the
list); address changes are mirrored back onto `tenants.status`.
"""

from datetime import UTC, datetime

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.churches.db_models import ChurchDB
from app.modules.congregations.db_models import CongregationAddressDB
from app.modules.tenants.db_models import TenantDB

PUBLIC_ADDRESS_STATUSES = ("published", "published_unverified")
ADDRESS_STATUSES = ("draft", *PUBLIC_ADDRESS_STATUSES)


async def sync_church_visibility_from_address(db: AsyncSession, tenant_id: str) -> None:
    """Set `churches.visibility` from the tenant's address status.

    "public" when the address exists with a public status, otherwise "hidden".
    No-op when the tenant has no church row (church id == tenant id). Flushes
    but does not commit, so the caller's transaction stays atomic.
    """
    address = await _get_address(db, tenant_id)

    # Mirror the address status onto the legacy tenant status so screens that
    # still read `tenants.status` (admin list, edit form) agree with the list.
    if address is not None:
        tenant = await db.get(TenantDB, tenant_id)
        if tenant is not None and tenant.status != address.status:
            tenant.status = address.status

    church = await db.get(ChurchDB, tenant_id)
    if church is not None:
        church.visibility = "public" if address is not None and address.status in PUBLIC_ADDRESS_STATUSES else "hidden"
    await db.flush()


async def apply_tenant_status_to_address(db: AsyncSession, tenant_id: str, status: str) -> None:
    """Propagate a `tenants.status` write to the address and church visibility.

    The public list only reads the address status, so without this, actions
    that set the tenant status (e.g. "unpublish") would never show up there.
    Statuses the address does not know (`need_verification`) and tenants without
    an address leave the address untouched. Flushes but does not commit.
    """
    if status not in ADDRESS_STATUSES:
        return
    address = await _get_address(db, tenant_id)
    if address is None:
        return
    if address.status != status:
        address.status = status
        address.updated_at = datetime.now(UTC)
        await db.flush()
    await sync_church_visibility_from_address(db, tenant_id)


async def _get_address(db: AsyncSession, tenant_id: str) -> CongregationAddressDB | None:
    result = await db.execute(select(CongregationAddressDB).where(CongregationAddressDB.tenant_id == tenant_id))
    return result.scalar_one_or_none()
