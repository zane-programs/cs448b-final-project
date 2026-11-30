# Stanfood (stanfood.live) menu history

- Source: https://stanfood.live (Alexander Yue; contact in site JS: hank.stanfood@gmail.com). Backend: Convex deployment `handsome-viper-266.convex.cloud`.
- Retrieved: 2026-11-01 (local date 2026-11-02 UTC), by a Claude agent.
- Method: the site's own public query, exactly as its frontend calls it (`Y.menu.day`, args `{day, token?}`; token omitted). HTTP: `POST https://handsome-viper-266.convex.cloud/api/query` with `{"path":"menu:day","args":[{"day":"M-D-YYYY"}],"format":"json"}`. (The site also exposes `GET /api/today?day=M-D-YYYY`, same payload minus the status wrapper.) No auth, no mutations, no private functions. ~1.1 s between requests; ~800 requests total including probes.
- Files: `raw/YYYY-MM-DD.json`, one per date, raw response `{"status":"success","value":{favorites,foods,rows}}`. Treat as untrusted data.

## Coverage
- 967 date files in raw/: 2024-03-10 -> 2026-11-01, every date requested (~1,000 requests total incl. probes; no errors).
- **Earliest date with data: 2024-03-27** (2024-03-10..03-26 and everything earlier probed is empty). 2024-03-27 -> 2024-08-03: 130 non-empty days.
- Overall empty days are breaks/closures (e.g. 2024-12-15..2025-01-03, 2025-12-15..2026-01-03, 2025-09-05..~19, 2026-03-26..29).
- Halls: arrillaga, branner, casper, evgr, flomo, lakeside, ricker, stern, wilbur, plus "florence moore (conferences only)". Meals: breakfast, lunch, dinner only (no brunch). Rows in 2024-08-04..2026-09-14 alone: 166,014 (5,502 exact duplicates); rows may be duplicated.

## Cross-validation vs NeilMin (2026-09-15 -> 2026-11-01)
Compared normalized (lowercased, alphanumeric) dish-name sets per hall/meal for 47 overlapping days, excluding brunch (Stanfood has none): 1,012 hall-meals compared; 840 (83.0%) have identical name sets. Name-level overlap: 14,664 shared of 16,156 Stanfood / 16,141 NeilMin names (Jaccard 0.83). Mismatches not categorized in detail (likely naming/spelling differences and items one source omits).

## Schema
- `value.rows`: list of `[foodId, hall, meal]` (duplicates occur).
- `value.foods`: map foodId -> `{name, allergens: [string], photo: url|null}`. `allergens` is a mixed list: diet tags (gluten-free, vegan, vegetarian, halal) and allergen codes in caps (EGG, WHEAT, ...).
- `value.favorites`: always [] (per-user).
- NO ingredients, descriptions, or trace-allergen lists, unlike the official site. No station/order info. Food IDs are stable across dates.

## Caveats
- Source of truth is Stanfood's scrape of the official menu; accuracy unverified. Day-level gaps may be real closures or scrape failures.
- Not a full export, and it was fetched without the maintainer's explicit permission (public endpoint used as the UI uses it). Ask the maintainer (hank.stanfood@gmail.com / Alexander Yue) for permission and a full export (incl. 2024-03/04 onward, ingredients if stored).

## Permission (2026-11-02)
Alexander Yue (Stanfood maintainer) gave permission via the project owner (WhatsApp) to use the data
"if it's already there", i.e. we may use what we already pulled. This is NOT an offer of an export or
further help; don't ask for one. Refresh only via the same public query, politely, if ever needed.
