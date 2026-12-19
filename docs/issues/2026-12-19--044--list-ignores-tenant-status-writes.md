# Issue 044 — Lista nadal nie odświeża się po zmianie zboru (zapisy do `tenants.status` nie docierają do listy)

**Status:** `done` (2026-12-19)
**Created:** 2026-12-19
**Component:** `backend/app/modules/churches/visibility_sync.py`, `backend/app/modules/congregations/router.py`, `backend/app/modules/admin/router.py`, `backend/app/modules/tenants/router.py`, `src/modules/congregations/pages/EditCongregationPage.vue`
**Related:** [#042](./2026-08-01--042--congregation-list-stale-after-edit.md) · [#043](./2026-12-19--043--list-status-desync-church-visibility.md) · [#041](./2026-07-27--041--change-log-and-tenant-membership-bugs.md)

## Problem

Po #042 (cache frontu) i #043 (sync `churches.visibility` ↔ `address.status`) główna lista
nadal nie pokazywała części zmian zboru.

## Przyczyna

Lista (`GET /api/congregations/detailed`) i szczegóły czytają wyłącznie `congregation_addresses.status`
(+ `churches.visibility`). Kilka akcji w UI zapisywało jednak tylko legacy `tenants.status`, którego lista
w ogóle nie czyta:

- formularz edycji zboru — pole **„Status”** w „Podstawowych informacjach” (obok drugiego pola „Status adresu”),
- lista zborów — **„Cofnij publikację”** (`PATCH /congregations/{id}` z `status=draft`),
- panel admina — **Publikuj / Cofnij publikację** (`PATCH /admin/tenants/{id}`).

Zapis się udawał, toast był zielony, a lista (poprawnie odświeżona) pokazywała stary status.

Przy okazji: admin (oraz użytkownicy z kontem utworzonym przy przypisaniu do służby — #041 Bug 2) widzieli
na liście fałszywy szkic **„CHWZ”** — organizacyjny tenant hierarchii kościołów.

## Fix

- [x] `apply_tenant_status_to_address` (`visibility_sync.py`) — zapis `tenants.status` ∈ {draft, published,
  published_unverified} ustawia też `address.status` i synchronizuje `churches.visibility`
  (wołane w `PATCH /congregations/{id}` i `PATCH /admin/tenants/{id}`). `need_verification` i zbór bez
  adresu nie zmieniają adresu.
- [x] `sync_church_visibility_from_address` lustrzanie przepisuje `address.status` → `tenants.status`,
  żeby ekrany czytające `tenants.status` (admin, filtr statusu) zgadzały się z listą.
- [x] Formularz edycji: usunięte zdublowane pole „Status”; zostaje jedno pole „Status publikacji”
  (= status adresu, to samo co widać na liście).
- [x] Lista: organizacyjny tenant `CHWZ` nie jest pokazywany jako szkic (admin ani członek).
- [x] Testy: `test_congregations_public_list.py` (unpublish z listy, publish przez tenant PATCH, admin
  publish/unpublish, `need_verification`, mirror adres → tenant), `test_congregations_authz.py` (org tenant).

## Weryfikacja

- [x] Backend: 539/539 testów
- [ ] Po deployu: `python cli.py db migrate` (084) i ręcznie: „Cofnij publikację” na liście → zbór znika z listy gościa
