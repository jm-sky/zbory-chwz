# Issue 047: Luki w testach i sprzątanie po audycie

**Status:** `todo`
**Created:** 2026-12-21
**Component:** backend `two_factor`, `admin`, `users`, `auth`, `settings`; frontend `auth`, `admin`, `shared/services`
**Related:** [audyt 2026-12-21, T4/Q1/Q2](../reviews/2026-12-21--general-audit.md)

## Luki w testach

Pokrycie linii backendu: 61%. Najsłabsze routery:

| Router | Pokrycie |
|--------|----------|
| `settings/router.py` | 31% |
| `two_factor/router.py` | 34% |
| `admin/router.py` | 38% |
| `users/router.py` | 38% |
| `auth/router.py` | 45% |
| `congregations/router.py` | 48% |
| `tenants/router.py` | 52% |

Frontend: 16 plików specs, głównie utils/composables kongregacji, plus guardy uprawnień i meta tras. Zero testów dla `useAuthStore`,
odświeżania tokena (`shared/store`, interceptory w `shared/services`), stron i komponentów.

- [ ] Backend: happy-path + autoryzacja dla `admin/*`, `users/*`, `two_factor/*` (TOTP setup/disable, passkeys).
- [ ] Backend: `congregations/router.py`, czyli zapis adresu/godzin przez członka bez uprawnień i przez członka z uprawnieniami.
- [ ] Frontend: testy interceptora 401 → refresh → retry oraz logout przy nieudanym refreshu.
- [ ] E2E: ścieżka zalogowanego użytkownika (edycja zboru) — razem z #045.
- [ ] Rozważyć próg pokrycia w CI (`--cov-fail-under`), gdy luki się zmniejszą.

## Sprzątanie

- [ ] Usunąć martwy moduł `src/modules/stats/` i `src/components/layout/TotalsStats.vue` (wołają nieistniejące `/stats/containers`, `/stats/items`; komponent nigdzie niezamontowany). Ewentualnie usunąć też backendowy `stats`, jeśli nie jest potrzebny.
- [ ] `mypy .`: 3 błędy (stuby `types-aiofiles`/`types-requests` (dodać do `requirements.txt` albo nowego `requirements-dev.txt`), typ w `app/core/health_details.py:61`).
- [ ] README/CLAUDE.md: dopisać `pip install -r requirements.txt` przed testami w venv i `pnpm test:e2e`.
