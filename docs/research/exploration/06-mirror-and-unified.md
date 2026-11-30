# 06 — Mirrors locked in, git history mined, unified dataset built

_2026-11-01 · data-engineering pass. Everything here is reproducible with `pipeline/mine_git_history.py`
and `pipeline/build_unified.py` (see `pipeline/README.md`)._

## 1. Mirrors

| mirror | HEAD | commits | data range in tree |
|---|---|---|---|
| `external-datasets/NeilMin__better-stanford-dining-menu/repo` | `f3d56e2ee3169826a23ac9721a4f19e0bacc9553` (2026-11-02T02:01Z) | 428 (first 2026-09-15) | archive 2026-09-15 → 10-31 (47 d, none missing) + live 11-01 → 11-07 |
| `external-datasets/matmat202__stanford-dining-menus/repo` | `d1c861a0bdc792f4b84c6532ddd7a12bddb2ccbd` (2026-11-01T05:41-06:00) | 68 (first 2026-10-17) | site.json window 11-01 → 11-07; history.json 10-17 → 11-07 |

Full clones (all refs; only `main` exists), checked out, **no code run**. Each folder has a `README.md`
(source, clone date, commit, coverage, schema, caveats); the clone sits in `repo/` so our README does not
overwrite theirs, and `recovered/` holds what was mined from history.

**GitHub extras:** neither repo has releases or tags. NeilMin has 48 unexpired Actions artifacts
(2026-09-26 → 11-02: `github-pages` site builds, image `shard-*`, `briefs`, `bakeoff-*` image-model trials);
matmat202 has 5 `github-pages` builds. All are derived from git content (the site only ships the live
window), so none was downloaded.

## 2. What git history added

**NeilMin — no extra days, but a lot of "menu revision" data.**
- The very first commit already contained 09-15 … 09-21; there is nothing before 2026-09-15 anywhere in
  history, and every date ever present in `live/` (or the pre-09-17 flat `data/menus/`) reached `archive/`.
- 896 distinct versions of the 54 day-files (1–23 versions per date; scraped up to 4×/day from ~6 days ahead).
- **2,464 dish-entries were listed in an earlier forecast and then removed/replaced before the day**
  (`recovered/menu_revisions.csv.gz`, `in_final=False`; per-date counts in `recovered/history_summary.csv`).
  Whole services also vanished: Gerhard Casper Breakfast (09-21…23, dropped from all future days on 09-18)
  and Stern Breakfast (09-25…27, dropped 09-25). Kept separate from `dishes` (planned ≠ served).
- **Gap-period specials:** `data/specials/` holds 3 R&DE dinner-specials posters that the repo never parsed,
  from inside the 2025–26 gap — Nov 17–28 2025, Mar 2–13 2026, Aug 3–14 2026. Transcribed by hand into
  `recovered/gap_specials_from_pdfs.csv` (35 hall×week rows; Aug 2026 shows only Stern/FloMo/Ricker open;
  Thanksgiving week 2025 most halls closed). Their tests also reference
  `rde.stanford.edu/sites/default/files/2025-05/May2025DiningHallsMonthlyCalendar.pptx%20(1).pdf` →
  **lead for the source-hunting agents:** R&DE's Drupal `sites/default/files/YYYY-MM/` folder keeps old
  specials/monthly calendars online; enumerate it (and Wayback snapshots of it) for 2025 posters.

**matmat202 — one extra day and full detail.**
- Flattening all 43 committed `site.json` versions (`recovered/site_snapshots_all.csv.gz`, 104,877 rows) gives
  **full-detail menus (ingredients/allergens/tags) for 22 dates, 2026-10-17 → 11-07** — a day earlier than its
  README/`history.json` start, and far richer than `history.json`, which logs only a subset of dish names
  (same-day Jaccard vs site.json ≈ 0.43).
- `history.json` union over its 37 versions: 4,559 entries vs 3,094 in HEAD (`recovered/history_union.csv`).
- Every distinct version of trucks (30), meal plans (24), specials (8), libraries (4), cafés (2), halls (2),
  pay, rec → `recovered/aux_versions/` (truck-days 2026-10-26 → 11-06).
- No date is unique to matmat202 (NeilMin covers all 477 of its services); it is a valuable independent
  second capture: NeilMin vs matmat202 dish sets mean Jaccard 0.97 (89% identical); on 7,381 shared dish rows
  allergens, trace allergens, all diet flags and ingredients agree 100%. Differences = intraday R&DE edits.

**mayahg/entree.today (mirrored by another agent) — correction:** its `api.json` history looked like it
added 24 of entree's 73 missing dates, but every one of those (2023-06-21, 2023-12-13 → 2024-01-05) is the
bot's error text *"Sorry, we weren't able to determine today's meals."*. **It adds no real day.** Its older
`Foods.csv` exports are a strict subset of FoodsFinal (719/719 services identical).

## 3. entree.today `FoodsFinal.csv` profile

- **Coverage:** Arrillaga only, 2022-05-11 → 2024-12-13: **875 of 948 calendar days**; 21,972 dish-services;
  1,095 dish names; 1,736 ingredient strings.
- **Missing days (73):** 2022-06-14→06-17 (4), 2022-11-12, **2022-12-15→2023-01-06 (23, winter break)**, 2023-02-19,
  2023-06-21, **2023-12-14→2024-01-05 (23, winter break)**, 2024-01-23, 2024-08-26→09-01 (7),
  2024-09-05→09-16 (12). Summers are covered (AFDC runs summer service).
- **Meals:** 824 dates with B/L/D; 49 lunch+dinner only (32 weekends); 2 breakfast+lunch only (2022-06-24,
  2023-12-13). 218/250 weekend dates still have a "breakfast" (in 2026 AFDC has no weekend breakfast — label
  or policy difference). Mean dishes/meal: breakfast 5.8, lunch 9.5, dinner 10.1.
- **`Index`** = the dish's 0-based position in the R&DE menu list for that meal (slot order is stable, e.g.
  breakfast 1 Scrambled Eggs … 6 Waffles); each (date, meal, dish) has exactly one Index; sequences have gaps
  in 70% of meals = items the scraper skipped (likely items without ingredient lists — unverified).
- **Duplicates:** 3,394 exact-duplicate rows (**2.12%**). 340 dish-services list their whole ingredient list
  2–4× (Performance Bar, Seasonal Steamed Vegetables, …) — collapsed in the unified table; 749 have legit
  partial repeats ("salt" twice in a recipe) — kept.
- **Quality issues:** Index collisions on 2022-11-13, 2023-11-06, 2024-11-17 (two menu versions merged under
  one date; 2022-11-12 is missing, so its menu likely sits under 11-13) → flagged in `quality_note`; 7 empty
  ingredient rows; 29 dishes with inconsistent V/VG/GF flags across days; Vegetarian/Vegan mutually exclusive
  (vegan ⇒ Vegetarian=False); case-variant and curly-quote names; file not date-sorted; no allergens.
  Ingredient rows are top-level comma splits with sub-ingredients kept in parentheses.

## 4. Unified dataset (`data/unified/`) — first build, before Stanfood (current numbers: §6)

`dishes.parquet`/`.csv`: **48,599 dish rows · 972 dates · 4,472 hall-meal services · 2,241 dish names**
(4,999 rows provisional = forecast menus for 2026-11-01→07 and kevintran's forward windows).

| source (priority) | kept rows | dates | range |
|---|---|---|---|
| neilmin (10) | 18,532 | 54 | 2026-09-15 → 11-07 |
| flammingfrost (20) | 2,349 | 13 | 2025-03-17 → 03-29 |
| kevintran (25) | 4,076 | 22 | 2025-05-06 → 05-29 |
| maleeka_sql (25) | 1,651 | 7 | 2025-11-08 → 11-14 |
| deanbarrow_savor (25) | 19 | 1 | 2026-02-15 (Wilbur lunch) |
| entree_today (40) | 21,972 | 875 | 2022-05-11 → 2024-12-13 |
| matmat202_site (30), entree_mayahg_foods_csv (41), entree_mayahg_api_history (60), matmat202_history (90) | 0 (fully overlapped; provenance in `also_in_sources`) | | |

By hall: Arrillaga 971 dates (2022→2026); every other hall only 2025-03 onward — Wilbur 94, Lakeside 96,
FloMo 95, Ricker 89, Stern 89, Gerhard Casper 82, Branner 75, EVGR 28 (2025 only; EVGR publishes no menu in 2026).

**No data for ANY hall (≥3 d):** 2022-06-14→17, 2022-12-15→2023-01-06, 2023-12-14→2024-01-05, 2024-08-26→09-01,
2024-09-05→09-16, **2024-12-14→2025-03-16 (93 d), 2025-03-30→05-05 (37 d), 2025-05-30→11-07 (162 d),
2025-11-15→2026-02-14 (92 d), 2026-02-16→09-14 (211 d)**. Non-Arrillaga halls have nothing before 2025-03-17.
Per-hall lists: `pipeline/README.md` (auto-generated) and `data/unified/gaps_by_hall.csv`.

## 5. Caveats for analysis

- **Era/hall bias:** 2022–24 is Arrillaga-only and has no allergens/halal; 2025 is 4 scattered weeks;
  2026 is all halls. Don't compare halls across eras.
- **Halal:** R&DE stopped emitting the halal tag on 2026-10-20 (both scrapers agree); kevintran never sets it.
  `is_halal` is NA there, not False.
- Gaps can't be split into "closed" vs "not scraped" (Branner/Casper weekends, breaks, summer are real closures).
- Menus change intraday and in the days before service; we keep each source's *last* snapshot.
  `provisional=True` rows were last seen before their date.
- Stations ("Burger Bar", "Chef's Choice …") have no ingredients (~2% of rows).
- Brunch is canonicalized to Lunch (`meal_raw` keeps the original label).
- Not adapted: davidmaemoto (2 undated nutrition snapshots), OSF study files, `wayback/` and `stanfood/`
  raw HTML (still being collected by other agents; need an rdeapps-HTML adapter once final).


## 6. Update — Stanfood added; entree date fix; service validity

### 6.1 Current unified table
`dishes`: **218,162 rows · 1,526 dates · 18,151 hall-meal services · 3,282 dish names.** Kept rows by source:
stanfood 169,576 (840 dates, 2024-03-27 → 2026-11-01; priority 45, so it loses to every official full
scrape and to entree.today) · entree_today 21,959 · neilmin 18,532 · kevintran 4,076 · flammingfrost 2,349 ·
maleeka 1,651 · deanbarrow 19. Stanfood raw 207,221 rows → 200,937 after exact-duplicate / same-name drops.
5,816 entree rows (Arrillaga 2024) got allergens from Stanfood (`enriched_from`).

**No data for any hall (≥3 d) now:** 2022-06-14→17, 2022-12-15→2023-01-06, 2023-12-14→2024-01-05,
2024-12-15→2025-01-03, 2025-06-23→26, 2025-09-05→19, 2025-12-15→28, 2025-12-31→2026-01-03, 2026-03-26→29
(116 days total). Non-Arrillaga halls have nothing before 2024-03-26/04-01; every hall has summer holes
(e.g. 2024-06-13→09-18 for most halls, 2025-06-23→09-19 at Arrillaga/Branner/Casper, 2026-06/07→09-06/14),
which are mostly real closures. EVGR: 298 dates, last 2026-06-09. Per hall: `pipeline/README.md`.

### 6.2 entree.today off-by-one (found via Stanfood)
Arrillaga 2024-03-27 → 2024-12-13: Stanfood and FoodsFinal day-menus match at offset 0 (monthly mean
Jaccard 0.76–0.85) until **2024-11-03, then at offset −1 day (1.00) from 2024-11-04** — the day after the DST
change. Thanksgiving turkey dinner: Stanfood Thu 2024-11-28 (correct), FoodsFinal Fri 11-29; FoodsFinal
11-03 and 11-04 are identical. FoodsFinal dates ≥ 2024-11-04 are now shifted −1. After the fix 97.9% of
entree dishes are found in Stanfood's same service; Stanfood has 16% extra items vs entree (consistent with
entree skipping items without ingredient lists — its `Index` gaps); V/VG/GF agree ≥99.7% when Stanfood
states a tag. Winter 2023-24 (also standard time) can't be checked — no second source.

### 6.3 Stanfood vs NeilMin (2026-09-15 → 11-01; 1,031 shared hall-meals + 29 Stanfood-only)
83.1% of shared hall-meals have identical dish-name sets; mean Jaccard 0.895. **Naming normalization explains
almost nothing** (identical-set rate is 0.8312 raw, case/punct-insensitive and annotation-stripped alike):
both scrape the same R&DE strings. Mismatches, NeilMin side (16,443 dishes; 9.0% not in Stanfood's same
service):

| reason | dishes | share |
|---|---|---|
| Stanfood filed the hall's whole day under **rotated meal labels** (42 date-halls, 12 dates, esp. 10-26→10-31) | 958 | 5.83% |
| Stanfood lists it at another hall that day | 274 | 1.67% |
| no trace in Stanfood | 210 | 1.28% |
| ±1 day | 19 | 0.12% |
| omitted from this meal but at another meal on both sides | 18 | 0.11% |
| single-item meal swap | 2 | 0.01% |

The 29 Stanfood-only services are mostly Branner/Casper/Stern **Breakfast** services that NeilMin doesn't
list (the same breakfasts R&DE withdrew from its forecasts — see §2 — or never published), filled with
that hall's lunch/dinner dishes. Field agreement on 14,962 matched dishes: allergens exact 93.7%
(Stanfood under-reports); when Stanfood states a tag it is right ≥97.5% (halal) – 99.95% (vegetarian), but
it omits ~39% of vegan, ~37% of vegetarian, ~42% of GF, ~49% of halal tags → absent tag = NA. Other
references: FlammingFrost (Mar 2025) Jaccard 0.96, 96.5% of its dishes in Stanfood; kevintran (May 2025)
0.93 / 94.0% (kevintran has no breakfast; its vegan/vegetarian flags are always False → now NA);
maleeka (Nov 2025) 0.83 / 92.8% (maleeka is sparse for Branner); Deanbarrow (1 service) identical.

### 6.4 Is Stanfood purely official? Provenance classes
Stanfood has no provenance field; it may carry crowdsourced items (e.g. student-reported specials) or diverge
for unknown reasons. It is kept as its own source class (`source=stanfood`, never labelled official) and
every Stanfood row has `official_match` / `official_reference_day`. On **reference services** (a complete
official scrape covers that date+hall and that meal): 24,855 Stanfood rows, **90.4% in the official same
service**. The other 9.6%, classified in order (first match wins; `validation/stanfood_only_classified.csv`):

| class | rows | share of ref rows | photo rate | median #dates its foodId appears |
|---|---|---|---|---|
| (in official same service) | 22,469 | 90.40% | 55.5% | 294 |
| A naming variant of an official dish in that service (fuzzy) | 23 | 0.09% | 47.8% | 14 |
| B1 in official same day, other meal — day with rotated Stanfood meal labels | 1,109 | 4.46% | 54.5% | 273 |
| B2 in official elsewhere within 14 d (other meal/hall/day, superseded NeilMin version) — mis-assignment/carryover | 1,101 | 4.43% | 45.7% | 229 |
| C special-like (poster text or special/pop-up/chef/bar wording) | 23 | 0.09% | 13.0% | 48 |
| D never in ANY official source (incl. NeilMin superseded versions) | 23 | 0.09% | 0% | 3 |
| U UNEXPLAINED (in official only >14 d away; nothing else fits) | 107 | 0.43% | 34.6% | 75 |

Observations, not explanations: (1) Class D is tiny on reference days (23 rows, 0.09%) and the items look like
ordinary R&DE dishes ("Szechuan Tilapia", "Seared Basa with Capers & Olives", "Spaghetti Vongole"), several on
one service (Lakeside Dinner 2026-11-01: shrimp dumplings, siu mai, edamame & pea salad, plus a "BBQ Pork Bun" in class C — possibly an
event menu added after NeilMin's last scrape, or user-submitted; can't tell). (2) **Photos do not skew toward
Stanfood-only dishes** — the opposite: D has 0% photos, and across the gap never-in-official rows have 15% photos
vs 65% for dishes seen in official data. Photo presence tracks how often a foodId recurs (long-lived dishes
accumulate photos), so it is not evidence of user-added items either way. (3) foodIds are all `j57…`
Convex ids; Stanfood-only dishes have short-lived foodIds (D median 3 dates) — consistent with one-off dishes,
says nothing about who created them. (4) Class C is mostly keyword hits on stations ("Allergy Friendly Burger
Bar" ×10 at Branner Nov 2025, where maleeka is sparse); only a few match posters (Wilbur "Fried Rice with
Pineapple & Edamame" 2026-09-15 vs poster "Chicken Pineapple Fried Rice" 9/15–18). (5) U is mostly stations
and breakfast staples the official partial scrapes skipped (e.g. "Allergen-Friendly Pasta Station") — the
14-day rule is arbitrary, treat U as genuinely unexplained.

**Whole Stanfood table (mostly no reference):** of 176,082 rows without a reference service, 79.9% are
dishes that appear in official data at some other time, 14.2% official same day at another hall (mostly
entree's Arrillaga 2024), 0.9% adjacent days, **4.8% never appear in any official source**. That 4.8% is far
above the 0.09% on reference days, but the official vocabulary for 2025 is thin (4 weeks), so most of it is
probably dishes no official scrape happened to capture — not necessarily non-official items.

**Recommended use in the gap (2024-12 → 2026-09):**
- *Dish-level, inclusive (default):* all Stanfood rows; expect ~90% of a service to be official, meal labels
  occasionally rotated (check `quality_note`; analyse at date×hall grain when meal matters), tags = lower
  bounds.
- *Conservative:* `official_match != 'never_in_official'` — drops 4.8% of gap rows; removes any
  possibly-crowdsourced items but also biases against genuinely new dishes (novelty/rotation analyses will
  undercount). Also exclude `service_validity in ('outside_published_hours','hall_closed_per_hours')` and
  `service_placeholder_share == 1` services.
- Never use Stanfood absences or missing tags as evidence ("not vegan", "not served").

### 6.5 Service validity / phantom services
New `service_validity` + `validity_source` per (date, hall, meal), from published hours (hours-history table
if present → NeilMin dated config → matmat202 hours), overridden by human facts in
`pipeline/hours_overrides.csv` — currently the student report (2026-11-01) that **Gerhard Casper has served no
Breakfast and nothing on Sat/Sun since 2025-09-01** (weekday Lunch+Dinner only).
- Kept NeilMin services: 1,029 ok, 88 weekend_breakfast_likely_brunch (unverified), **42 hall_closed** (41
  Casper Breakfasts from 2026-09-28 incl. weekends, + the 1-item Casper Sunday Lunch 2026-10-11), 5
  outside_published_hours (NSO-day breakfasts 2026-09-15 at halls that opened at Lunch).
- Stanfood shows the same phantom pattern: **186 Casper services 2025-09-20 → 2026-11-01 now
  hall_closed** (150 Breakfast, 36 weekend Lunch/Dinner; 150 of them are kept in `dishes` because Stanfood is
  the only source those days), plus Branner Breakfasts (13 outside_published_hours in 2026-09/10). It also lists
  Casper Breakfast throughout 2024-04 → 2025-06 — unknown validity (no hours for that period).
- Casper's **weekend Lunch/Dinner in 2024 → May 2025 is not invalidated**: official kevintran (May 2025) and
  FlammingFrost (Mar 2025) list it too; Stanfood stops showing weekend dinners from 2025-09 on.
- Everything before 2026-09-15 not covered by an override is `unknown_no_hours_for_period` until
  `external-datasets/hours-history/hours.csv` lands (read automatically on rebuild).
- `placeholder_like` flags 7.3% of rows ("Chef's Choice …", "Assorted …", "Seasonal Fruit", …); 81 services are
  100% placeholder.

### 6.6 Examples (random, up to 25 distinct dishes per class; full lists in `data/unified/validation/`)

**A naming variant** (15 examples)

2025-05-10 Lakeside L: Sauteed Green Beans [official: Sauteed Green Beans with Crispy Shallots (0.64)]; 2025-05-10 Lakeside D: Seasonal Roasted Vegetables [official: Seasonal Steamed Vegetables (0.89)]; 2025-05-13 Stern D: Spanish Rice [official: Yellow Spanish Rice (0.77)]; 2025-11-09 Arrillaga L: Roasted Corn [official: Roasted Corn on the Cob (0.69)]; 2025-11-10 Arrillaga D: Turmeric Chive Rice [official: Turmeric Lime Rice (0.86)]; 2025-11-10 Ricker L: Garlic Rice [official: Garlic Fried Rice (0.79)]; 2025-11-13 Arrillaga D: Wakavaki [official: Wakawaki (0.88)]; 2026-09-17 Arrillaga L: Aji Amarillo Roasted Potatoes [official: Aji Amarillo Sweet Potatoes (0.86)]; 2026-09-23 Gerhard Casper D: Grilled Jamaican Jerk Chicken [official: Grilled Chicken (0.68)]; 2026-09-29 Arrillaga L: Vietnamese Lemongrass Beef [official: Vietnamese Lemongrass Tofu (0.88)]; 2026-10-11 Lakeside D: Roasted Sweet Potatoes with Chili & Lime [official: Roasted Potatoes (0.57)]; 2026-10-16 Branner L: Shredded Oster Mushroom Tinga [official: Shredded Oyster Mushroom Tinga (0.98)]; 2026-10-28 Lakeside D: Grilled Chicken [official: Chipotle Chicken (0.71)]; 2026-10-28 Arrillaga D: Jerk-Roasted Seasonal Vegetables [official: Roasted Seasonal Vegetables (0.92)]; 2026-10-30 Lakeside D: Baked Pasta Marinara [official: Pasta Marinara (0.82)]

**B1 official, other meal: Stanfood meal labels rotated that day** (25 examples)

2026-09-18 Ricker B: Burger Bar; 2026-09-18 Florence Moore L: Buttermilk Pancakes; 2026-09-18 Ricker B: Caper Beurre Blanc; 2026-09-23 Gerhard Casper D: Plant-Forward Jerk Chick'n; 2026-09-23 Gerhard Casper D: Jerk-Roasted Seasonal Vegetables; 2026-10-08 Arrillaga L: Open Faced Breakfast Sandwich; 2026-10-26 Ricker D: Teriyaki Glazed Chick'n Strips; 2026-10-26 Lakeside D: Meatless Chick’n Fajita; 2026-10-26 Arrillaga D: Greek-Spiced Chickpea & Eggplant; 2026-10-26 Florence Moore D: Mashed Potatoes with Olive Oil; 2026-10-26 Arrillaga L: Chilaquiles with Roasted Tomato Salsa; 2026-10-26 Florence Moore D: Honey Glazed Carrots; 2026-10-27 Lakeside B: Hawaiian Roll; 2026-10-27 Lakeside D: Vegetable Yakisoba; 2026-10-27 Stern B: Caribbean Chicken Curry; 2026-10-27 Ricker B: Coconut Rice; 2026-10-27 Stern L: Cheesy Chicken Sausage Scramble; 2026-10-28 Stern L: Huevos Rancheros with Chorizo; 2026-10-29 Ricker B: BBQ Pork; 2026-10-29 Stern B: Fire Roasted Corn & Chayote Squash; 2026-10-29 Ricker D: JACKFRUIT A LA VERACRUZANA; 2026-10-29 Gerhard Casper D: Herb Roasted Rotisserie Chicken; 2026-10-30 Ricker B: Scalloped Potatoes; 2026-10-30 Gerhard Casper D: Boston Clam Chowder; 2026-10-30 Arrillaga D: Sautéed Spinach with Sesame

**B2 official elsewhere (mis-assignment/carryover)** (25 examples)

2025-05-15 Branner D: Panini Station; 2025-05-17 Branner D: Pasta with Garlic & Lemon; 2025-05-17 Branner D: Lentil Meatball; 2025-05-19 Gerhard Casper D: Garlicky Sauteed Broccoli; 2025-05-19 Ricker L: Frijoles Pintos; 2025-05-20 Gerhard Casper L: Mac & Cheese; 2025-11-08 Florence Moore D: Assorted Dinner Roll; 2025-11-09 Ricker L: Assorted Allergy-Friendly Items; 2025-11-10 Lakeside D: Macaroni Salad; 2025-11-12 Branner B: Vegetable Tofu Curry; 2026-09-16 Gerhard Casper B: Furikake-Crusted Tofu; 2026-09-16 Branner B: Beef Nikujaga; 2026-09-18 Stern B: Eggplant Parmesan; 2026-09-19 Lakeside B: Crimson Fire Sauce; 2026-09-24 Florence Moore D: California Ranch Beans; 2026-09-24 Florence Moore D: Charred Broccolini; 2026-09-25 Stern B: Chicken Fajitas; 2026-10-01 Ricker B: Quebec-Style Cheese Curds; 2026-10-01 Ricker B: Buttered Green Beans with Shallots; 2026-10-10 Arrillaga D: Japchae Glass Noodles; 2026-10-11 Arrillaga D: Herb Roasted Fennel & Mushrooms; 2026-10-15 Wilbur D: Miso Glazed Eggplant; 2026-10-19 Branner D: Jackfruit & Chickpea Taquitos; 2026-10-21 Arrillaga D: BBQ Jackfruit; 2026-10-25 Lakeside D: Plain French Roll

**C special-like** (14 examples)

2025-03-19 Lakeside D: Crispy Fried Catfish Po’boy; 2025-03-25 Lakeside D: Fried Chicken Wings; 2025-05-20 Gerhard Casper D: Extreme Sundae Bar; 2025-05-26 Branner L: Chef's Choice Breakfast Special; 2025-11-08 Lakeside D: Noodle Stir Fry Bar; 2025-11-09 Lakeside L: Taco Bar; 2025-11-09 Ricker D: Ramen Bar; 2025-11-10 Lakeside D: Creamy Tomato Soup; 2025-11-10 Branner D: Allergy Friendly Burger Bar; 2025-11-14 Arrillaga L: Steamed Green Beans; 2026-09-15 Wilbur D: Fried Rice with Pineapple & Edamame; 2026-09-21 Gerhard Casper B: Halal All-Beef Hot Dogs; 2026-10-02 Branner D: Chefs Dinner Special; 2026-11-01 Lakeside D: BBQ Pork Bun

**D never in any official source** (22 examples)

2025-03-21 Stern D: Szechuan Tilapia; 2025-03-24 Florence Moore L: Seared Basa with Capers & Olives; 2025-03-25 Florence Moore L: Crispy Thai Tofu; 2025-03-25 Florence Moore L: Stir Fried Eggplant; 2025-05-08 Lakeside D: Smoked Chicken; 2025-05-19 Ricker D: Okra & Black Eyed Pea Stew; 2025-05-20 Wilbur L: Udon Broth; 2025-05-20 Ricker D: Vermicelli Bún; 2025-05-20 Lakeside L: Korean Chicken Bulgogi; 2025-11-08 Lakeside D: Mixed Greens Salad with Italian Dressing; 2025-11-09 Arrillaga D: Peas Carrots & Pearl Onions; 2025-11-09 Ricker D: Soy Miso Eggs; 2025-11-10 Arrillaga L: Spaghetti Vongole; 2025-11-12 Ricker L: White Beans; 2025-11-14 Branner L: Chicken Chile Verde Tostada; 2025-11-14 Branner L: Lentil Tostadas; 2026-09-15 Branner D: Creamy Blackened Lentil Tofu; 2026-09-24 Wilbur D: Shrimp & Pork Dumplings; 2026-10-13 Lakeside D: House Made Buttermilk Biscuit; 2026-11-01 Lakeside D: Steam Shrimp & Pork Siu Mai; 2026-11-01 Lakeside D: Shanghai Edamame & Pea Salad; 2026-11-01 Lakeside D: Steam Shrimp Dumpling

**U UNEXPLAINED** (25 examples)

2025-03-19 EVGR L: Chicken Tandoori [elsewhere_in_official; nearest official 56 d]; 2025-03-21 Ricker D: Southern Seafood Boil [elsewhere_in_official; nearest official 581 d]; 2025-03-24 Florence Moore L: Herb Roasted Squash [elsewhere_in_official; nearest official 551 d]; 2025-05-15 Wilbur L: Chocolate Banana Overnight Oats [elsewhere_in_official; nearest official 49 d]; 2025-05-19 Gerhard Casper L: Steamed Cauliflower & Broccoli [elsewhere_in_official; nearest official 1072 d]; 2025-05-20 Ricker D: Curried Tofu [elsewhere_in_official; nearest official 176 d]; 2025-05-20 Stern D: Tandoori Chicken [elsewhere_in_official; nearest official 181 d]; 2025-05-20 Wilbur L: Udon Noodles [elsewhere_in_official; nearest official 490 d]; 2025-05-20 Gerhard Casper L: Southwest Chorizo Pizza [elsewhere_in_official; nearest official 593 d]; 2025-05-24 Florence Moore L: Lemon Garlic Cajun Chicken [elsewhere_in_official; nearest official 512 d]; 2025-05-26 Branner L: Plant Powered "Eggs” [elsewhere_in_official; nearest official 59 d]; 2025-05-26 Branner L: Chilaquiles with Roasted Tomato Salsa [elsewhere_in_official; nearest official 16 d]; 2025-05-27 Ricker L: Daikon, Mushroom & Cabbage Stew [elsewhere_in_official; nearest official 391 d]; 2025-11-08 Florence Moore D: Chicken Parmesan [elsewhere_in_official; nearest official 175 d]; 2025-11-08 Lakeside D: Meatless Chick’n Fajita [elsewhere_in_official; nearest official 166 d]; 2025-11-09 Lakeside L: Cauliflower Taco with Chilies [elsewhere_in_official; nearest official 166 d]; 2025-11-09 Lakeside L: Creamy Marinara [elsewhere_in_official; nearest official 318 d]; 2025-11-10 Branner D: Seasonal Roasted Vegetables [elsewhere_in_official; nearest official 165 d]; 2025-11-11 Ricker D: Black Eyed Bean Stew [elsewhere_in_official; nearest official 850 d]; 2025-11-11 Ricker D: BBQ Chicken [elsewhere_in_official; nearest official 178 d]; 2025-11-14 Lakeside D: Roasted Potatoes [elsewhere_in_official; nearest official 238 d]; 2025-11-14 Ricker D: Spicy Black Beans [elsewhere_in_official; nearest official 182 d]; 2025-11-14 Lakeside L: Herbed Couscous [elsewhere_in_official; nearest official 93 d]; 2026-10-19 Lakeside D: Cajun Chick'n [elsewhere_in_official; nearest official 511 d]; 2026-10-30 Wilbur B: Roasted Chicken [elsewhere_in_official; nearest official 20 d]

**NeilMin-only — Stanfood has it ±1 day** (16 examples)

2026-09-18 Ricker B: Bagel Bar; 2026-10-02 Branner D: Chicken & Wild Rice Soup; 2026-10-18 Lakeside D: Creamy Pesto; 2026-10-19 Stern D: Arroz Blanco; 2026-10-30 Gerhard Casper D: Chicken Tenders; 2026-09-19 Ricker B: Triangle Hash Browns; 2026-09-19 Lakeside L: Marinara Sauce; 2026-10-31 Lakeside L: Pork Sausage Patty; 2026-10-26 Arrillaga D: Steamed Jasmine Rice; 2026-10-08 Lakeside L: Creamy Tomato Soup; 2026-10-31 Lakeside L: Omelet Station; 2026-10-29 Gerhard Casper D: Grilled Tofu Patty; 2026-09-19 Ricker B: Tasty Tofu Scramble; 2026-09-15 Wilbur D: Pork Pineapple Fried Rice; 2026-10-01 Ricker B: Chef's Choice Smoothie; 2026-10-30 Arrillaga D: Assorted Dinner Rolls

**NeilMin-only — Stanfood lists it at another hall** (25 examples)

2026-10-22 Florence Moore B: French Toast; 2026-09-18 Stern B: Gluten-Free Waffles; 2026-10-21 Arrillaga D: Miso-Glazed Salmon; 2026-09-18 Stern B: Scrambled Eggs; 2026-09-19 Arrillaga D: Steamed Rice; 2026-10-29 Arrillaga D: Spanish Rice; 2026-11-01 Ricker D: Tri Color Cheese Tortellini; 2026-09-18 Stern B: Tasty Tofu Scramble; 2026-09-18 Florence Moore L: Hoppin’ John Black-Eyed Peas & Rice; 2026-10-25 Arrillaga D: Plant-Forward Schnitzel; 2026-10-18 Arrillaga D: Crispy Corn Tostada; 2026-09-19 Arrillaga D: Sautéed Gai Lan with Garlic; 2026-10-08 Arrillaga L: Cajun Roasted Cauliflower; 2026-10-15 Wilbur D: Creamy Mac & Cheese; 2026-10-21 Arrillaga D: Furikake-Crusted Tofu; 2026-10-10 Arrillaga D: Garlic Fried Rice; 2026-09-18 Florence Moore L: Carolina Pulled Pork; 2026-10-19 Lakeside D: Wild Rice Pilaf with Cranberries; 2026-10-25 Arrillaga D: German Chicken Schnitzel; 2026-10-10 Arrillaga D: Crunchy Veggie Lumpia; 2026-10-31 Lakeside L: Creole Mushrooms; 2026-09-18 Stern B: Buttermilk Pancakes; 2026-09-19 Arrillaga D: Pasta Pesto; 2026-10-26 Ricker B: Chilaquiles with Roasted Tomato Salsa; 2026-09-22 Wilbur L: Gyūdon

**NeilMin-only — meal label rotated in Stanfood (date/hall-level)** (25 examples)

2026-10-27 Ricker D: Caribbean Lamb Curry; 2026-10-26 Gerhard Casper L: Grilled Tofu Patty; 2026-10-28 Ricker L: Braised Bok Choy; 2026-10-29 Ricker D: Cornbread; 2026-10-26 Florence Moore L: Seared Honey Mustard Pork Belly; 2026-10-29 Arrillaga L: California Ranch Beans; 2026-10-27 Gerhard Casper L: Turkey Burger; 2026-10-26 Stern D: Yuca Fries; 2026-10-30 Stern B: Country Potatoes; 2026-10-29 Arrillaga L: Charred Broccolini; 2026-10-28 Arrillaga L: Grilled Jamaican Jerk Chicken; 2026-10-27 Lakeside B: Breakfast Fried Rice; 2026-10-26 Lakeside D: Slow-Braised Collard Greens; 2026-09-18 Florence Moore L: Craveable Grains; 2026-10-28 Stern B: Chorizo Scramble; 2026-10-29 Gerhard Casper L: Grilled Persimmon Salad; 2026-10-27 Gerhard Casper D: Dal Palak; 2026-09-18 Florence Moore L: Soup of the Day; 2026-10-26 Arrillaga L: Pesto Sauce; 2026-10-30 Stern B: Turkey Power Scramble; 2026-10-30 Arrillaga L: Sautéed Spinach with Sesame; 2026-10-27 Gerhard Casper D: Samosas with Cilantro Chutney; 2026-10-29 Arrillaga L: Smoky Grilled Portobello Steaks; 2026-10-29 Stern B: Tofu Sofritas; 2026-10-27 Lakeside D: Coconut Rice & Peas

**NeilMin-only — omitted from this meal (Stanfood has it at another meal too)** (10 examples)

2026-10-11 Lakeside D: Marinara Sauce; 2026-10-29 Lakeside L: Penne Pasta (Gluten-Free); 2026-10-29 Lakeside L: Seasonal Vegetable Board; 2026-10-31 Lakeside L: Creamy Pesto; 2026-09-24 Wilbur D: Burger Bar; 2026-10-29 Lakeside L: Craveable Grains; 2026-10-29 Lakeside L: Flavor Forward Legumes; 2026-10-29 Lakeside L: Seasonal Steamed Vegetables; 2026-09-18 Lakeside L: Composed Salad; 2026-10-29 Lakeside L: Performance Bar

**NeilMin-only — omitted: no trace in Stanfood** (25 examples)

2026-10-29 Arrillaga D: Cilantro Lime Salmon; 2026-10-29 Lakeside L: Cuban Style Rice; 2026-10-31 Ricker D: Buttered Egg Noodles; 2026-10-16 Lakeside L: Refried Black Beans; 2026-10-16 Lakeside D: New England Clam Chowder; 2026-10-29 Ricker D: BBQ Pulled Pork; 2026-09-17 Arrillaga L: Aji Amarillo Sweet Potatoes; 2026-10-26 Wilbur L: Greek Lemon Roasted Potatoes; 2026-10-28 Wilbur L: Jamaican-Style Braised Cabbage & Carrots; 2026-10-26 Wilbur L: Lemon Herb Rice Pilaf; 2026-10-29 Florence Moore D: Vegetable Burrito; 2026-09-15 Branner D: Creamy Blackened Oyster Mushroom; 2026-10-23 Ricker L: LOMO DE CERDO ADOBADO; 2026-10-27 Florence Moore D: Chimichurri Portobello Steak Bowl; 2026-10-16 Lakeside L: Creamy Pesto; 2026-09-18 Gerhard Casper L: White Bean Ragout; 2026-10-16 Ricker D: Creamy Coleslaw; 2026-10-27 Arrillaga D: Caribbean Lamb Curry; 2026-10-16 Ricker D: Curly Fries; 2026-10-16 Gerhard Casper L: Chicken Tenders; 2026-10-30 Wilbur D: Buttermilk Fried Chicken; 2026-09-15 Ricker L: Alfredo Sauce (Branner); 2026-10-27 Arrillaga D: Fried Plantain; 2026-10-31 Stern B: Farm-Style Potatoes; 2026-10-27 Florence Moore D: Chimichurri Flank Steak Bowl

**NeilMin-only — other meal in Stanfood (single-item swap)** (2 examples)

2026-10-19 Branner D: Oyster Mushroom & Jackfruit Taquitos; 2026-10-16 Lakeside D: Grilled Vegan/Vegetarian
