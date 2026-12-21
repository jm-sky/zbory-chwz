# Issue 046: Podatności w zależnościach (npm 2 critical / 30 high)

**Status:** `todo`
**Created:** 2026-12-21
**Component:** `package.json`, `pnpm-lock.yaml`, `backend/requirements.txt`
**Related:** [audyt 2026-12-21, D1](../reviews/2026-12-21--general-audit.md)

## Problem

`pnpm audit --prod` (2026-12-21): 58 podatności, w tym 4 low, 22 moderate, 30 high i 2 critical.

| Pakiet | Wersja naprawiona | Uwagi |
|--------|-------------------|-------|
| `vite` | ≥7.3.8 | critical: RCE dev servera wystawionego w sieci (dotyczy dev, nie buildu) |
| `maplibre-gl` | ≥5.24.1 | critical: XSS (bypass sanitizera) |
| `vue-i18n`, `@intlify/core-base`, `@intlify/shared` | ≥11.4.19 | high: XSS w tłumaczeniach z HTML, prototype pollution |
| `axios` | ≥1.20.0 | high: kilka (większość dotyczy adaptera Node, nie przeglądarki) |
| `markdown-it` | ≥14.3.3 | high: ReDoS / kwadratowa złożoność |
| `zod` | ≥4.6.6 | high: wyczerpanie pamięci |
| `@vue/server-renderer` | ≥3.5.42 | high (SSR nieużywany) 🟡 |
| `brace-expansion`, `browserslist`, `nanoid`, `follow-redirects`, `source-map-js` | różne | narzędzia buildu / zależności przechodnie |

## Niepinowane zależności backendu

`backend/requirements.txt` używa `>=` bez górnych granic. Pierwszy przebieg nowego CI (2026-12-21) zainstalował
FastAPI 0.168.3 / Starlette 1.11.2, podczas gdy lokalny venv ma FastAPI 0.128.0 / Starlette 0.50.0. Nowy FastAPI zmienił
wewnętrzną reprezentację dołączonych routerów (`app.routes` nie zawiera już ich `APIRoute`). Test strażnika auth został
na to uodporniony. 🟡 Obraz produkcyjny (`backend/Dockerfile`) instaluje z tego samego pliku, więc przy każdym buildzie
może dostać inne wersje niż te, na których testowano.

## Do zrobienia

- [ ] `pnpm update` dla bezpośrednich zależności, `pnpm.overrides` dla przechodnich.
- [ ] `pnpm build`, `pnpm test:run`, `pnpm test:e2e` po aktualizacji.
- [ ] Backend: `pip-audit -r backend/requirements.txt` (nie było uruchamiane) ❓
- [ ] Rozważyć `pnpm audit --prod --audit-level=critical` w CI.
- [ ] Przypiąć wersje backendu (lock: `pip-compile`/`uv pip compile` → `requirements.lock`), żeby CI i obraz produkcyjny instalowały te same wersje.
