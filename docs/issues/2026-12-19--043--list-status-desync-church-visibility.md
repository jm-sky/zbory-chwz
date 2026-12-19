# Issue 043 — Lista zborów pokazuje stary status po edycji (desync `churches.visibility` ↔ `address.status`)

**Status:** `done` (2026-12-19)
**Created:** 2026-12-19
**Component:** `backend/app/modules/tenants/router.py`, `backend/app/modules/congregations/{router,repositories,import_service}.py`, `backend/app/modules/admin/router.py`
**Related:** [#042](./2026-08-01--042--congregation-list-stale-after-edit.md)

## Problem

Po zmianie statusu zboru (edycja → „Status adresu”) zapis się udaje, strona szczegółów
pokazuje nowy status, ale główna lista (`GET /api/congregations/detailed`) dalej pokazuje stary.
#042 naprawił cache po stronie frontu (query key + PWA) — tym razem przyczyna jest w backendzie.

## Przyczyna (review)

`list_congregations_detailed` → `_build_published_congregations` klasyfikuje zbór jako
opublikowany wg **`churches.visibility == "public"`**, a status do wyświetlenia bierze
z **`congregation_addresses.status`**. `churches.visibility` zostało jednorazowo
zbackfillowane z `address.status` (migracja `080_backfill_church_visibility.py`), ale **nic go
później nie aktualizuje** — endpointy adresu (`POST/PATCH/DELETE /{tenant_id}/address`),
import, admin ani email-import nie dotykają `churches.visibility`, a frontend nie ma UI do
`PATCH /churches/{id}/visibility`. Detail (`_build_congregation_detail`) używa tylko
`address.status`, stąd rozjazd detal ↔ lista.

### Bug 1 — draft → published: lista dalej pokazuje „Szkic”
`church.visibility` zostaje `hidden` → zbór trafia do gałęzi `draft_pairs`, gdzie
`status="draft"` jest **zahardkodowany**. Dodatkowo `draft_addresses` pobiera tylko adresy
o statusie `draft`, więc dla opublikowanego adresu `address is None` → brak miasta/ulicy na liście.
Dla gościa zbór w ogóle nie pojawia się na publicznej liście.

### Bug 2 — published → draft: 500 na całej liście
`church.visibility` zostaje `public`, ale adresu nie ma w `addresses`
(filtr `PUBLIC_ADDRESS_STATUSES`) → `address.status` na `None` → `AttributeError` → 500.
TanStack Query zachowuje poprzednie dane po błędzie refetchu → użytkownik widzi stary status
(a goście/nowe sesje — pustą/błędną listę).

### Bug 3 — nowe zbory
`provisioning.py` tworzy kościół z `visibility="hidden"`; ustawienie adresu na `published`
nie publikuje zboru na liście (ten sam mechanizm co Bug 1).

### Uwaga (UX, poza zakresem)
Formularz edycji ma dwa pola statusu: `status` (tenant, w „Podstawowe informacje”, z
`need_verification`) i `address_status`. Lista pokazuje wyłącznie `address_status` —
zmiana pierwszego nigdy nie będzie widoczna na liście. Do rozważenia osobno
(ukrycie/ujednolicenie pola); nie zmieniamy w tym fixie.

## Plan poprawy

1. [x] **Jedno źródło prawdy + synchronizacja** — helper (np. w `ChurchRepository` lub
   `app/modules/churches/visibility_sync.py`):
   `sync_church_visibility_from_address(db, tenant_id)` ustawia
   `churches.visibility = "public"` gdy adres istnieje i `status ∈ {published, published_unverified}`,
   w przeciwnym razie `"hidden"` (no-op gdy brak wiersza church). Wywołać po każdej zmianie
   statusu / usunięciu adresu, w tej samej transakcji (przed commitem) gdzie się da:
   - `CongregationRepository.create_or_update_address`
   - `PATCH /{tenant_id}/address` (router mutuje `address.status` bezpośrednio)
   - `DELETE /{tenant_id}/address`
   - wszystkie inne miejsca ustawiające `address.status` (import_service, admin router,
     email import — zweryfikować `grep`).
2. [x] **Defensywnie w `_build_published_congregations`** — gdy `address is None`
   (rozjazd danych), pominąć zbór w części opublikowanej (trafi do gałęzi draftów dla
   uprawnionych) zamiast rzucać 500. Branches analogicznie.
3. [x] **Gałąź draftów** — brać adres niezależnie od statusu (np. `get_addresses_by_status` z
   wszystkimi statusami lub nowa metoda `get_addresses_for_tenants`) i zwracać
   `status=address.status if address else "draft"` zamiast hardkodu — o ile status nie jest
   publiczny (wtedy po kroku 1 zbór i tak będzie w części opublikowanej).
4. [x] **Naprawa danych** — migracja `083_resync_church_visibility.py` (idempotentna, ten sam
   algorytm co 080), żeby naprawić rekordy rozjechane od czasu 080.
5. [x] **Testy** (pytest, `tests/integration/congregations/test_congregations_public_list.py`):
   - draft → published przez `PATCH address` → zbór na liście gościa ze `status=published`
   - published → draft → lista zwraca 200, zbór niewidoczny dla gościa, widoczny jako draft dla admina
   - `published_unverified` → widoczny ze swoim statusem
   - rozjazd (church public, address draft, wstawiony ręcznie) → 200, bez 500
   - `DELETE address` → zbór znika z publicznej listy
6. [x] `black` + `mypy` w `backend/`, `pnpm type-check` / `pnpm lint` jeśli ruszany frontend.

## Weryfikacja

- [x] Testy backendu zielone (nowe: 18/18 w `test_congregations_public_list.py`; pełny suite: 28 failed / 505 passed vs 38 / 487 przed zmianą — 28 pre-existing, np. „Church … not found” w testach address/service-times, niezwiązane)
- [ ] Po deployu uruchomić migrację 083
- [ ] Edycja statusu adresu → powrót na listę pokazuje nowy status bez F5

## Notatki z implementacji

- Helper: `app/modules/churches/visibility_sync.py` (`sync_church_visibility_from_address`, flush bez commita).
  Wywoływany w `CongregationRepository.create_or_update_address` / `delete_address` oraz w PATCH adresu
  (przed commitem). Import (`import_service`, `google_contacts`) i CLI idą przez `create_or_update_address`,
  więc są pokryte; `admin/router.py` i `congregations/router.py:156` zmieniają tylko `tenant.status`, nie adres.
- Krok 2: tenant bez publicznego adresu jest pomijany w `_build_published_congregations` (wraz z placówkami).
- Krok 3: użyto istniejącej `get_addresses_for_tenants`.
- Migracja 083 nie jest wpisana do `migrations/README.md` (README nie wymienia 080–082).
- Pozostałe w repo błędy mypy (41) i 5 plików black (tests/conftest itp.) są sprzed zmiany; pliki ruszone są czyste.
