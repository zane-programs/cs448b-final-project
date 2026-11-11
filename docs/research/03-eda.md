# 03 — Exploratory data analysis of the Stanford dining data

_EDA lane, 2026-11-10. Data read in place from `~/stanford-dining-data-exploration` (read-only; nothing there was created, changed or run). Every number below was computed today by a script in `eda/` (section 9) against `data/unified/dishes.parquet` as built on 2026-11-02 00:10, unless a different file is named._

_Which build these numbers describe: the old pipeline's table above, not the rebuilt pipeline (`pipeline/`). The scripts in `eda/` have since been re-pointed at the rebuilt tables in `build/` (`04` and `10` were absorbed into `pipeline/`, `11` was shortened), so running them now gives that build's numbers; the numbers here were not regenerated._

This report says what the data can and cannot support. It does not recommend questions, charts or a story. The three figures are diagnostics of the data.

## Units used in this report

| word | meaning | count in `dishes.parquet` |
|---|---|---|
| **row** (= offering) | one dish name listed at one date × hall × meal | 218,473 |
| **service** | one date × hall × meal that has at least one row | 18,170 |
| **hall-day** | one date × hall with at least one row | 6,530 |
| **date** | calendar date with at least one row at any hall | 1,527 (of 1,643 days from 2022-05-11 to 2026-11-08) |
| **dish name** | distinct `dish_key` (the pipeline's normalized name) | 3,288 (3,298 distinct raw `dish` strings) |
| **recipe id** | R&DE's hidden per-item code, only in official scrapes from 2026-09-15 | 1,260 (on 18,454 rows, 8.4%) |
| **foodId** | Stanfood's per-dish id | 2,632 on kept rows (3,069 in all Stanfood rows) |

A row records that a dish was **listed**. Nothing in any source records how much was cooked, served or eaten.

## 0. What to know first

1. **The table is 77.6% Stanfood rows** (169,576 of 218,473). 555 of the 1,527 dates have Stanfood as the only source. Official-derived rows for halls other than Arrillaga exist on only 98 dates (four short 2025 scrapes, then 2026-09-15 onward).
2. **R&DE changed what it lists three times, and each change moves every share-based measure.** From 2024-06-24 a "Panini Station" and daily pasta staples appear; from 2025-09-20 "Composed Salad", "Soup of the Day", "Seasonal Vegetable Board", "Grilled Chicken", "Burger Bar" and others appear on 44–74% of Lunch/Dinner services; from 2026-01-29 "Craveable Grains" and "Flavor Forward Legumes". Mean dishes per Lunch/Dinner service goes 10.7 (Fall 2024) → 14.9 (Fall 2025) → 17.6 (Fall 2026). The official scrapes of Fall 2026 show the same lengths (2026-09, all meals: NeilMin 16.7 dishes per service, Stanfood 16.4), so this is the site's listing convention, not a Stanfood artifact. (Section 2.9, P6.)
3. **34 dish names are 51.9% of all rows** (113,493). Three of them ("Performance Bar", "Panini Station", "Grilled Chicken") are 43.9% of every row the diet classifier marks not vegetarian (18,920 of 43,095). `placeholder_like` flags none of those three and only 4 of the 34. (P7.)
4. **Stanfood's missing diet tags are not spread evenly: there is a cliff.** A foodId first seen on or after about 2025-01-25 carries no diet tag (official vegetarian tag missing on 3,667 of 3,679 matched rows, 99.7%). A foodId first seen before that date carries nearly all of them (48 of 6,458 missing, 0.7%). In the kept table the share of Stanfood rows with a True vegetarian tag falls from 71% (2024, 2025 through summer) to 46–52% (Fall 2025 on) for this reason alone. (Section 3.2.)
5. **Stanfood's meal-label errors start in April 2025.** Zero weekday Breakfast services made of lunch/dinner dishes before 2025-04-07; 404 of the 2,159 weekday Breakfast services from that date on (18.7%). The pipeline's own rotation flag covers 37 of the 404. (Section 3.3.)
6. **Menus run on a fixed cycle whose length changed**: 21 days (Arrillaga, 2022–24), 28 days (2024–25), 35 days (2025–26 and Fall 2026). There is almost no 7-day repetition. (Section 5, figure 3.)
7. **The unified table is 8 days stale.** It was built 2026-11-02. Its rows for 2026-11-03 → 11-08 are forecasts; the collector has since saved the final menus and they differ (11-03: 358 rows in 23 services forecast, 257 rows in 16 services on the day). The collector archive now holds 16 menu dates; 2026-11-09 and later are not in the table at all. (Section 1.3, P2.)
8. **The whole row-level dataset is small**: 473 KiB as a slim Parquet file, or about 160 KiB as a brotli-compressed dish dictionary plus per-service id lists. (Section 7.)

## 1. Data dictionary

### 1.1 Files in `data/unified/`

| file | size | what it is |
|---|---|---|
| `dishes.parquet` | 3.6 MiB | **the table**: 218,473 rows × 59 columns, one row per dish name per service, after cross-source dedupe |
| `dishes.csv` | 133 MiB | same table as CSV |
| `all_source_rows.parquet` | 2.8 MiB | 278,096 rows × 39 columns: every normalized row from all 12 adapters **before** dedupe (no classifier columns). The only place to compare two sources on the same service |
| `coverage.csv` | 1.3 MiB | 23,344 rows: date × hall × meal × source → `n_dishes`, `n_placeholder_like`, `service_validity`, `selected` (18,170 selected, one per service) |
| `gaps_by_hall.csv` | 7 KiB | 196 rows: per hall, each date range without data |
| `diet_drift_events.csv` | 32 KiB | 70 events where a dish name's ingredient-inferred diet level changes |
| `validation/` | 21 files | Stanfood-vs-official cross-checks, diet gold-set predictions (267 dishes), name-model report |

`dishes.parquet` has exactly one row per (`date`, `hall`, `meal`, `dish_key`): 218,473 distinct keys. `date` is stored as a string (`YYYY-MM-DD`), not a date type.

### 1.2 Columns of `dishes.parquet`

"Observed" means copied from a source with only format normalization. "Derived" means computed by the pipeline by a deterministic rule. "Inferred" means a classifier or model decided it. Null % is over all 218,473 rows.

**Identity and menu content (observed)**

| column | type | null % | distinct | meaning and notes |
|---|---|---|---|---|
| `date` | str | 0 | 1,527 | service date. Derived for 888 entree.today rows: shifted −1 day (see `quality_note`) |
| `hall` | str | 0 | 9 | canonical hall name (derived from `hall_raw`, 30 spellings) |
| `meal` | str | 0 | 3 | Breakfast 53,530 / Lunch 81,877 / Dinner 83,066 rows. Brunch is folded into Lunch |
| `meal_raw` | str | 0 | 6 | source's label. Only `breakfast/lunch/dinner` in two capitalizations: **no row says Brunch**, so brunch cannot be recovered from it |
| `dish` | str | 0 | 3,298 | name as published (first spelling seen) |
| `dish_key` | str | 0 | 3,288 | derived: NFKC, quotes unified, lower-case, whitespace collapsed |
| `description` | str | 99.997 | 1 | effectively empty (6 rows) |
| `ingredients` | str | 78.1 | 3,094 | full ingredient string. Present on 47,825 rows: entree.today (Arrillaga 2022-05 → 2024-12) and the official full scrapes |
| `allergens` | str | 7.4 | 131 | `;`-joined codes. `''` (55.0% of rows) = source declares none; null = source has no allergen field |
| `trace_allergens` | str | 87.7 | 114 | "made on shared equipment with"; official full scrapes only |
| `dish_order` | int | 0 | 1,812 | position in the source list. **Not comparable across sources**: within-service for entree/NeilMin/collector/FlammingFrost (0–25), within-day for Stanfood (0–446), global for maleeka (24–2,150) |
| `recipe_id` | str | 91.6 | 1,260 | R&DE item code; NeilMin and own collector only (from 2026-09-15) |
| `item_id_kind` | str | 98.8 | 4 | own collector only: numeric 1,936 / named 703 / numeric_variant 59 / usfoods_product 4 rows |
| `food_id` | str | 22.4 | 2,632 | Stanfood id; Stanfood rows only |
| `photo_url` | str | 51.8 | 344 | Stanfood photo URL on Stanfood's own storage host. 344 distinct images on 105,274 rows |

**Published diet tags (observed, with source-dependent meaning of null)**

| column | null % | True | False | notes |
|---|---|---|---|---|
| `diet_flags` | 0 (`''` on 32.1%) | — | — | `;`-joined tags as declared; 16 combinations |
| `is_vegetarian` | 33.6 | 132,177 | 12,906 | True also for vegan dishes (derived). **Stanfood: True or null, never False.** kevintran: always null |
| `is_vegan` | 45.3 | 98,026 | 21,382 | same |
| `is_gluten_free` | 46.8 | 91,988 | 24,174 | same |
| `is_halal` | 48.7 | 107,039 | 5,095 | null for kevintran, for entree.today (except rows enriched from Stanfood, True only), and for every source after R&DE stopped emitting the tag on 2026-10-20 |
| `is_kosher` | 89.5 | 6 | 22,859 | effectively unused |
| `has_allergen_data` | 0 | 202,330 | 16,143 | derived: `allergens` is not null |

**Provenance (derived)**

| column | null % | notes |
|---|---|---|
| `source` | 0 | 8 values; which adapter the kept row came from (section 2.1) |
| `source_priority` | 0 | dedupe priority, lower wins (5 own collector … 45 Stanfood) |
| `source_detail` | 0 | `full` 26,938 / `ingredients` 21,959 / `allergens` 169,576 rows |
| `also_in_sources` | 80.1 | other sources listing the same `dish_key` in that service |
| `source_ref` | 0 | file / commit the row came from (22,900 values) |
| `snapshot_time` | 89.5 | scrape time, **three different string formats** by source; null for Stanfood, entree, FlammingFrost, maleeka |
| `hall_raw` | 0 | source's hall label |
| `weekday` | 0 | derived from `date` (checked: 0 mismatches) |
| `provisional` | 0 | True on 4,639 rows: last capture was before the service date (kevintran 2,608; own collector 2,031) |
| `enriched_from` | 97.3 | 5,816 entree.today rows whose allergens/halal/kosher were copied from Stanfood's row for the same dish and service |
| `quality_note` | 94.1 | 10 values; the largest are "halal tag absent at source this date" (10,953 rows), entree date shift (888), suspected Stanfood meal rotation (773) |

**Data-quality flags (derived by rule)**

| column | notes |
|---|---|
| `service_validity` | per service vs published hours: `ok` 181,626 rows (83.1%), `unknown_no_hours_for_period` 17,886, `weekend_breakfast_likely_brunch` 11,185, `hall_closed_per_hours` 5,251, `outside_published_hours` 2,525 |
| `validity_source` | which hours table or human override decided it (null 6.6%) |
| `placeholder_like` | True on 16,001 rows (7.3%), 21 names: "Chef's Choice …", "Assorted …", "Seasonal Fruit". Does not cover station names (P7) |
| `service_placeholder_share` | share of placeholder rows in the service; 1.0 on 81 one-row services |
| `official_match` | Stanfood rows only: where that dish appears in official data. On kept rows: `elsewhere_in_official` 135,102, `same_day_other_hall` 24,071, `never_in_official` 8,144, `adjacent_day` 1,509, `same_day_other_meal` 750 |
| `official_reference_day` | Stanfood rows only: a complete official scrape covers that service. True on only 464 kept rows, because on those services the official scrape replaces Stanfood. Use `all_source_rows.parquet` (24,855 such rows) for validation |

**Diet classifier output (inferred; method in `research/09-diet-classifier.md`)**

| column | notes |
|---|---|
| `inferred_vegetarian` | `consistent_yes` 150,212 / `no` 43,095 / `unknown` 25,166 rows |
| `inferred_vegan` | `consistent_yes` 106,892 / `no` 82,507 / `unknown` 29,074 |
| `vegetarian_basis`, `vegan_basis`, `diet_evidence_basis` | which evidence decided: for vegetarian, `borrowed_ingredients` 159,856 rows (73.2%), `ingredients` 47,812 (21.9%), `none` 4,745, `name_model` 3,904, `dish_name` 1,594, `allergens` 562 |
| `diet_confidence`, `vegetarian_confidence`, `vegan_confidence` | fixed per basis (0.95 own-ingredient "no" … 0.3 name model), minus staleness for borrowed |
| `diet_evidence` | rule ids and matched text, e.g. `NV:M_CHICKEN='chicken'(in 'baked chicken')`. Null on 36.0% |
| `diet_donor_source`, `diet_donor_date`, `diet_donor_gap_days` | which other row's ingredient list was borrowed (by name), and how many days away |
| `label_conflict` | published tag True but rules say `no`: 76 rows |
| `label_missed` | published tag False but rules say `consistent_yes`: 890 rows |
| `p_vegetarian`, `p_vegan`, `name_model_version`, `name_model_conflict` | calibrated dish-name model, scored on every row, used only when no rule fired |
| `diet_drift`, `diet_drift_pattern` | marks names whose inferred level changes over time (4,174 rows carry a pattern) |

There is **no** station, category, cuisine, protein-type, price, calorie or nutrient column, and no source provides one.

### 1.3 The forward-collected archive (`data/menus/`, `data/raw/`, `data/runs.jsonl`)

Run `eda/11_collector_archive.py`. State at 2026-11-10 16:15 Pacific:

- **16 menu dates**: 2026-11-01 → 11-16. Ten (11-01 → 11-10) have a same-day capture. Six (11-11 → 11-16) are forecasts only.
- 341 services with a menu, 235 hall × meal slots recorded as empty. 5,197 item rows; 677 distinct `item_id`; 665 distinct names. The site's dropdown has 9 halls and 4 meal slots; 8 halls have menus. EVGR is listed but every EVGR slot is empty, and the "Brunch" slot is empty for every hall on every date.
- 212 collector runs since 2026-11-01 22:18, zero request errors, no offline runs, at least 17 runs on every collection day since 11-02. `data/raw/` holds 2,530 gzipped HTML captures (19.6 MB); `data/menus/` is 5.4 MB.
- **Fields the archive has that `dishes.parquet` lacks**: `captures[]` (one entry per collection day with item count and a content fingerprint, so revisions between forecast and service are visible), `n_distinct_versions`, `diet_combo`, raw `icons` and `css_classes`, `mindful` and `hidden_text` (both empty so far), per-meal `header` and `page_notes`, and explicit `empty` status for a hall × meal that has no menu.
- **Fields both have**: name, `item_id` (→ `recipe_id`), `item_id_kind`, ingredients (95.8% of items), allergens, trace allergens, five diet booleans, order.
- **No nutrition** (no calories, macros or serving size), no station or category, no description text.
- **Merged?** Partly, and stale. The table contains 2,702 own-collector rows for 11-01 → 11-08, taken when only 11-01 and 11-02 had been served. Comparing those rows with the archive today:

| date | rows in table | rows in archive now | in both | services table / archive |
|---|---|---|---|---|
| 2026-11-01 | 303 | 303 | 303 | 19 / 19 |
| 2026-11-02 | 368 | 361 | 350 | 23 / 23 |
| 2026-11-03 | 358 | 257 | 226 | 23 / 16 |
| 2026-11-04 | 360 | 353 | 333 | 23 / 23 |
| 2026-11-05 | 343 | 337 | 320 | 22 / 23 |
| 2026-11-06 | 356 | 345 | 322 | 23 / 23 |
| 2026-11-07 | 304 | 292 | 269 | 19 / 19 |
| 2026-11-08 | 310 | 298 | 263 | 19 / 19 |
| 2026-11-09 → 11-16 | 0 | 2,638 | — | 0 / 176 |

On 2026-11-03 seven forecast services (Stern B/L/D, Wilbur B/L/D, Ricker Dinner) were empty on the site on the day itself. Whether those halls were closed that day or the site dropped the menus is not known from the data. A rebuild of the unified table is needed before any use of November 2026; rebuilding is the data owner's step (the pipeline writes into the data directory).

## 2. Coverage

Scripts: `eda/02_coverage.py`, `eda/03_completeness.py`, `eda/05_dish_identity.py`.

### 2.1 By source (kept rows)

| source | kind | rows | % rows | dates | first | last | halls | services | names |
|---|---|---|---|---|---|---|---|---|---|
| stanfood | third-party app | 169,576 | 77.62 | 840 | 2024-03-27 | 2026-11-01 | 9 | 13,682 | 2,627 |
| entree_today | official-derived | 21,959 | 10.05 | 874 | 2022-05-11 | 2024-12-12 | 1 | 2,571 | 1,094 |
| neilmin | official scrape | 16,141 | 7.39 | 47 | 2026-09-15 | 2026-10-31 | 8 | 1,012 | 1,162 |
| kevintran | official scrape | 4,076 | 1.87 | 22 | 2025-05-06 | 2025-05-29 | 9 | 387 | 632 |
| own_collector | official, first-party | 2,702 | 1.24 | 8 | 2026-11-01 | 2026-11-08 | 8 | 171 | 412 |
| flammingfrost | official scrape | 2,349 | 1.08 | 13 | 2025-03-17 | 2025-03-29 | 9 | 213 | 369 |
| maleeka_sql | official scrape | 1,651 | 0.76 | 7 | 2025-11-08 | 2025-11-14 | 7 | 133 | 257 |
| deanbarrow_savor | official scrape | 19 | 0.01 | 1 | 2026-02-15 | 2026-02-15 | 1 | 1 | 19 |

### 2.2 By hall

| hall | rows | dates | first | last | services | names | dates from Stanfood | dates from official-derived |
|---|---|---|---|---|---|---|---|---|
| Arrillaga | 42,758 | 1,359 | 2022-05-11 | 2026-11-08 | 3,948 | 1,875 | 410 | 971 |
| Branner | 13,635 | 530 | 2024-04-01 | 2026-11-06 | 1,270 | 898 | 488 | 75 |
| EVGR | 4,807 | 298 | 2024-04-01 | 2026-06-09 | 598 | 610 | 277 | 28 |
| Florence Moore | 27,029 | 718 | 2024-03-27 | 2026-11-08 | 2,035 | 1,364 | 631 | 96 |
| Gerhard Casper | 17,043 | 592 | 2024-03-30 | 2026-11-08 | 1,499 | 1,514 | 528 | 83 |
| Lakeside | 28,507 | 775 | 2024-03-27 | 2026-11-08 | 2,267 | 1,561 | 700 | 97 |
| Ricker | 22,750 | 706 | 2024-03-30 | 2026-11-08 | 1,975 | 1,687 | 635 | 90 |
| Stern | 30,511 | 783 | 2024-03-30 | 2026-11-08 | 2,322 | 1,752 | 718 | 90 |
| Wilbur | 31,433 | 769 | 2024-03-30 | 2026-11-08 | 2,256 | 1,369 | 697 | 95 |

By calendar year: 2022 5,213 rows (1 hall); 2023 8,803 (1 hall); 2024 47,242 (9); 2025 71,474 (9); 2026 85,741 (9). 2022 and 2023 together are 6.4% of rows.

### 2.3 Distinct dates by term × hall

Terms use the pipeline's boundaries: Winter Jan 1–Mar 25, Spring Mar 26–Jun 15, Summer Jun 16–Sep 14, Fall Sep 15–Dec 31.

| term | Arrillaga | Branner | EVGR | FloMo | Casper | Lakeside | Ricker | Stern | Wilbur | main source |
|---|---|---|---|---|---|---|---|---|---|---|
| 2022 Spr | 34 | | | | | | | | | entree |
| 2022 Sum | 89 | | | | | | | | | entree |
| 2022 Fall | 90 | | | | | | | | | entree |
| 2023 Win | 77 | | | | | | | | | entree |
| 2023 Spr | 82 | | | | | | | | | entree |
| 2023 Sum | 90 | | | | | | | | | entree |
| 2023 Fall | 90 | | | | | | | | | entree |
| 2024 Win | 79 | | | | | | | | | entree |
| 2024 Spr | 82 | 73 | 72 | 78 | 75 | 78 | 75 | 75 | 75 | entree (Arrillaga), Stanfood (others) |
| 2024 Sum | 75 | | | | | 75 | | 19 | | entree, Stanfood |
| 2024 Fall | 88 | 77 | 60 | 80 | 79 | 89 | 79 | 82 | 80 | entree (Arrillaga to 12-12), Stanfood |
| 2025 Win | 81 | 79 | 69 | 81 | 81 | 81 | 77 | 77 | 81 | Stanfood (+9 dates FlammingFrost) |
| 2025 Spr | 82 | 77 | 70 | 78 | 79 | 82 | 79 | 75 | 79 | Stanfood (+22 dates kevintran) |
| 2025 Sum | 7 | 7 | 7 | 16 | 7 | 56 | 12 | 77 | 62 | Stanfood |
| 2025 Fall | 86 | 65 | 5 | 86 | 77 | 88 | 82 | 79 | 88 | Stanfood (+7 dates maleeka) |
| 2026 Win | 81 | 58 | 14 | 81 | 70 | 80 | 78 | 77 | 80 | Stanfood |
| 2026 Spr | 78 | 55 | 1 | 78 | 59 | 78 | 78 | 76 | 78 | Stanfood |
| 2026 Sum | 13 | | | 85 | 14 | 13 | 91 | 91 | 91 | Stanfood |
| 2026 Fall (to 11-08) | 55 | 39 | | 55 | 51 | 55 | 55 | 55 | 55 | NeilMin, own collector |

Things this table shows:

- **Before 2024-03-27 the data is one hall.** Any all-hall statement starts in Spring 2024.
- **The set of halls with summer data differs every year**: 2022 and 2023 Arrillaga; 2024 Arrillaga and Lakeside (Stern 19 dates); 2025 Lakeside, Stern, Wilbur; 2026 Florence Moore, Ricker, Stern, Wilbur. An "all halls" summer aggregate is a different set of halls each year. Whether Arrillaga was closed in summers 2025 and 2026 or simply absent from Stanfood is not established by the data.
- **EVGR has real menus through 2025-06-22 only**, plus five Dinner services 2025-09-22 → 09-26. Its 36 later rows are artifacts (P8). Published hours say EVGR kept serving dinner in 2025–26, so absence here is absence of data, not closure.
- Branner and Casper have fewer dates from Fall 2025 because their weekend services stopped (Casper) or are absent.

### 2.4 Calendar gaps

116 of the 1,643 days in the span have no data at any hall (the pipeline lists them: winter breaks of 20–23 days each year, 2025-09-05 → 09-19, short breaks). Per-hall gaps are in `gaps_by_hall.csv` (196 ranges) and the pipeline README. No source distinguishes "closed" from "not captured".

### 2.5 Meals per hall-day

| hall | B+L+D | L+D only | other combinations |
|---|---|---|---|
| Arrillaga | 1,241 | 100 | 18 |
| Branner | 227 | 280 | 23 |
| EVGR | 42 | 205 | 51 |
| Florence Moore | 610 | 86 | 22 |
| Gerhard Casper | 358 | 175 | 59 |
| Lakeside | 723 | 34 | 18 |
| Ricker | 576 | 111 | 19 |
| Stern | 760 | 13 | 10 |
| Wilbur | 726 | 20 | 23 |

Branner's published hours never include breakfast, yet 246 Branner hall-days have a Breakfast service in the table (227 of them with all three meals). All 246 are flagged by `service_validity` (191 `outside_published_hours`, 55 `hall_closed_per_hours`). Services flagged closed or outside hours total 752 services, 7,776 rows (3.56% of rows): Branner 417 services, Casper 193 (from 2025-09-20), EVGR 137, five others 1 each.

### 2.6 Source overlap and how it is reconciled

- 14,277 of 18,170 services (78.6%) have **one** source. 13,682 (75.3%) are Stanfood-only.
- Where two or more sources cover a service, the **whole menu of the highest-priority source is kept** and the others are discarded for that service. There is no dish-level merging, except that 5,816 entree.today rows received allergens from Stanfood.
- Stanfood lost to an official source on 2,475 services (31,361 Stanfood rows discarded): NeilMin 1,012 services, entree.today 726, kevintran 382, FlammingFrost 202, maleeka 133, own collector 19, Deanbarrow 1.
- Consequence: **a hall's series switches source on exact dates.** Arrillaga: entree.today until 2024-12-12, Stanfood from 2025-01, FlammingFrost 2025-03-17 → 29, kevintran 2025-05-06 → 29, maleeka 2025-11-08 → 14, NeilMin from 2026-09-15, own collector from 2026-11-01. Each switch changes which fields exist and how many items are listed. On the 726 Arrillaga services where both exist, entree.today lists 5,942 rows and Stanfood 6,970 (entree skips items that have no ingredient list).

### 2.7 How a dish is identified, and how reliable that is

**By name.** `dish_key` is the only identity that spans the table. It folds case, whitespace and quote style, nothing else.

- 3,288 dish names in `dishes`; 3,325 across all adapter rows; 3,060 in all Stanfood rows.
- Stricter normalization would merge some of them (`eda/05_dish_identity.py`):

| extra normalization | names that would merge | into groups | rows in affected groups |
|---|---|---|---|
| strip accents and punctuation, `&` = `and` | 42 | 21 | 4,760 (2.2%) |
| + drop `*NOT HALAL*`, `(Branner)`-style suffixes | 149 | 74 | 15,614 (7.1%) |
| + plural stripping, stop words, word order (over-merges; upper bound) | 248 | 121 | 22,465 (10.3%) |

  The 7.1% is dominated by two groups: "Panini Station" / "Panini Station (Branner)" (6,142 rows) and "Gluten-Free Waffles" / "Gluten Free Waffles" (2,880). 46 names carry a `*NOT HALAL*` suffix (467 rows, 2022-05 → 2025-08) and so count as different dishes from their unsuffixed twins.

- The opposite error also exists: **one name, several recipes.** R&DE alternates recipes under a name (the pipeline's drift file lists 70 such events over 25 names).

**By recipe id** (official scrapes from 2026-09-15 only; 18,454 rows, 8.4%).

- 1,261 recipe ids across all adapter rows: 1,255 map to one name, 6 to two or three (one is a placeholder id `0`, one is `12341234` shared by "Tofu Bulgogi" and "Beef Bourguignon").
- 1,214 names with a recipe id: 1,164 have one id, 46 have two, 4 have three ("Grilled Chicken" has two ids on 523 rows).
- So within Fall 2026 name and recipe id agree almost one-to-one. Recipe ids cannot be projected backwards: nothing before 2026-09-15 has them.

**By Stanfood foodId.** 3,069 foodIds ↔ 3,060 names (9 names have two foodIds). A foodId is a name, not a recipe: its attributes never change (section 3.2).

### 2.8 Field completeness over time

Percent of rows in which the field is present (not null), by term. All halls together; within a term the halls differ by a few points only, except where noted below.

| term | rows | ingredients | allergens | veg tag known | vegan tag known | GF tag known | halal known | recipe id | photo |
|---|---|---|---|---|---|---|---|---|---|
| 2022 Spr → 2024 Win (8 terms, Arrillaga only) | 15,990 | 100 | 0 | 100 | 100 | 100 | 0 | 0 | 0 |
| 2024 Spr | 20,571 | 10.7 | 99.7 | 74.1 | 58.5 | 57.3 | 67.2 | 0 | 72.7 |
| 2024 Sum | 4,783 | 38.6 | 99.4 | 83.0 | 70.6 | 66.2 | 65.7 | 0 | 51.1 |
| 2024 Fall | 19,914 | 9.7 | 99.7 | 74.6 | 58.4 | 54.1 | 68.3 | 0 | 71.3 |
| 2025 Win | 19,204 | 9.9 | 100 | 73.3 | 57.3 | 51.0 | 70.2 | 0 | 66.4 |
| 2025 Spr | 20,372 | 22.1 | 100 | 57.6 | 44.1 | 57.8 | 52.8 | 0 | 57.8 |
| 2025 Sum | 7,029 | 0.0 | 100 | 71.1 | 52.5 | 45.1 | 66.2 | 0 | 61.5 |
| 2025 Fall | 24,869 | 6.3 | 100 | 55.0 | 43.2 | 38.9 | 49.5 | 0 | 49.1 |
| 2026 Win | 23,775 | 0.1 | 100 | 48.4 | 36.8 | 32.6 | 43.5 | 0 | 48.4 |
| 2026 Spr | 24,964 | 0.0 | 100 | 45.8 | 33.3 | 30.8 | 41.4 | 0 | 47.5 |
| 2026 Sum | 17,743 | 0.0 | 100 | 48.4 | 33.5 | 31.7 | 42.7 | 0 | 51.0 |
| 2026 Fall | 19,259 | 92.9 | 100 | 98.6 | 98.5 | 98.4 | 62.9 | 95.8 | 1.1 |

How to read it:

- **Ingredients exist in two disjoint blocks**: Arrillaga 2022-05 → 2024-12 (entree.today) and all halls from 2026-09-15. In between, only the three short official scrapes have them (March 2025, May 2025, November 2025). For non-Arrillaga halls, 2024-03 → 2025-03 has no ingredient list at all.
- **A known tag means different things by source.** entree.today and the full scrapes report True or False. Stanfood reports True or nothing. kevintran reports nothing for vegetarian/vegan. So "% vegetarian tag True" is 69–75% in every entree term, 71–74% in Stanfood terms through summer 2025, 46–53% in Stanfood terms after (the cliff, section 3.2), 57% in Spring 2025 (kevintran's 22 dates have no vegetarian tag), and 67% in Fall 2026. None of those movements is a menu change. Figure 1, top right, shows this next to the classifier's measure, which does not have the drop.
- **Allergens**: absent 2022-05 → 2024-03 (entree has none). From 2024-03-27 they come from Stanfood, whose values are today's values for every past date.
- **Halal**: no source reports it before 2024-03; R&DE stopped emitting it on 2026-10-20.
- **Kosher**: reported only by the full scrapes; True on 6 rows.
- **Photos**: Stanfood only, and concentrated on old foodIds (44.5% of foodIds first seen in Spring 2024 have one, under 3% of those first seen from Fall 2024 on). 80.4% of Stanfood rows in 2024 have a photo, 48.8% in 2026. Fall 2026 official rows have none.
- **Station / category / nutrition**: never present.
- **Hall exceptions**: Arrillaga 2024 Spring → Fall has ingredients on 98–100% of rows and photos on 0–2% (entree is the kept source); the other halls are the reverse.

The classifier's evidence shifts the same way: own ingredient list on 100% of rows through Winter 2024, 0–39% from Spring 2024 to Summer 2026 (borrowed list 61–96%), 92.8% in Fall 2026. Its "unknown" share for vegetarian is 0.6–1.7% through Winter 2024, 4–8% from Spring 2024 to Summer 2025, and 16.6–18.9% from Fall 2025 on. That last step is the new station items of 2025-09-20, most of which have no usable ingredient list.

![completeness over time](eda-figures/completeness_over_time.png)

_Figure 1. Diagnostic. Source mix, three vegetarian measures on the same rows, the Stanfood tag cliff, and dishes per Lunch/Dinner service. Dashed lines: 2024-06-24, 2025-09-20, 2026-01-29._

### 2.9 The listing convention changed three times

Percent of Lunch/Dinner services (all halls except EVGR) that list each item, by term (`eda/10_data_problems.py`, P6):

| term | services | dishes per service | Panini Station | GF Penne | Composed Salad | Soup of the Day | Seasonal Vegetable Board | Grilled Chicken | Craveable Grains |
|---|---|---|---|---|---|---|---|---|---|
| 2024 Win (Arrillaga only) | 158 | 10.3 | 0 | 1 | 0 | 0 | 0 | 0 | 0 |
| 2024 Spr | 1,219 | 11.3 | 0 | 12 | 0 | 0 | 0 | 0 | 0 |
| 2024 Sum | 338 | 10.0 | 85 | 18 | 0 | 0 | 0 | 0 | 0 |
| 2024 Fall | 1,300 | 10.7 | 59 | 78 | 0 | 0 | 0 | 2 | 0 |
| 2025 Spr | 1,243 | 10.8 | 57 | 92 | 0 | 0 | 0 | 0 | 0 |
| 2025 Fall | 1,240 | 14.9 | 55 | 80 | 69 | 61 | 74 | 56 | 0 |
| 2026 Win | 1,161 | 15.9 | 48 | 83 | 72 | 59 | 77 | 57 | 46 |
| 2026 Spr | 1,144 | 17.2 | 57 | 82 | 75 | 60 | 87 | 56 | 81 |
| 2026 Fall | 819 | 17.6 | 64 | 75 | 80 | 72 | 84 | 59 | 80 |

First week with at least 20 listings: Panini Station 2024-06-24; Composed Salad, Soup of the Day, Seasonal Vegetable Board, Grilled Chicken, Grilled Vegan Option, Handmade Pizza 2025-09-22; Craveable Grains and Flavor Forward Legumes 2026-02-02 (first seen 2026-01-29); Grilled Vegan/Vegetarian 2026-03-02.

Whether these stations existed physically before they were listed is not in the data. "Grilled Chicken" alone goes from 31 rows in 2024-09-20 → 2025-06-10 to 2,091 rows in 2025-09-20 → 2026-06-10.

## 3. Stanfood specifically

Script: `eda/04_stanfood.py`.

### 3.1 Share and reach

| scope | rows | dates | hall-days | services | names |
|---|---|---|---|---|---|
| every Stanfood row (`all_source_rows`) | 200,937 | 888 | 5,835 | 16,157 | 3,060 |
| Stanfood rows kept in `dishes` | 169,576 | 840 | 5,084 | 13,682 | 2,627 |
| `dishes`, all sources, from 2024-03-27 | 202,456 | 895 | 5,898 | 16,325 | 3,069 |
| `dishes`, official-derived only, from 2024-03-27 | 32,880 | 340 | 993 | 2,643 | 1,882 |
| `dishes`, official-derived only, halls other than Arrillaga | 22,589 | 98 | 654 | 1,648 | 1,633 |

**Stanfood-only analysis** (take every Stanfood row from `all_source_rows.parquet`): one source, one schema, 9 halls, 2024-03-27 → 2026-11-01, 888 dates. No source switches. No ingredients, no explicit False tags, no recipe ids, the tag cliff, and the meal-label errors from April 2025.

**Stanfood + official** (the unified table from 2024-03-27): 7 more dates (2026-11-02 → 11-08) and 168 more services. It gains ingredients, explicit tags and recipe ids on 340 dates, at the cost of a source switch on each of those dates. Official-derived rows replace 31,361 Stanfood rows on 2,475 services.

Before 2024-03-27 there is no Stanfood, so any series that must reach back to 2022 is Arrillaga from entree.today, and joins Stanfood either at 2024-03-27 (Stanfood-only choice) or at 2024-12-13 (unified table).

### 3.2 Missing tags: a cohort cliff, not a uniform 40%

The README's figure (Stanfood omits about 37–39% of official vegetarian/vegan tags) is correct as an average over the NeilMin overlap: 3,715 of 10,137 official vegetarian tags are missing (36.6%). Split by when the foodId first appears in Stanfood:

| foodId first seen | matched rows (same dish, same service, NeilMin) | official vegetarian | missing in Stanfood | official vegan | missing in Stanfood |
|---|---|---|---|---|---|
| before 2025-01-25 | 8,854 | 6,458 | 48 (0.7%) | 4,459 | 49 (1.1%) |
| 2025-01-25 or later | 6,108 | 3,679 | 3,667 (99.7%) | 2,802 | 2,796 (99.8%) |

The same split holds against FlammingFrost (March 2025: 13 of 1,477 missing vs 120 of 121) and maleeka (November 2025: 23 of 820 vs 251 of 251). Gluten-free and halal behave the same way (old foodIds: 99 of 4,274 GF tags and 355 of 4,454 halal tags missing against NeilMin; new foodIds: 2,930 of 2,935 and 3,656 of 3,668).

By first-seen date the change is sharp: of foodIds first seen 2025-01-13 → 01-23, 30 of 38 carry a diet tag; of those first seen 2025-01-25 → 02-09, 2 of 71 do. Of all 1,724 foodIds first seen from 2025-01-25 on, 20 carry any diet tag; of the 1,345 first seen earlier, 1,069 do (79.5%, in line with official data, where about 80% of rows carry a tag).

What this means in practice:

- For a **foodId first seen before 2025-01-25**, an absent tag is very likely a real "no": against NeilMin, 99% of official vegetarian and vegan tags are present, 98% of gluten-free, 92% of halal. For a later foodId, a tag is simply unknown.
- The share of kept Stanfood rows that belong to post-cliff foodIds is 0% through 2024, about 5% in spring 2025, **24–36% from 2025-09 on**. The jump in September 2025 is because every newly listed station item (section 2.9) is a new foodId.
- **By hall**, the rate of Stanfood rows with any diet tag was 67–90% everywhere in 2024 → summer 2025 and 36–60% in 2026 Winter/Spring. Lowest: Branner 36%, Arrillaga 44–48%, Wilbur 48–49%. Highest: Lakeside 56–59%, Ricker 54–59%. Halls that list more of the new station items lose more.
- **By dish type**: new dishes and the generic station items are untagged; long-running dishes are tagged.
- When Stanfood does carry a tag it is almost always right: 3 of 6,413 Stanfood vegetarian tags on old foodIds disagree with NeilMin.
- **Allergens do not have the cliff.** Exact agreement with NeilMin is 92.5% for old foodIds (8,854 rows) and 95.5% for new ones (6,108 rows). For old foodIds the dominant error is Stanfood showing none where the official menu shows some (524 rows, 5.9%).
- **Every Stanfood attribute is a single snapshot taken on 2026-11-01.** Across 3,069 foodIds, none has more than one tag set, allergen set, name or photo across dates. A Stanfood row for 2024 carries the tags and allergens the app held in November 2026. Stanfood therefore cannot show a recipe or label changing over time; it can only show which names were listed.

### 3.3 Wrong meal / hall / day: about 9% on average, concentrated in time, hall and meal

On the 24,855 Stanfood rows that fall on a service covered by a complete official scrape ("reference services", from `all_source_rows`):

| where the official data has that dish | rows | % |
|---|---|---|
| same service | 22,475 | 90.42 |
| same day and hall, other meal | 1,811 | 7.29 |
| elsewhere (other time) | 279 | 1.12 |
| same day, other hall | 221 | 0.89 |
| adjacent day | 28 | 0.11 |
| never in any official source | 24 | 0.10 |
| superseded official version | 17 | 0.07 |

So the README's "~90% exact, ~9% misplaced" checks out (9.6% not in the same service). It is not uniform:

- **By period**: same-service rate is 98.4% in 2025-03 (2,176 rows), 95.9% in 2025-05 (3,958), 84.2% in 2025-11 (1,826; the reference scrape there is sparse, which inflates mismatches), 91.8% in 2026-09 (5,916), 86.9% in 2026-10 (10,643).
- **One week does most of the damage**: 2026-10-26 → 10-30 has 36–54% same-service per day. Leaving out 2026-10-26 → 10-31, the rate is 94.4% (22,764 rows).
- **By meal**: Breakfast 82.2%, Lunch 91.6%, Dinner 93.6%.
- **By hall**: Arrillaga 95.5%, EVGR 94.0%, Wilbur 93.5%, Florence Moore 91.6%, Ricker 90.0%, Lakeside 89.7%, Stern 89.7%, Casper 83.6%, Branner 82.1%.
- **Ignoring the meal label**, 97.7% of reference rows are in the official menu of that hall on that day. The meal label is the weak field, the hall-day is fairly reliable.

All reference services are in 2025-03 or later, so this says nothing direct about 2024. A separate check covers the whole Stanfood period: a weekday Breakfast service whose dishes are mostly dishes that official sources list almost never at breakfast (definition in the script).

| half-year | weekday Stanfood Breakfast services | made of lunch/dinner dishes | of which flagged by the pipeline |
|---|---|---|---|
| 2024 H1 | 450 | 0 | 0 |
| 2024 H2 | 517 | 0 | 0 |
| 2025 H1 | 753 | 64 (first 2025-04-07) | 3 |
| 2025 H2 | 537 | 106 | 10 |
| 2026 H1 | 733 | 151 | 4 |
| 2026 H2 | 462 | 83 | 20 |

By hall, weekdays: Branner 91 of 191 Breakfast services, Casper 77 of 292, Ricker 77 of 416, Wilbur 46 of 525, Lakeside 43 of 521, Stern 39 of 538, Florence Moore 22 of 449, EVGR 9 of 48, **Arrillaga 0 of 472**. 168 of the 404 are already excluded by `service_validity` (closed or outside hours); 186 are marked `ok`. Counting weekends too, 460 hall-days and 6,725 kept rows are in such Breakfast services.

Reading: Stanfood's meal labels look clean from 2024-03 to 2025-03 and unreliable for Breakfast after, mostly at halls that serve no or little breakfast. This heuristic sees only the Breakfast slot; on a day with fully rotated labels the Lunch and Dinner labels are wrong too.

### 3.4 Other Stanfood facts

- 8,144 kept Stanfood rows (4.8%) are names that never appear in any official source. The official vocabulary for 2025 is four weeks, so this mostly measures how little official data exists, as the pipeline notes say.
- Stanfood stops at 2026-11-01 (the pull date). The permission note in the data directory covers what was already pulled.
- `photo_url` points at Stanfood's storage host. 344 images exist.

## 4. Feasibility of the candidate questions

Ratings: **solid** / **feasible with caveats** / **weak** / **not supportable with current data**.

### 4.1 "Are halls increasing or decreasing the amount of meat served over time?"

**Rating: feasible with caveats, for "share or count of listed dishes that contain meat". Not supportable for "amount served".**

What it needs:

| variable | exists? | coverage |
|---|---|---|
| contains meat/fish (binary) | yes: `inferred_vegetarian = 'no'` | known on 88.5% of rows; decided from the row's own ingredients on 21.9%, from a same-name ingredient list on another date on 73.2% |
| which animal | partly: 42,787 of the 43,095 "no" rows have a rule id in `diet_evidence` (`M_CHICKEN` 38,876 hits, `M_BEEF` 11,319, `M_PORK` 11,290, `F_SPECIES` 4,252, …) | it records an ingredient match, so chicken base in a soup counts as chicken. It is not "the dish's protein" |
| is this a main dish, a side, a station, a condiment | no | needs annotation (section 6) |
| quantity | no | — |

First-pass computation (`eda/06_meat_first_pass.py`; rows exclude placeholders, provisional rows and services flagged closed/outside hours: 191,507 rows). Three definitions:

- **A**: pipeline not-vegetarian rows ÷ rows with known status.
- **B**: A, leaving out the 34 names that have ≥ 1,000 rows (they are 95,222 of the 191,507 rows).
- **C**: a crude name-only tagger written for this report (`eda/common.py`, `name_protein`), same rows as B. A name-only method is the only kind whose coverage is identical in every source and year.

Percent of offerings classed as containing meat or fish:

| term | scope | rows | main source | % unknown to pipeline | % rows that are high-frequency names | A | B | C |
|---|---|---|---|---|---|---|---|---|
| 2022 Spr | Arrillaga | 839 | entree | 1.5 | 32.3 | 29.4 | 31.7 | 30.5 |
| 2022 Fall | Arrillaga | 2,220 | entree | 1.7 | 31.4 | 26.3 | 26.6 | 25.6 |
| 2023 Spr | Arrillaga | 2,100 | entree | 1.3 | 32.4 | 24.8 | 25.3 | 24.3 |
| 2023 Fall | Arrillaga | 2,293 | entree | 1.7 | 32.2 | 26.8 | 28.1 | 27.5 |
| 2024 Spr | Arrillaga | 2,103 | entree | 0.5 | 32.5 | 22.5 | 27.5 | 27.4 |
| 2024 Fall | Arrillaga | 1,894 | entree | 0.4 | 43.3 | 16.7 | 23.4 | 23.0 |
| 2025 Spr | Arrillaga | 2,176 | Stanfood | 2.3 | 55.3 | 23.3 | 24.5 | 24.1 |
| 2025 Fall | Arrillaga | 3,477 | Stanfood | 19.4 | 65.0 | 25.4 | 21.2 | 20.4 |
| 2026 Spr | Arrillaga | 3,550 | Stanfood | 19.7 | 63.8 | 25.5 | 24.9 | 23.0 |
| 2026 Fall | Arrillaga | 2,445 | NeilMin | 16.2 | 65.1 | 22.4 | 20.5 | 19.3 |
| 2024 Spr | all 9 halls | 17,811 | Stanfood | 3.6 | 30.1 | 24.8 | 26.4 | 25.1 |
| 2024 Fall | all 9 halls | 17,902 | Stanfood | 3.0 | 44.7 | 22.2 | 22.9 | 21.7 |
| 2025 Spr | all 9 halls | 14,708 | Stanfood | 2.6 | 48.1 | 21.7 | 24.7 | 22.5 |
| 2025 Fall | all 9 halls | 21,775 | Stanfood | 15.3 | 55.8 | 24.0 | 23.0 | 21.4 |
| 2026 Spr | all 9 halls | 22,864 | Stanfood | 14.0 | 58.8 | 23.5 | 25.5 | 22.9 |
| 2026 Fall | 8 halls | 14,979 | NeilMin | 12.4 | 58.9 | 22.8 | 23.7 | 20.8 |

![meat first pass](eda-figures/meat_first_pass.png)

_Figure 2. Diagnostic. Top: the three definitions by month. Middle: what the rows are made of. Bottom: rows per month._

What this evidence does and does not show:

- The measure is computable for every month. The three definitions stay within about 5 points of each other except at Arrillaga in 2024, where A drops 7 points below B. On rows with their own ingredient list and outside the high-frequency names, the name-only tagger agrees with the pipeline: precision 98.2% (5,136 of 5,228), recall 90.8% (5,136 of 5,658).
- The level is lower in 2026 than in 2022 under every definition (Arrillaga, C: 30.5% → 19.3%; 2022 has one hall and 839–2,220 rows per term). **Do not read that as a finding yet.** A count-based check moves at the listing break, not gradually: meat-named, non-high-frequency dishes per Arrillaga Lunch/Dinner service are 1.7–2.3 in every term from Spring 2022 to Spring 2024, 1.1 in Summer and Fall 2024, and 1.1–1.7 after. The other halls show the same step between Spring 2024 (2.3 per service) and Fall 2024 (1.5) inside a single source. Something about the published menus changed around 2024-06-24. The data cannot say whether kitchens served fewer meat dishes or the site began naming them differently.
- Definition A at Arrillaga swings from 22.5% to 16.7% to 23–25% across 2024–25 largely because the listing of the always-on meat items is unstable there: "Panini Station" is on 8% of Arrillaga Lunch/Dinner services in 2024-11 and 92% in 2024-12, and "Performance Bar" has 2 Arrillaga rows in 2024-09 and 49 in 2025-01.

Confounders and artifacts that can fake a trend, each observed in this data:

1. **Listing-convention breaks** on 2024-06-24, 2025-09-20, 2026-01-29 (section 2.9). They add always-on rows, some meat ("Grilled Chicken", "Performance Bar", "Panini Station"), most not. Shares fall or rise with the denominator.
2. **Three names are 43.9% of all meat rows.** Whether they count decides the level.
3. **Source switches** on exact dates (section 2.6). entree.today drops items without an ingredient list; Stanfood does not.
4. **Borrowed ingredients.** From 2024-03 to 2026-09, 61–96% of rows per term are classified from another date's recipe for the same name (median donor gap per term 0–113 days). R&DE alternates recipes under one name (Pasta Station with and without chicken).
5. **Unknown share rises from 1–4% to 12–20%** in Fall 2025 (station items). Dropping unknowns from the denominator is not neutral.
6. **Published tags cannot be used across time at all** (Stanfood has no False, and the cliff).
7. **Phantom services** (752 services flagged closed/outside hours) and **Stanfood breakfasts filled with dinner dishes** (460 hall-days from 2025-04) add meat rows to the wrong meal. A hall-day grain is safer than a meal grain for Stanfood after 2025-03.
8. **Placeholders** ("Chef's Choice Egg Special") carry no content.
9. **Menu cycle**: a window shorter than one cycle (21, 28 or 35 days) samples part of the rotation.
10. **Summer and breaks**: different halls each summer; weeks with 2–4 halls.
11. **Hall mix**: EVGR drops out after 2025-06; Casper loses weekends from 2025-09.
12. **Offerings are not servings.** One row for a carving station and one for a condiment weigh the same. The only quantity data are the OSF tray weights: Stern, Fall 2022 and 2023-04-10 → 05-19, 56 + 109 + 66 rows. Too small and too early to calibrate anything.

What would make it defensible: a fixed, documented list of excluded generic items; a dish-level "role" annotation (main / side / station / condiment) so that the unit is main dishes; a name-based protein label validated against the ingredient-bearing rows; results shown separately on each side of 2024-06-24 and 2025-09-20; Arrillaga-only for anything before 2024-03-27.

### 4.2 "Most common dishes / ingredients / cuisines"

**Dishes: solid** as a count of listings by name, with one caveat that changes the answer: the top of the list is generic. The ten most frequent names are Seasonal Steamed Vegetables (11,880 rows), Performance Bar (10,038), Penne Pasta (Gluten-Free) (8,320), Pasta Marinara (6,645), Panini Station (5,738), Pasta Alfredo (4,710), Seasonal Vegetable Board (4,492), Assorted Allergy-Friendly Items (4,289), Scrambled Eggs (4,267), Steel Cut Oatmeal (4,000). 30 names are half of all rows. Name variants split 2–7% of rows across duplicate names (section 2.7). Counts mix eras with different halls: a raw all-time count is 6.4% from 2022–23.

**Ingredients: feasible with caveats** where ingredient lists are observed, **weak** elsewhere.

- Observed lists: 47,825 rows (21.9%): Arrillaga 2022-05 → 2024-12, three short 2025 windows, all halls from 2026-09-15.
- 2,235 of the 3,288 names have an ingredient string somewhere; those names cover 207,044 rows (94.8%). Using them for other dates is the same borrowing the classifier does, with the same recipe-variant risk.
- The vocabulary is manageable: 3,094 distinct ingredient strings; 2,622 distinct top-level ingredient heads (text before any parenthesis), of which 53 cover 50% of occurrences, 203 cover 80%, 640 cover 95%, 1,345 cover 99%; 591 occur once. Heads are not yet normalized ("onion" and "onions" are separate).
- Ingredient lists are unordered by quantity as far as the data shows, and some are partial ("Creamy Mac & Cheese" = "macaroni"). Station items list a description, not a recipe ("Seasonal Assortment of Fresh Vegetables, Salads, Beans, Whole Grains, Hard Boiled Eggs, Baked Chicken, Tofu").
- "Most common ingredient" is dominated by salt (20,567 occurrences), oil blend (11,469) and garlic (10,954) unless a food-group mapping is added.

**Cuisines: not supportable today; feasible with caveats after annotation.** No cuisine field exists in any source. Job size and provenance in section 6. Many of the most frequent names have no cuisine in any useful sense (the generic items above), so a cuisine label will be "none/generic" for a large share of rows however it is done.

### 4.3 "Which halls have the most diverse options?"

**Rating: feasible with caveats.** The data supports several different things called diversity, and they rank the halls differently.

First pass (`eda/07_diversity_first_pass.py`), AY2025-26 window 2025-09-20 → 2026-06-10, Lunch and Dinner, placeholders and flagged services excluded; 55,090 rows, 97.7% Stanfood:

| hall | services | rows | distinct names | distinct names in 322 random services | dishes per service | effective number of dishes | top-20 names' share of rows | names seen once |
|---|---|---|---|---|---|---|---|---|
| Arrillaga | 473 | 9,178 | 571 | 515 | 19.4 | 94 | 66.0% | 28.7% |
| Branner | 322 | 3,080 | 279 | 279 | 9.6 | 50 | 70.7% | 28.3% |
| Florence Moore | 464 | 8,203 | 460 | 429 | 17.7 | 82 | 67.9% | 19.6% |
| Gerhard Casper | 339 | 4,776 | 745 | 729 | 14.1 | 181 | 46.5% | 41.1% |
| Lakeside | 476 | 7,568 | 755 | 663 | 15.9 | 145 | 54.4% | 31.9% |
| Ricker | 460 | 5,662 | 839 | 713 | 12.3 | 121 | 59.8% | 43.4% |
| Stern | 452 | 7,687 | 655 | 605 | 17.0 | 150 | 53.2% | 24.0% |
| Wilbur | 476 | 8,898 | 425 | 404 | 18.7 | 80 | 68.6% | 13.4% |

(EVGR has 9 services in this window and is not comparable.)

- By **choices at one meal** (dishes per service) the order is Arrillaga, Wilbur, Florence Moore, Stern, Lakeside, Casper, Ricker, Branner.
- By **variety over the year** (distinct names at equal service counts) it is Casper, Ricker, Lakeside, Stern, Arrillaga, Florence Moore, Wilbur, Branner. Nearly the reverse.
- The same computation on AY2024-25 gives a similar split, with Casper again first on variety and near last on dishes per service.

Caveats specific to this question:

1. **Unit of analysis decides the answer**: per service, per hall-day, per cycle, per year; names vs recipes vs categories.
2. **Stray rows inflate variety.** On reference services 0.9% of Stanfood rows belong to another hall that day and 1.1% to another time. A hall with 4,776 rows would collect roughly 50–100 stray names, and 41–43% of Casper's and Ricker's names are seen once. Requiring a name to appear at least twice at a hall is a cheap guard; its effect should be reported.
3. **Service counts differ** (Branner 322, Casper 339, others 452–476), so raw distinct counts need equalizing.
4. **Generic rows are half of everything** and are near-identical across halls, which compresses any share-based index.
5. **Name variants** create false variety ("Chicken Tinga" vs "Chicken Tinga *NOT HALAL*"); alternated recipes under one name hide real variety.
6. **Shared menus**: Arrillaga, Wilbur and Florence Moore run nearly the same cycle (name-set Jaccard 0.79–0.87 in AY2025-26; 84–98% of their non-generic Lunch/Dinner rows are also listed at another hall the same day). Branner shares almost nothing (Jaccard 0.07–0.09 with every hall; 8.7% of rows shared same-day). "Diversity across the system" and "diversity at a hall" are different questions.
7. **Cuisine or category diversity** needs the annotations of section 6.
8. Comparing a hall's diversity **across years** runs into the listing breaks; comparing halls **within** one academic year from one source does not.

### 4.4 "How easy is it to serve a nutritious meal at each hall?"

**Rating: not supportable as a nutrition question with current data. Weak as a tag-availability question, and then only for Fall 2026.**

- **No nutrient data.** The official site exposes no calories or macros. The only nutrition file is `davidmaemoto__StanfordNutrition/food_data.json`: 279 rows, **49 distinct dishes**, two undated snapshots from early 2024, serving size / calories / carbs / fat / protein. All 49 names match a `dish_key`; they are staples that cover 40,911 rows (18.7%), which is far from a meal.
- **No portion, no plate composition, no station grouping.** "A meal" cannot be assembled from rows without a role/category annotation.
- **What exists**: published vegan / vegetarian / gluten-free tags and allergens with explicit True/False for 16,812 non-provisional official rows in 1,054 services, 2026-09-15 → 11-02; ingredient lists on about 95% of those rows.
- **A first-pass availability measure saturates.** In that window, every hall's every Lunch/Dinner service lists at least 3 vegan-tagged dishes (100% of 726 services across 8 halls). Mean vegan-tagged dishes per Lunch/Dinner service: Arrillaga 10.0, Wilbur 9.7, Florence Moore 9.3, Stern 9.3, Lakeside 8.7, Casper 8.4, Ricker 7.9, Branner 5.6. The ordering follows menu length (21.4 → 9.7 dishes per service), so it restates "how many items are listed".
- **Before 2026-09-15** the tags cannot support hall comparisons after the cliff, and there are no explicit negatives.
- Branner is a distinct case that the data does show: 0.5% of its official rows declare milk and 0.0% declare egg, wheat, soy or sesame (666 rows), while the other seven halls declare milk on 16–22% of rows, wheat on 23–32% and soy on 27–36%.

Routes that would change the rating, all involving inference that must be tracked: (a) map ingredient heads to food groups and define "a balanced plate is available" per service (needs the role annotation and a food-group table; coverage limited to ingredient-bearing rows unless borrowed); (b) join an external nutrient database to recipes (large inferred layer, no quantities per ingredient in the data, so per-serving nutrients would be guesses); (c) obtain recipe nutrition from R&DE (outreach drafted in the data directory, not sent).

## 5. Other question families the data could support

Neutral list. "Support" refers to the data, not to interest.

| family | what it would take | how well supported |
|---|---|---|
| **Menu-cycle periodicity** | nothing new: names by hall-day | **Strong signal.** Mean Jaccard of a hall-day's Lunch+Dinner names with the same hall N days later: Arrillaga 2022-09 → 2024-06 peaks at 21 days (0.49; 0.39 at 42); Arrillaga and Wilbur in AY2024-25 at 28 days (0.61, 0.46); Wilbur in Spring 2024 at 28 days (0.70); AY2025-26 at 35 days (Wilbur 0.76, Arrillaga 0.53, Stern 0.45); Fall 2026 official data at 35 days (Wilbur 0.51). Lags of 1–7 days are 0.01–0.10 everywhere, and lags that are not a multiple of the cycle stay under 0.2. Ricker shows no cycle in AY2025-26 (0.09 at 35). Figure 3. The exact dates of the cycle-length changes were not pinned down |
| **Hall similarity / shared menus** | one academic year, one source | Well supported within AY2024-25 or AY2025-26 (section 4.3, point 6). Sensitive to Stanfood's stray hall assignments at the 1–2% level |
| **Dish lifetimes and novelty** | first/last date per name | Computable: of 3,233 non-placeholder names, 852 appear on one date only, 1,087 span ≤ 30 days, 1,283 span more than a year; median 4 distinct dates. Left-censored at 2022-05 (Arrillaga) and 2024-03 (others), right-censored now. Name variants create false births. New names per term spike when a new source or new halls enter (421 in Spring 2024) |
| **Allergen prevalence by hall** | official rows for explicit values | Solid for Fall 2026 (16,812 rows): e.g. soy declared on 27–36% of rows at 7 halls, 0% at Branner. For 2024-03 → 2026-09 only Stanfood's November-2026 snapshot of allergens exists, usable for composition, not for change. None before 2024-03 |
| **Label errors and recipe drift** | already built by the pipeline | 76 conflict rows reviewed by hand (40 confirmed errors over 10 dishes), 70 drift events over 25 names. Small counts; mostly from Fall 2026 because that is where full detail exists |
| **Weekday and meal effects** | service-level counts | Computable. In AY2025-26 weekday Lunch/Dinner services list 15.7–16.5 dishes, weekend Lunch 14.7–14.8, weekday Breakfast 7.9–9.0, Sunday Breakfast 5.9. Meal-level results after 2025-03 inherit Stanfood's meal-label errors |
| **Forecast vs served** | collector `captures[]`; NeilMin `recovered/menu_revisions.csv.gz` | Collector: 10 served dates so far. Across its 16 menu dates, 224 of 341 services have more than one captured version (fingerprints differ; the item count changes in 111). NeilMin history: 2,464 planned-then-removed dish entries for 2026-09-15 → 11-07 (per the data directory's notes; not re-counted here) |
| **Phantom services** | `service_validity` | 752 services flagged closed/outside hours, concentrated at Branner, Casper, EVGR. Depends on the hours table, which has capture gaps |
| **Halal labelling** | names with `*NOT HALAL*`, `is_halal` | 46 names / 467 rows with the suffix (2022-05 → 2025-08). The tag vanishes at source on 2026-10-20 |
| **Plant-forward naming** | name patterns | 104 names contain "plant" (4,873 rows), 25 contain "vegan" (3,492 rows). A naming study, robust to the tag problems |

![menu cycle](eda-figures/menu_cycle_lag.png)

_Figure 3. Diagnostic. Self-similarity of a hall's menu by lag._

**External datasets** (`external-datasets/`), what each could add and how small it is:

| dataset | size | could add |
|---|---|---|
| `osf-scoops-portion-nudge` | 3 CSVs: 56, 66, 109 rows. Stern, 2022-05/10 → 12 and 2023-04-10 → 05-19 | The only **quantities**: meat-tray weights (lbs) by meat type and swipe counts. 109 rows carry a dish name. One hall, two quarters |
| `osf-plates-planetary-plate` | 33-row sheet + scanned PDF. Florence Moore, 2020-01-13 → 02-18 | Which meat was served by weekday before the menu data begins. A single pre-2022 reference point |
| `davidmaemoto__StanfordNutrition` | 279 rows, 49 dishes, two 2024 snapshots | Calories and macros for staples only |
| `hours-history` | `hours.csv` 997 rows, `closures.csv` 215 rows; 2020-05 → 2026-10 with capture gaps | Published opening hours by hall × day type × meal over time. Already used for `service_validity`. Could support "when was each hall open" directly |
| `rde-official-pdfs` | 7 PDFs, Dec 2024 → Oct 2026 | Planned weekly dinner specials and event calendars (not parsed), one kosher product list |
| `NeilMin…/recovered/` | `menu_revisions.csv.gz`, `gap_specials_from_pdfs.csv` (35 hall × week rows) | Planned-vs-final revisions for Fall 2026; three specials posters from the 2025–26 period |
| `matmat202…/recovered/aux_versions/` | food trucks (30 versions), meal plans (24), cafés, hours; 2026-10-17 → 11-07 | Context about non-hall dining, three weeks |
| `wayback/` | — | No dish data in any capture |

## 6. Annotation needs and provenance

### 6.1 Size of the job

Anything annotated per **dish name** (cuisine, protein type, role, category) has this size:

| scope | distinct names | rows | names covering 50% / 80% / 90% / 95% / 99% of rows | names with 1 row | names with ≤ 5 rows |
|---|---|---|---|---|---|
| whole table | 3,288 | 218,473 | 30 / 312 / 649 / 1,035 / 2,042 | 674 | 1,476 |
| not `placeholder_like` | 3,267 | 202,472 | 31 / 334 / 674 / 1,065 / 2,064 | 671 | 1,473 |
| Stanfood rows only | 2,627 | 169,576 | 28 / 275 / 556 / 833 / 1,608 | 565 | 1,229 |
| rows from 2025-09-20 | 2,349 | 110,610 | 19 / 196 / 448 / 788 / 1,562 | 507 | 1,193 |

Other countable units:

- Names across every adapter row (kept or not): 3,325.
- After the suffix/punctuation normalization of section 2.7: 3,213 groups.
- Recipe ids: 1,260 in the table; 677 in the collector archive's first 16 dates (665 names). New names keep arriving: 379 names were first seen in Fall 2026.
- Ingredient heads, for a food-group or protein mapping at ingredient level: 2,622 (203 cover 80% of occurrences, 640 cover 95%).
- Distinct ingredient strings: 3,094.

So a hand-checkable core is about 300 names (80% of rows) or about 1,000 names (95%); the last 5% of rows costs another 2,250 names. The 34 names with ≥ 1,000 rows deserve individual human decisions because each moves any aggregate.

### 6.2 What exists already: the diet classifier as a model

`pipeline/diet_classifier.py` and `research/09-diet-classifier.md` already do, for vegetarian/vegan, most of what the student asks for. Its pattern:

- **A value plus its basis, per row.** `inferred_vegetarian` ∈ {no, consistent_yes, unknown} with `vegetarian_basis` ∈ {ingredients, borrowed_ingredients, allergens, dish_name, name_model, none}. The inferred columns sit beside the published `is_vegetarian`; they never overwrite it.
- **Evidence kept as text.** `diet_evidence` records the rule id and the matched words, so any single decision can be audited.
- **Rules in a versioned data file.** `diet_lexicon.csv`: 132 rules, each with an id, pattern, effect, scope and a written reason.
- **Borrowing is recorded.** When a row has no ingredient list, the donor row's source, date and distance in days are stored.
- **Confidence by basis**, fixed constants, reduced with donor staleness.
- **An explicit unknown.** 11.5% of rows are `unknown` for vegetarian rather than guessed.
- **A gold set**: `diet_gold.csv`, 267 hand-labelled dishes, stratified by source plus 45 trap names, with a rationale per row; predictions stored in `validation/diet_gold_predictions.csv`. Checked today: 105 of 105 gold "no" predicted "no", no false "no".
- **A model only as a fallback**, with a version string on every row (`name_model_version = name-lr-2026-11-01-8717fa8c`), trained on the rules' outputs, never on published tags; used on 3,904 rows for vegetarian.
- **Disagreements stored, not resolved silently**: `label_conflict` (76 rows), each reviewed by hand in `diet_conflict_review.csv` with a category and rationale.
- **Tests**: 192 cases, including a hygiene test on the lexicon.

Its limits, as its author states: one annotator; the gold set was partly used for tuning; "consistent_yes" means nothing listed contradicts.

### 6.3 A provenance scheme for new variables

A scheme that lets the final project state, for any number, what was observed and what was inferred:

1. **Never edit observed columns.** Every added variable lives in its own file keyed by a stable key, joined at build time.
2. **One annotation file per variable per version**, e.g. `annotations/cuisine.v1.csv`, immutable once used; a new pass is `v2`. Keys: `dish_key` (with the normalization version that produced it), and `recipe_id` where one exists.
3. **Columns in every annotation file**:

   | column | content |
   |---|---|
   | `key`, `key_type` | `dish_key` or `recipe_id` |
   | `value` | the label; an explicit `unknown` and `not_applicable` (generic station, placeholder) are allowed values |
   | `method` | `observed_from_source` / `rule` / `human` / `llm` / `model` |
   | `method_detail` | rule id; annotator initials; model name + version + prompt file hash; classifier version |
   | `inputs_seen` | what the method was shown: name only / name + ingredients (which row's) / name + allergens |
   | `confidence` | method-specific; for an LLM, agreement across repeated runs is more defensible than a self-reported score |
   | `reviewed_by`, `review_date` | empty unless a human checked it |
   | `evidence` | matched text, or the model's stated reason |
   | `created` | date |

4. **A label taxonomy file** per variable (allowed values with definitions and edge-case rulings), versioned with it.
5. **A gold set per variable**, labelled by a human before any automatic pass and never shown to it: stratified like the diet gold set (by frequency band, by source era, plus trap names). With 3,288 names, a gold set of 250–300 names that includes all 34 high-frequency names and a random sample of the tail gives per-class precision/recall with usable intervals. A second annotator on a subset gives agreement.
6. **Row-weighted and name-weighted accuracy both reported**, because 30 names are half the rows.
7. **Row-level provenance at use time**: when the label is joined to rows, carry `<var>`, `<var>_method`, `<var>_version`. Any aggregate can then be split into "share resting on observed data", "on rules", "on a model", "on human labels", "unknown".
8. **A manifest** for every derived dataset shipped to the browser: input file hashes (`dishes.parquet` build date), annotation file versions, script commit, row counts in and out, counts dropped by each filter.
9. **Filters are annotations too.** The list of excluded generic items, the staple list, and any name-merging map should be files with reasons, not code constants. (The first-pass scripts here use a threshold, ≥ 1,000 rows, precisely because no such reviewed list exists yet.)

Variables that would need this treatment, with what exists:

| variable | needed for | exists | how it could be derived | how it could be validated |
|---|---|---|---|---|
| contains meat / fish | 4.1 | yes (pipeline) | — | gold set exists (vegetarian) |
| protein type of the dish | 4.1 | partial (rule ids in `diet_evidence`; crude name tagger in `eda/common.py`) | name rules + ingredient rules; LLM for the remainder | against ingredient-bearing rows; gold set |
| role: main / side / station / condiment / dessert / beverage | 4.1, 4.3, 4.4 | no | human for the top ~300 names, rules or LLM for the tail | gold set; second annotator |
| generic / station flag | everything | partial (`placeholder_like`, 21 names) | human list | review of the top 100 names by rows |
| cuisine | 4.2, 4.3 | no | LLM or human from name (+ ingredients where present) | gold set; expect a large `not_applicable` class |
| food group of an ingredient | 4.2, 4.4 | no | map 2,622 ingredient heads (203 cover 80%) | spot check; public food-group tables |
| canonical dish (merge name variants) | 4.2, 4.3 | no (`dish_key` only) | rule-based map, reviewed | the 74–121 merge groups are small enough to read in full |

## 7. Web-delivery facts

Script: `eda/08_web_sizes.py`. Sizes in KiB/MiB. "gz" = gzip level 9; "br" = brotli quality 11 (quality 9 for payloads over 8 MiB raw). All 218,473 rows unless stated.

**As the files exist**: `dishes.parquet` 3.6 MiB; `dishes.csv` 133 MiB.

**A. Full table, all 59 columns** (includes ingredient strings, evidence text, URLs)

| format | size |
|---|---|
| Parquet, zstd level 19 | 2.4 MiB |
| Arrow IPC, zstd | 20.1 MiB |
| Arrow IPC, uncompressed | 158.6 MiB |

**B. Slim row-level table**: date, hall, meal, dish name, source, 4 tag booleans, allergens, 2 inferred diet columns, basis, service validity, placeholder and provisional flags (16 columns, no free text)

| format | raw | gz | br |
|---|---|---|---|
| Parquet, zstd 19 | 473 KiB | — | — |
| Arrow IPC, dictionary-encoded strings, zstd | 566 KiB | — | — |
| Arrow IPC, dictionary-encoded strings, uncompressed | 3.1 MiB | — | — |
| CSV | 28.0 MiB | 1.5 MiB | 0.9 MiB |
| JSON, array of arrays | 34.1 MiB | 1.6 MiB | 0.9 MiB |
| JSON, array of objects | 78.6 MiB | 1.9 MiB | 1.0 MiB |

The JSON forms are small on the wire but 28–79 MiB to parse in the browser.

**C. Dish dictionary + occurrences** (each name stored once; each service is a list of dish ids)

| piece | raw | gz | br |
|---|---|---|---|
| dish dictionary JSON: 3,288 names × 10 attributes | 682 KiB | 77 KiB | 57 KiB |
| + one ingredient string per name where any exists (2,238 names) | 443 KiB | 96 KiB | 69 KiB |
| + photo URL per name (366 names, 344 distinct URLs; images not counted) | 49 KiB | 12 KiB | 11 KiB |
| occurrences JSON `{date: {hall: {meal: [ids]}}}`, 18,170 services | 829 KiB | 129 KiB | 102 KiB |
| occurrences as Parquet (date, hall, meal, dish id) | 182 KiB | — | — |
| occurrences as fixed 5-byte records | 1.0 MiB | 516 KiB | 258 KiB |

Dictionary + occurrences as JSON: about 1.5 MiB raw, **206 KiB gz, 159 KiB br**. This encoding attaches attributes to the name, which is exactly true for Stanfood rows and an approximation for official rows (where tags and ingredients can differ by date for one name).

**D. Typical pre-aggregations as JSON**

| aggregate | cells | raw | gz | br |
|---|---|---|---|---|
| month × hall × meal: rows, days, tag counts | 801 | 48 KiB | 10 KiB | 8 KiB |
| one record per service (date × hall × meal): source, validity, counts | 18,170 | 1.2 MiB | 103 KiB | 73 KiB |
| dish × month (all halls): rows | 25,532 | 939 KiB | 192 KiB | 114 KiB |
| dish × hall × term: rows | 35,381 | 1.7 MiB | 283 KiB | 174 KiB |

Facts for the architecture choice:

- Row-level data for the entire history is under 0.5 MiB as Parquet and about 0.2 MiB as dictionary + occurrences. Size does not force pre-aggregation.
- Growth: about 325 rows per day (2,300 per week) at current menu length, from the collector (5,197 items over 16 menu dates).
- Fine-grained aggregates (dish × hall × term) are as large as the row-level occurrence encoding.
- Photos are hot-linked third-party URLs; their byte sizes were not measured (no network access was used).
- If annotation and provenance columns (section 6.3) are shipped per name, they add to the dictionary, not to the rows.

## 8. Data problems not already listed in the data directory's README

Each has a query in `eda/10_data_problems.py` (P-numbers match), except P2 (`eda/11_collector_archive.py`). SQL below runs in DuckDB with `d` = `dishes.parquet`, `a` = `all_source_rows.parquet`.

**P1. Headline numbers in the root README are stale.** It says 218,162 rows, 1,526 dates, last date 2026-11-07. The file has 218,473 rows, 1,527 dates, last date 2026-11-08, 18,170 services, 3,288 names. `pipeline/README.md`'s generated section has the current numbers. `research/06` still quotes the older build.
```sql
select count(*), count(distinct date), max(date), count(distinct (date,hall,meal)), count(distinct dish_key) from d;
```

**P2. The table carries forecasts that have since been superseded, and is missing eight archived dates.** See the table in section 1.3. 2,031 own-collector rows are `provisional`; the day-of menus differ on every date from 11-02 on, most on 11-03 (132 of 358 table rows are not in the day-of menu; 7 services gone).
```sh
uv run eda/11_collector_archive.py
```

**P3. Stanfood diet tags stop for foodIds first seen from about 2025-01-25.** Section 3.2. The README describes "~40% of tags missing" without the cohort structure. Consequence in the kept table: True-vegetarian share of Stanfood rows is 70–72% in every term through Summer 2025, then 51.8%, 48.4%, 45.8%, 48.4%.
```sql
with fc as (select food_id, min(date) first_seen from a where source='stanfood' group by 1)
select (fc.first_seen < '2025-01-25') old_food_id, count(*) matched,
       sum(o.is_vegetarian::int) official_veg, sum((o.is_vegetarian and s.is_vegetarian is null)::int) missing
from a o join a s using (date,hall,meal,dish_key) join fc on fc.food_id = s.food_id
where o.source='neilmin' and s.source='stanfood' group by 1;
```

**P4. Stanfood attributes are one snapshot per foodId (taken 2026-11-01), applied to every past date.** 0 of 3,069 foodIds have more than one tag set, allergen set or photo. Allergens and tags on a 2024 Stanfood row are November-2026 values. The 5,816 entree.today rows "enriched" with Stanfood allergens inherit this.
```sql
select count(*), sum((nf>1)::int), sum((na>1)::int) from (
  select food_id, count(distinct diet_flags) nf, count(distinct allergens) na from a where source='stanfood' group by 1);
```

**P5. Stanfood Breakfast services filled with lunch/dinner dishes begin 2025-04-07; none before.** Section 3.3. 404 of 2,159 weekday Breakfast services since that date; the pipeline's rotation flag is on 37 of the 404 (its note covers 55 services of any meal, 773 rows in total). 186 of the 404 have `service_validity = 'ok'`.

**P6. Three listing-convention breaks** (2024-06-24, 2025-09-20, 2026-01-29). Section 2.9. Not mentioned in the README; they are the largest structural feature of the time series.

**P7. `placeholder_like` misses generic station rows.** The 34 names with ≥ 1,000 rows are 113,493 rows (51.9%); only 4 of them are flagged placeholder ("Assorted Allergy-Friendly Items", "Seasonal Fruit", "Chef's Choice Breakfast Special", "Chef's Choice Overnight Oats"). Unflagged examples: Performance Bar, Panini Station, Composed Salad, Soup of the Day, Burger Bar, Seasonal Vegetable Board, Craveable Grains, Flavor Forward Legumes, Grilled Vegan/Vegetarian. Three names supply 18,920 of the 43,095 not-vegetarian rows.
```sql
select dish_key, count(*) n, bool_or(placeholder_like) from d group by 1 having count(*) >= 1000 order by 2 desc;
```

**P8. EVGR does not really run to 2026-06-09.** Monthly EVGR rows: 382 in 2025-06 (last real menus 2025-06-21/22), 25 in 2025-09 (five Dinner services, 09-22 → 09-26), 16 in 2026-02 and 2 in 2026-03 (**18 one-item services**: a chia pudding or overnight oats alone), 18 on 2026-06-09. The 2026-06-09 rows are a Branner menu filed under EVGR ("Panini Station (Branner)", "Allergy Friendly Burger Bar", "Allergen-Friendly Pasta Station"), one copy under Breakfast and one under Lunch.
```sql
select date, meal, count(*), string_agg(dish, ' | ') from d where hall='EVGR' and date > '2025-06-22' group by all order by 1,2;
```

**P9. 189 one-dish services.** 113 at Arrillaga from entree.today (81 are "Assorted Allergy-Friendly Items" alone, the rest a single staple), 74 Stanfood services at EVGR (21), Casper (20), Branner (17), Ricker (10) and four other halls (6), typically "Mixed Berry Oats" or a chia pudding alone, or "Neighborhood BBQ" on opening days in 2024-09. A further 69 services have two dishes and 88 have three.
```sql
with s as (select date,hall,meal,source,count(*) n from d group by all) select hall, source, count(*) from s where n=1 group by all order by 3 desc;
```

**P10. One dish under several names.** 46 names end in `*NOT HALAL*` (467 rows, 2022-05-13 → 2025-08-21) and exist alongside the unsuffixed name; 24 names end in `(Branner)` (527 rows); `&` vs `and`, hyphens, diacritics ("Gyūdon Beef" / "Gyudon Beef") and plurals split others. 149 names would merge into 74 under a modest normalization (section 2.7).

**P11. Non-allergen codes in `allergens`.** Six maleeka_sql rows (Arrillaga, 2025-11-09 and 11-13) contain `GF`, `V`, `VGN`, `DF` or `EGO` as allergen codes.
```sql
select source, date, dish, allergens from d where regexp_matches(allergens, '(^|;)(GF|VGN|V|EGO|DF)(;|$)');
```

**P12. Columns that do not mean the same thing in every source.** `dish_order` is within-service in some sources, within-day in Stanfood (max 446), global in maleeka (max 2,150). `snapshot_time` has three string formats and is null on 89.5% of rows. `meal_raw` has no "Brunch" value anywhere, although the pipeline README says the original label is kept there. `description` is empty.
```sql
select source, min(dish_order), max(dish_order) from d group by 1;
select meal_raw, count(*) from d group by 1;
```

**P13. Photos are few, old and third-party-hosted.** 344 distinct URLs for 366 names. Share of Stanfood rows with a photo: 80.4% (2024), 64.8% (2025), 48.8% (2026). Fall 2026 official rows: none.

**P14. Summer halls differ every year** (section 2.3), so summer points in an all-hall series are not comparable with each other or with term-time points.

**P15. Forecast services can vanish on the day.** On 2026-11-03, seven services that had menus in the 11-01 and 11-02 captures were empty in the day-of capture (section 1.3). The collector records this correctly; the consequence is that `provisional` rows should not be treated as served.

**P16. The table mixes two meanings of an absent tag without a per-row marker other than `source`.** `diet_flags = ''` means "no tags" for official rows (about 20% of them) and "no tags or unknown" for Stanfood rows (35.4%). The boolean columns encode this correctly as null, but only when a consumer keeps nulls distinct from False.

Already documented upstream and confirmed here, so not repeated as problems: the entree.today date shift (888 rows carry the note), kevintran's missing vegetarian/vegan flags, the halal tag ending 2026-10-20, Casper phantom breakfasts and weekends, Brunch folded into Lunch, the absence of ingredients in the Stanfood period, and the gold-set metrics of the diet classifier.

## 9. Scripts

All in `eda/`. Each runs with `uv run eda/<script>.py [DATA_DIR]`; the data directory defaults to `$DINING_DATA_DIR`, then `~/stanford-dining-data-exploration`. They open the Parquet/CSV/JSON files read-only and never write into the data directory (`common.out_dir()` refuses). Only `06` and `12` write anything (a CSV and PNGs), to `eda/out/` or `$EDA_OUT_DIR`.

| script | covers |
|---|---|
| `common.py` | data-dir resolution, DuckDB views (`d`, `a`, `cov`), the `term()` macro, the crude name-only protein tagger |
| `01_data_dictionary.py` | section 1.1–1.2: per-column type, null rate, cardinality, top values; file list |
| `02_coverage.py` | sections 2.1–2.6: by source, hall, year, term; meals per hall-day; overlap and dedupe; service validity |
| `03_completeness.py` | section 2.8: field presence by term, source, hall; classifier basis by term |
| `04_stanfood.py` | section 3: share, tag cliff, confusion against official scrapes, misplacement by period/hall/meal, breakfast check |
| `05_dish_identity.py` | sections 2.7 and 6.1: name normalization, recipe ids, long tail, ingredient vocabulary |
| `06_meat_first_pass.py` | section 4.1 and figure 2 |
| `07_diversity_first_pass.py` | section 4.3 (`--from/--to` for another window) |
| `08_web_sizes.py` | section 7 (serializes in memory and into a temp dir that is removed) |
| `09_other_families.py` | section 5: periodicity, hall similarity, novelty, allergens, weekday/meal |
| `10_data_problems.py` | section 8, P1 and P3–P14 |
| `11_collector_archive.py` | section 1.3 and P2, P15 |
| `12_figures.py` | figures 1 and 3 |

Figures were written with `EDA_OUT_DIR=docs/research/eda-figures`.

## Appendix: claims from the data directory's documentation that were spot-checked

| claim | result |
|---|---|
| 218,473 rows, 1,527 dates, 18,170 services, 3,288 names (pipeline README) | confirmed |
| 218,162 rows, 1,526 dates (root README, research/06) | stale (P1) |
| Kept rows per source (pipeline README table) | confirmed for all 8 sources |
| ~90% of Stanfood rows match official exactly on reference services | confirmed: 22,475 of 24,855 = 90.4% |
| ~9% at wrong meal/hall/day | confirmed on average (9.6%); concentrated as in section 3.3 |
| Stanfood present tags reliable | confirmed: 3 of 6,413 vegetarian tags on old foodIds disagree with NeilMin |
| Stanfood omits ~37–39% of official vegetarian/vegan tags | confirmed as an average (36.6% vegetarian); it is 0.7% vs 99.7% by foodId cohort |
| Stanfood allergens 100% present, exact agreement 93.7% | confirmed: 14,024 of 14,962 matched NeilMin rows = 93.7% |
| 5,816 entree rows enriched with Stanfood allergens | confirmed |
| `placeholder_like` on 7.3% of rows; 81 all-placeholder services | confirmed (16,001 rows; 81 services) |
| Diet classifier unknown share 11.5% / 13.3% | confirmed (25,166 and 29,074 rows) |
| Gold set: "no" precision 1.00 on 105 dishes (vegetarian) | confirmed from `validation/diet_gold_predictions.csv` |
| EVGR ends 2026-06-09 | literally true, misleading (P8) |
| Arrillaga near-continuous 2022-05 → now | true through 2025-06; summers 2025 and 2026 have 7 and 13 dates |
| Own collector vs NeilMin identical item ids | not re-checked |
| NeilMin history: 2,464 planned-then-removed entries | not re-checked |
