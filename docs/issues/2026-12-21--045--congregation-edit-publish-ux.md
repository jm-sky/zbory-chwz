# Issue 045: UX edycji i publikacji zboru

**Status:** `todo` (temat na później)
**Created:** 2026-12-21
**Component:** `src/modules/congregations/pages/EditCongregationPage.vue` (~800 linii), sekcje `ChurchPeopleSection`, `ChurchBranchesSection`, `ShareLinksSection`, `ChangeHistorySection`
**Related:** [design-ux-review UX-4](../reviews/2026-07-21--design-ux-review.md) · [#044](./2026-12-19--044--list-ignores-tenant-status-writes.md) · [audyt 2026-12-21](../reviews/2026-12-21--general-audit.md)

## Problem (zgłoszenie użytkownika)

Edycja zboru i publikacja są niewygodne. Szczegóły do zebrania przy przeglądzie UX.

## Co już wiadomo (z kodu i wcześniejszych przeglądów)

- ✅ Jedna długa strona z 7 sekcjami: podstawowe informacje, adres, godziny nabożeństw, ludzie i służby, placówki,
  linki udostępniania, historia zmian. Na mobile trzeba dużo przewijać (UX-4 z 2026-07-21).
- ✅ Trzy osobne formularze z osobnymi przyciskami „Zapisz” (podstawowe, adres, godziny). Pozostałe sekcje zapisują się po swojemu.
  Łatwo zapisać jedną sekcję i zapomnieć o innej.
- ✅ „Status publikacji” to pole w formularzu **adresu** (`address_status`). Publikacja nie jest osobną, widoczną akcją.
  Po #044 to jedyne źródło statusu dla listy.
- 🟡 Brak podglądu „jak zbór wygląda publicznie” przed publikacją.
- 🟡 Brak informacji, czego brakuje do publikacji (jest `CongregationCompletenessIndicator`, do sprawdzenia, czy jest widoczny w edycji).

## Do zrobienia (przy podjęciu tematu)

- [ ] Przegląd UX z użytkownikiem: główne ścieżki (szybka poprawka godzin, uzupełnienie nowego zboru, publikacja).
- [ ] Propozycja układu: sub-nav/kotwice albo zakładki, wyraźna akcja **Publikuj / Cofnij publikację** w nagłówku, wskaźnik niezapisanych zmian.
- [ ] Podgląd publiczny przed publikacją.
- [ ] E2E zalogowanego edytora: edycja → zapis → publikacja → widoczność na liście (rozbudowa `e2e/`).
- [ ] Wpis w [rejestrze audytów](../AUDITS.md) jako audyt `ux`.
