# Rejestr audytów

Jedna lista wszystkich audytów i przeglądów projektu: co sprawdzano, kiedy i kto.
Szczegóły każdego audytu są w podlinkowanym pliku (zwykle `docs/reviews/`).

## Jak dopisać audyt

1. Raport: `docs/reviews/YYYY-MM-DD--<rodzaj>-audit.md` (findings z ważnością i ścieżkami plików).
2. Dodaj wiersz **na górze** tabeli poniżej.
3. Follow-upy wpisz jako issues (`docs/issues/README.md`), a w kolumnie *Follow-up* podaj ich numery.
4. Wiersz w `docs/reviews/README.md` (indeks plików).

**Rodzaj:** `ogólny` · `bezpieczeństwo` · `testy` · `ux` · `wydajność` · `jakość kodu` · `zależności` · `a11y`
**Autor:** kto przeprowadził (osoba albo `AI (model)` + osoba zlecająca).

## Rejestr

| Data | Audyt | Rodzaj | Zakres | Autor | Raport | Follow-up |
|------|-------|--------|--------|-------|--------|-----------|
| 2026-12-21 | Audyt ogólny: bezpieczeństwo API, testy, CI, zależności | ogólny · bezpieczeństwo · testy | Cały backend (142 endpointów `/api`), routing frontendu, CI, `pnpm audit` | AI (Claude Opus 5.5) na zlecenie J. Madeyski | [2026-12-21--general-audit.md](reviews/2026-12-21--general-audit.md) | #045, #046, #047 |
| 2026-07-21 | Design & UX review | ux | Główne ekrany, desktop + mobile, 50 screenshotów | ❓ (plik dodał J. Madeyski) | [2026-07-21--design-ux-review.md](reviews/2026-07-21--design-ux-review.md) | — |
| 2026-07-10 | Platforma zborów: plan, security, jakość, UX | bezpieczeństwo · jakość kodu | `churches`, `congregations`, `tenants`, migracje 056–059 | ❓ (plik dodał J. Madeyski) | [2026-07-10--church-platform-review.md](reviews/2026-07-10--church-platform-review.md) | #007 |
| 2026-07-10 | Security review — ACL hardening | bezpieczeństwo | Egzekwowanie ACL na endpointach | ❓ (plik dodał J. Madeyski) | [issue 027](issues/2026-07-10--027--security-review-acl-hardening.md) | #016, #017, #030, #031 |
| 2026-07-09 | Analiza `returnTo` / `from` | jakość kodu | Parametry nawigacji w routerze | ❓ (plik dodał J. Madeyski) | [2026-07-09--query-params-analysis.md](reviews/2026-07-09--query-params-analysis.md) | — |

### Odziedziczone z szablonu (Gear Stack)

Te pliki pochodzą z projektu-szablonu (treść odnosi się do Gear Stack) i powstały przed tym repo
(pierwszy commit: 2025-11-18). **Nie są audytami zbory-chwz.** Wymieniam je tu, żeby nikt nie wziął ich za aktualne.

| Data w nazwie | Plik | Rodzaj |
|---------------|------|--------|
| 2025-12-02 | [performance-analysis](reviews/2025-12-02--performance-analysis.md), [performance-trace](reviews/2025-12-02--performance-trace.md), [performance-testing](reviews/2025-12-02--performance-testing.md), [lighthouse-critical-path](reviews/2025-12-02--lighthouse-critical-path.md) | wydajność |
| 2025-12-05…09 | [refactor/](reviews/refactor/README.md) | jakość kodu |
| 2025-01-27 | [services-analysis](reviews/2025-01-27--services-analysis.md), [backend-frontend-comparison](reviews/2025-01-27--backend-frontend-comparison.md) | jakość kodu |
| 2025-01-20 | [ux-review](reviews/2025-01-20--ux-review.md) | ux |
| 2024-12-24 | [plans/security-improvement](plans/2024-12-24--security-improvement.md) | bezpieczeństwo |

## Pokrycie: czego jeszcze nie audytowano

| Obszar | Ostatni audyt | Uwagi |
|--------|---------------|-------|
| Bezpieczeństwo — autoryzacja endpointów | 2026-12-21 | Pilnuje tego test `tests/integration/security/test_route_auth_guard.py` |
| Bezpieczeństwo — warstwa widoczności danych (IDOR, pola per rola) | 2026-07-10 (częściowo) | Warto zrobić osobny audyt z macierzą ról × pól |
| Bezpieczeństwo — nagłówki, CSP, Caddy, sekrety na serwerze | brak | |
| UX — edycja i publikacja zboru | brak (jest tylko UX-4 z 2026-07-21) | Temat na później: #045 |
| Wydajność (zbory-chwz) | brak | Pliki z 2025-12 dotyczą Gear Stack |
| Dostępność (a11y) | brak (wątki w design review) | |
| Zależności | 2026-12-21 | #046 |
