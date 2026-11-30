# 07 - Stanfood

**Finding: history exists.** Stanfood's Convex backend retains menus for past dates and serves them via the same public query the UI uses (`menu:day`, arg `{day:"M-D-YYYY"}`; deployment handsome-viper-266.convex.cloud; also `GET stanfood.live/api/today?day=...`). UI itself only shows today/tomorrow, but the query accepts any date.

Probes: empty for 2024-01-01 .. 2024-03-15 and 2023-10-01; populated 2024-04-01, 2024-05-01, 2024-05-15, 2024-06-01, 2024-12-01, 2025-01-15, 2025-06-01, 2026-03-01, 2026-10-20, 2026-11-02. Earliest data lies between 2024-03-16 and 2024-04-01.

Retrieved (see external-datasets/stanfood/README.md): 2024-08-04 -> 2026-09-14, 772 days, 710 non-empty, 166,014 rows, 9 halls + FloMo conferences, breakfast/lunch/dinner. Fields: dish name, hall, meal, allergen/diet tag list, photo URL. No ingredients/descriptions/trace allergens. Fills the 2025-01 -> 2026-09-14 gap for all halls (minus break closures). Not fetched: 2024-04 -> 2024-08-03 (~125 days; request cap) -- easy follow-up.

Next: ask the maintainer for permission/export; use the 2024-04..08 remainder, cross-check Arrillaga against entree.today overlap.

## Update (2nd pass)
Fetched 2024-03-10 -> 2024-08-03 and 2026-09-15 -> 2026-11-01. **Earliest date with data: 2024-03-27.** Raw now 967 days, 2024-03-10 -> 2026-11-01.
Cross-validation vs NeilMin (47 days, 1,012 hall/meal pairs, brunch excluded, normalized dish names): 83.0% identical sets; dish-name Jaccard 0.83 (14,664 shared of ~16.1k each). Good agreement, not exact; Stanfood is usable for gap filling at dish-name level only.
