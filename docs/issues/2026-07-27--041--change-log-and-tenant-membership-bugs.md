# Zastane błędy: `NameError` w change-logu zboru i błędny tenant przy tworzeniu konta

**Status:** `done` (Bug 1 done 2026-08-01; Bug 2 done 2026-12-19)
**Created:** 2026-07-27
**Component:** `backend/app/modules/congregations/router.py`, `backend/app/modules/churches/repositories.py`, `backend/app/modules/churches/backfill.py`
**Related:** [#010](./2026-07-09--010--church-governance-actions.md) · [#042](./2026-08-01--042--congregation-list-stale-after-edit.md) · [governance-ui-tasks plan](../plans/2026-07-27--governance-ui-tasks.md) (znalezione przy scopingu G0-G13, poza zakresem tego planu)

## Kontekst

Oba błędy zastane, wykryte przy scopingu planu governance UI dla #010. Nie są treścią #010 i nie
blokują G0-G13, ale dotyczą tego samego obszaru (change log / tworzenie kont przy przypisywaniu
służby), więc łatwo je pomylić z nowym UI audytu — stąd osobne issue.

## Bug 1 — `NameError` w `GET /congregations/{tenant_id}/change-log` — `done` (2026-08-01)

`congregations/router.py` — `get_change_log` wołał `_verify_change_log_access(..., access, ...)`,
ale **nie wstrzykiwał** `access: TenantAccessChecker`. Każde żądanie → 500 → czerwony toast
„Nie udało się pobrać historii zmian” (to **nie** był pusty brak historii).

### Fix

- [x] Dodać `access: Annotated[TenantAccessChecker, Depends(get_tenant_access_checker)]` do `get_change_log`
- [x] Usunąć nieużywany `tenant_repo` z sygnatury
- [x] Zaktualizować seed testów ACL (`ensure_acl_roles` + override `PermissionCache(None)`)
- [x] `tests/integration/congregations/test_change_log.py` — 6/6 pass
- [x] UI: `ChangeHistorySection` / `PersonChangeHistorySection` — przy residualnym błędzie chować
  sekcję bez czerwonego toastu (historia to UI poboczne)

## Bug 2 — `_ensure_tenant_membership` dopina do złego tenanta — `done` (2026-12-19)

`ChurchRepository._maybe_create_user_and_acl` wołał
`_ensure_tenant_membership(church.tenant_id, ...)`. Po migracji na hierarchię (`backfill.py`,
`provisioning.py`) `church.tenant_id` wskazuje na **organizacyjny tenant CHWZ**, a tenant zboru to
`church.id`. Konto utworzone przy przypisaniu do służby dostawało membership do „CHWZ”.

`TenantMembershipDB` nadal jest czytany (`TenantRepository.list_for_user`): `role` na liście (przycisk
„Edytuj”), szkice widoczne dla członka, `canManage` na szczegółach, `/tenants` — więc to nie był martwy kod.
Skutek widoczny: na liście fałszywy szkic „CHWZ”, brak „Edytuj” przy własnym zborze.

### Fix

- [x] `_ensure_tenant_membership(church.id, ...)`
- [x] Lista `/congregations/detailed` pomija organizacyjny tenant `CHWZ` (także dla adminów) — [#044](./2026-12-19--044--list-ignores-tenant-status-writes.md)
- [x] Migracja `084_fix_service_account_tenant_memberships.py` (idempotentna): membership `member` do
  org-tenanta → membership do każdego zboru, w którym osoba (po `persons.user_id`) ma przypisanie
  `scope_type=church`; org membership usuwany. Pozostałe membershipy bez zmian.
- [x] Test: `test_congregations_authz.py::test_created_account_joins_the_congregation_tenant_not_the_org_tenant`

## Poza zakresem

Nic z governance UI (G0-G13, [plan](../plans/2026-07-27--governance-ui-tasks.md)) nie zależy od
naprawy tych dwóch błędów — nie blokują. Wspomniane tam wyłącznie jako kontekst.
