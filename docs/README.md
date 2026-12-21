# Dokumentacja Zbory CHWZ

Ten katalog zawiera dokumentację projektu Zbory CHWZ.

## Główne dokumenty

- **[ROADMAP.md](./ROADMAP.md)** — punkt wejścia — przegląd roadmap i statusów funkcji
- **[AUDITS.md](./AUDITS.md)** — rejestr audytów (audyt, zakres, data, autor)

## Workflow (issues, plans, reviews, deployment)

| Katalog | Przeznaczenie |
|---------|---------------|
| [issues/](./issues/README.md) | Błędy, usprawnienia, backporty ze wspólnego core |
| [plans/](./plans/README.md) | Plany implementacji funkcji i większych zmian |
| [reviews/](./reviews/README.md) | Analizy, przeglądy (UX, performance, security, jakość kodu) |
| [deployment/](./deployment/README.md) | Runbooki deploymentu, Caddy, hardening Docker/DB |

Statusy: `todo` · `planned` · `in progress` · `done` · `verification needed`

## Konwencja nazewnictwa

Pliki w podkatalogach: `YYYY-MM-DD--slug.md` (issues dodatkowo: `YYYY-MM-DD--NNN--slug.md`).

Każdy katalog ma `README.md` z indeksem.

---

**Ostatnia aktualizacja:** 2026-07-09
