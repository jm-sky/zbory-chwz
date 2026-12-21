# Audyt ogólny: bezpieczeństwo API, testy, CI, zależności

**Status:** `done`
**Data:** 2026-12-21
**Autor:** AI (Claude Opus 5.5) na zlecenie J. Madeyski
**Wersja:** v1.2.0 (`develop` @ `0cbfeec`)
**Rejestr:** [docs/AUDITS.md](../AUDITS.md)

Legenda: ✅ potwierdzone (uruchomione albo sprawdzone w kodzie) · 🟡 wniosek albo założenie · ❓ otwarte

---

## Podsumowanie

Po serii poprawek (#041–#044) sprawdziłem całość: autoryzację wszystkich endpointów, guardy frontendu,
stan testów, CI i zależności.

- **1 krytyczna luka (naprawiona):** router `/api/logs/*` był bez żadnej autoryzacji. Każdy mógł czytać logi aplikacji,
  dopisywać wpisy i kasować je (`DELETE /api/logs/cleanup?days=1`).
- **Testy istniały, ale nic ich nie uruchamiało.** CI przed deployem robił tylko lint i type-check.
- **Nie było e2e.** `playwright.config.ts` był pozostałością scrapera innego serwisu.
- Guard frontendu przepuszczał anonima na edycję zboru i do własnego profilu (naprawione).
- `pnpm audit --prod`: 2 critical, 30 high (→ #046).

## Zakres i metoda

| Obszar | Jak |
|--------|-----|
| Autoryzacja API | Introspekcja `app.routes` (142 endpointów `/api`, drzewa zależności) i wywołanie **każdego** endpointu anonimowo ✅ |
| Guardy frontendu | Przegląd `meta` tras i przejście w Playwright z zamockowanym API ✅ |
| Testy | `pnpm test:run`, `pytest` (venv), `pytest --cov` ✅ |
| CI | `.github/workflows/deploy.yml` ✅ |
| Zależności | `pnpm audit --prod` ✅. Pythona nie audytowałem (brak `pip-audit`) ❓ |

**Poza zakresem:** UX (temat odłożony → #045), wydajność, a11y, konfiguracja serwera/Caddy, warstwa widoczności pól
per rola (pokrywają ją istniejące testy integracyjne, nie audytowałem jej ponownie).

## Stan testów: przed i po

| | Przed | Po |
|--|-------|-----|
| Frontend unit (Vitest) | 15 plików, 129 testów ✅ | 16 plików, 132 testy ✅ |
| Backend (pytest) | 539 testów ✅ (po `pip install -r requirements.txt`, bo lokalny venv był nieaktualny, brakowało `rapidfuzz`) | 673 testy ✅ |
| E2E (Playwright) | brak | 13 scenariuszy × 2 viewporty (desktop, mobile) = 26 ✅ |
| CI | tylko przed deployem (`main`): lint, type-check | `develop`, PR i przed deployem: lint, type-check, vitest, pytest, e2e |
| Pokrycie backendu | 61% (`pytest --cov=app`) | ~bez zmian (nowe testy są przekrojowe, nie zwiększają linii) |

## Findings

| ID | Ważność | Obszar | Opis | Stan |
|----|---------|--------|------|------|
| S1 | **critical** | API | `/api/logs/*` bez autoryzacji: odczyt logów (traceback, `user_id`, `extra_data`), dopisywanie i `DELETE /cleanup`. CSRF nie chroni, bo token double-submit jest publiczny (`GET /api/auth/csrf-token`). `backend/app/api/router.py`, `backend/app/modules/logs/router.py` | ✅ naprawione |
| S2 | low | API | `GET /api/stats/users` publiczne (liczba użytkowników, przyrost w miesiącu) | ✅ naprawione |
| S3 | medium | Frontend | Trasy `congregationEdit` (`/congregations/:id/edit`), `profile` i `profileEdit` bez `requiresAuth`. Anonim wchodził na edycję zboru i strona odpalała 9 zapytań API, zanim sama przekierowała na listę. Danych nie wyciekało, bo backend odpowiadał 401. `src/modules/congregations/routes.ts`, `src/modules/user/routes.ts` | ✅ naprawione |
| T1 | high | CI | Deploy na `main` nie czekał na testy. Regresje (np. #042–#044) mogły trafić na produkcję przy zielonym CI | ✅ naprawione (workflow) ❓ do potwierdzenia pierwszym przebiegiem na GitHub |
| T2 | high | Testy | Brak e2e. `playwright.config.ts` wskazywał na `https://militaria.pl` i nieistniejący skrypt `find-products` | ✅ naprawione |
| T3 | medium | Testy | Lokalny venv backendu był nieaktualny względem `requirements.txt`, przez co testy nie startowały bez Dockera | ✅ zsynchronizowany lokalnie. 🟡 warto dopisać do README krok `pip install -r requirements.txt` |
| T4 | medium | Testy | Słabo pokryte routery (pokrycie linii): `two_factor` 34%, `admin` 38%, `users` 38%, `settings` 31%, `auth` 45%, `congregations` 48%, `tenants` 52%. Frontend: testy głównie dla utils/composables kongregacji, zero dla `auth`, `admin`, stores, interceptorów API | → #047 |
| D1 | high | Zależności | `pnpm audit --prod`: 2 critical (`vite` <7.3.8: RCE dev servera; `maplibre-gl` <5.24.1: XSS sanitizer), 30 high (m.in. `vue-i18n`/`@intlify/*` XSS, `axios` <1.20, `markdown-it`, `zod`) | → #046 |
| Q1 | low | Jakość | Martwy kod z szablonu: `src/modules/stats/` (wywołuje nieistniejące `/stats/containers`, `/stats/items`), `TotalsStats.vue` niezamontowany nigdzie | → #047 |
| Q2 | low | Jakość | `mypy .` zgłasza 3 błędy niezwiązane z tym audytem: brak stubów `aiofiles`/`requests` w venv i typ w `app/core/health_details.py:61` | → #047 |
| Q3 | info | API | `GET /api/users/{id}/public` rozróżnia 404 (brak usera) i 403 (profil prywatny), czyli pozwala sprawdzić, czy ID istnieje. Przy ID typu ULID ryzyko jest pomijalne 🟡 | bez akcji |

### Publiczne endpointy po audycie (świadomie)

19 tras odpowiada anonimowo, wszystkie z założenia publiczne: health, CSRF, logowanie, rejestracja, reset hasła,
weryfikacja e-maila, przyjęcie zaproszenia, OAuth, drugi składnik przy logowaniu, publiczna lista i profil zboru (filtrowane
po widoczności, testy w `test_congregation_detail.py`), share-link po tokenie, opt-in publiczny profil użytkownika.
Lista z uzasadnieniami: `PUBLIC_ROUTES` w `backend/tests/integration/security/test_route_auth_guard.py`.

## Co zostało zrobione

**Backend**
- `backend/app/api/router.py`: `logs` i `stats` zamontowane z `dependencies=[Depends(require_admin_or_owner)]`
  (na poziomie routera, więc żaden przyszły endpoint w tych modułach nie wymknie się spod ochrony).
- `tests/integration/security/test_route_auth_guard.py`: wywołuje **każdy** endpoint `/api/*` bez poświadczeń i wymaga 401/403,
  poza jawną listą `PUBLIC_ROUTES`. Nowy endpoint bez `CurrentUser` zablokuje CI. Pilnuje też, żeby allowlista nie miała nieaktualnych wpisów.
- `tests/integration/security/test_logs_stats_access.py`: regresja S1/S2 (anonim → 401, zwykły użytkownik → 403).

**Frontend**
- `requiresAuth: true` dla `congregationEdit`, `profile`, `profileEdit`.
- `src/router/routes.spec.ts`: statyczny strażnik. Każda trasa z `layout: 'authenticated'` musi mieć `requiresAuth`,
  chyba że jest na jawnej liście publicznych (dashboard dla gościa, strony informacyjne, publiczny profil).

**E2E** (`e2e/`, `pnpm test:e2e`)
- `e2e/support/mockApi.ts`: backend zastąpiony `page.route`, więc nie trzeba Dockera ani bazy. Nieznane endpointy dostają 401
  i trafiają na listę `unexpected`, a testy publicznych stron sprawdzają, że strona woła **tylko** publiczne API.
- `public.spec.ts`: landing z listą, brak dialogu „sesja wygasła” dla gościa, wyszukiwarka, szczegóły zboru, brak akcji edycji
  dla gościa, strona 404.
- `auth.spec.ts`: guardy (edycja zboru, profil, admin, grupy, katalog osób → login z `redirectTo`, bez zapytań do chronionego API),
  walidacja formularza logowania, przywrócona sesja otwiera profil.
- Sprawdzone, że test guardu **failuje** po cofnięciu poprawki S3 ✅.
- `playwright.config.ts` przepisany pod `e2e/`, z projektami desktop i mobile (Pixel 7) i własnym serwerem Vite na porcie 5180.
  Skrypty w `scripts/playwright/` (screenshoty UX) działają jak dotąd, bo nie korzystały z tego configu.

**CI** (`.github/workflows/ci.yml`, `.github/workflows/deploy.yml`)
- Nowy `ci.yml` (lint, type-check, vitest, pytest, e2e) uruchamiany na push do `develop`, na PR i jako reusable workflow.
  `deploy.yml` woła go przez `uses:` i deployuje dopiero po jego zielonym wyniku.
- Pytest sprawdziłem w kopii bez `backend/.env` (tak jak będzie w CI): 673 testy ✅.

## Rekomendacje (kolejność)

1. **#046**: aktualizacja zależności (`vite`, `vue-i18n`, `axios`, `maplibre-gl`, `markdown-it`, `zod`) i `pip-audit` dla backendu.
2. **#047**: testy routerów `two_factor`, `admin`, `users`, `auth`. Testy frontu dla `useAuthStore`, interceptora refresh tokena
   i `apiClient`. Do tego usunięcie martwego modułu `stats` i naprawa 3 błędów mypy.
3. **#045**: przegląd UX edycji i publikacji zboru, z rozbudową e2e o ścieżkę zalogowanego edytora (edycja → zapis → publikacja → lista).
4. Kolejne audyty wg tabeli „czego jeszcze nie audytowano” w [AUDITS.md](../AUDITS.md).

## Review zmian (przed commitem)

Zmiany przejrzał osobny agent AI (sub-agent Claude). Nic blokującego. Przed commitem uwzględniono:
test strażnika wymaga dokładnie 401 (403 mogło pochodzić od CSRF i dawać fałszywie zielony wynik), CI uruchamiane na `develop`
i PR (`ci.yml`), liczba endpointów (142), `waitForLoadState('networkidle')` przed negatywnymi asercjami e2e.
Odłożone (opcjonalne): cache przeglądarek Playwright i `timeout-minutes` w CI, e2e na `vite preview` zamiast dev servera.
