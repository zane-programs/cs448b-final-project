# Data pipeline spec

_EDA lane, 2026-11-10. For a builder agent. Background and evidence: `docs/research/03-eda.md` (cited as "EDA §n"). Nothing here is built yet._

The pipeline turns the raw mirrors and the collector archive into (a) a small set of unified tables on disk and (b) the browser's JSON files. It replaces the old pipeline in `~/stanford-dining-data-exploration/pipeline/` (3,450 lines of Python: one 1,100-line build script, a 990-line classifier). It is written fresh. The old code is a reference for source formats and nothing is copied from it without a reason given in §5.

**Three decisions are the owner's and are marked ⚑.** Each has a default the builder uses if no answer arrives.

Numbers marked "measured" were computed today from the old pipeline's `all_source_rows.parquet` by applying the rules of this spec, so they are the builder's expected values, not guesses.

## 1. Principles

1. **Readable first.** Six stages, each one file a grader can read top to bottom, each writing a named table that can be opened in DuckDB. No classes, no registry, no decorators, no framework, no orchestration tool.
2. **Read-only inputs.** `DINING_DATA_DIR` (default `~/stanford-dining-data-exploration`) is opened in place and never written. No network. The collector and the old pipeline are never run.
3. **Deterministic.** Same input files + same repo state → byte-identical `public/data/`. No timestamps, no wall-clock logic, no random numbers, every written table has a total `ORDER BY`.
4. **Every correction and every exclusion is a named rule** in a CSV with a reason (§3.3), and leaves a mark on the rows it touches.
5. **Observed values are never overwritten by inferred ones.** Each column has one provenance class (§4.1).
6. **Fail loudly.** An unknown hall label, an unknown tag token, an unreadable input file, a column missing from the schema: the build stops with a message. The old pipeline skipped silently.

## 2. Shape

### 2.1 Layout

```
pyproject.toml  uv.lock        one Python environment for pipeline/ and eda/ (duckdb, pyarrow, pytest; pandas, matplotlib, numpy, brotli for eda/)
pipeline/
  build.py                     entry point: runs the six stages in order
  common.py                    paths, read-only guard, DuckDB connection + views, name normalizers, term(), writers
  ingest/                      stage 1, one adapter per source
    stanfood.py  entree_today.py  neilmin.py  collector.py
  reconcile.py                 stage 2
  services.py                  stage 3
  dishes.py                    stage 4
  annotations.py               stage 5
  export.py                    stage 6
  tables/*.sql                 one file per browser table (§7.1)
  reference/                   curated CSV inputs, every row has a reason (§3.3)
    schema.csv  sources.csv  halls.csv  known_defects.csv  hall_schedule.csv  listing_eras.csv
  checks/
    compare_to_old.py          regression report against the old dishes.parquet (§8.1)
    stanfood_agreement.py      Stanfood vs official scrapes (§5, replaces validate_stanfood.py)
  tests/                       pytest + fixtures (§8.2)
annotations/                   versioned annotation tables and gold sets (§6); scaffold only
build/                         intermediate tables; git-ignored
public/data/                   browser files + catalog.json; committed
eda/                           analysis scripts; same environment, same connection helper (§10)
```

`pipeline/` is the directory `docs/architecture.md` currently calls `data/` (§7.4 lists the edits that document needs).

### 2.2 Stages

| # | file | reads | writes (`build/`) | language |
|---|---|---|---|---|
| 1 | `ingest/<source>.py` | raw files of one source | `1_source_rows/<source>.parquet`, `1_inputs.json`; collector also `1_collector_slots.parquet` | Python |
| 2 | `reconcile.py` | all `1_source_rows`, `sources.csv`, `known_defects.csv` | `2_offerings.parquet`, `2_source_coverage.parquet` | SQL |
| 3 | `services.py` | `2_offerings`, `1_source_rows`, `hall_schedule.csv`, `listing_eras.csv` | `3_services.parquet` | SQL |
| 4 | `dishes.py` | `2_offerings`, `3_services`, `1_source_rows` | `4_dishes.parquet`, `4_dish_presence.parquet` | SQL + one Python name function |
| 5 | `annotations.py` | `annotations/`, `4_dishes` | `5_annotations.parquet`, `5_annotation_eval.json` | Python |
| 6 | `export.py` | everything above through the views of §4.7, `tables/*.sql` | `public/data/*.json`, `public/data/catalog.json` | SQL per table + Python writer |

- **Python where the work is parsing or text**: reading JSON/CSV into rows, Unicode name normalization, hashing files, writing JSON. Adapters build a list of dicts and write it with `pyarrow` under an explicit schema. No pandas in `pipeline/`.
- **SQL (DuckDB) where the work is relational**: choosing a source per service, counting, joining to reference CSVs, flags, shares, every exported table. Stages 2–4 are a Python file holding a short ordered list of commented SQL statements, each creating one named table; nothing else.
- Every stage file has `run()` and `if __name__ == "__main__": run()`. `uv run pipeline/reconcile.py` re-runs one stage from the files on disk.
- `uv run pipeline/build.py` runs all six. `--from N` starts at stage N. `--check` runs stage 6 in memory and exits non-zero if `public/data/` differs (needs the raw data, so it is a local command, not a CI step).
- After each stage, `common.check_schema(table)` compares the written file with `reference/schema.csv` (column names, order, types) and fails on any difference. `schema.csv` (`table,column,type,provenance,description`) is transcribed from §4 and is the single place column metadata lives; stage 6 reads provenance and descriptions from it.
- Target: full build under two minutes on a laptop.

### 2.3 Determinism rules

- File lists are sorted. The list of collector files is taken once at the start of stage 1 (the collector writes hourly).
- A raw file that fails to parse stops the build (re-run it; do not skip).
- `1_inputs.json` lists every file an adapter opened: relative path, bytes, SHA-256. `inputs_sha256` is the SHA-256 of those lines sorted.
- JSON output: UTF-8, `ensure_ascii=False`, separators `(",", ":")`, keys in column order, one trailing newline. Floats must be `round()`ed in the table's SQL.
- DuckDB and pyarrow versions are pinned by `uv.lock`.

## 3. Inputs

### 3.1 Sources ⚑ (owner's choice 1)

**Recommendation: four adapters.** Everything else is used as a validation reference or not at all.

| source | adapter | path under `DINING_DATA_DIR` | contributes | why |
|---|---|---|---|---|
| `collector` | yes, priority 1 | `data/menus/*.json` | all halls from 2026-11-01, growing daily: names, recipe codes, ingredients, allergens, explicit tags | first-party, the only source that continues |
| `neilmin` | yes, priority 2 | `external-datasets/NeilMin__better-stanford-dining-menu/repo/data/menus/archive/` | 8 halls, 47 dates 2026-09-15 → 10-31, same fields | the only full-detail official data before the collector; plain dated JSON |
| `entree_today` | yes, priority 3 | `external-datasets/entree.today/FoodsFinal.csv` | Arrillaga 2022-05-11 → 2024-12-12: names, ingredients, 3 explicit tags | the only data before 2024-03-27 |
| `stanfood` | yes, priority 4 | `external-datasets/stanfood/raw/*.json` | 9 halls 2024-03-27 → 2026-11-01: names, allergens, positive-only tags, photos | 77.6% of the old table; the only source for most of 2024-12 → 2026-09 |
| flammingfrost, kevintran, maleeka, deanbarrow | **no** | — | 43 dates in 2025–26, 8,095 rows (3.7%) of the old table | Each makes the series switch source for 1–3 weeks inside the Stanfood period (EDA §2.6). kevintran needs a hall-expansion step and has no vegetarian/vegan flags; maleeka is a SQL dump with malformed rows and junk allergen codes. They stay useful as **validation references**, read from the old `data/unified/all_source_rows.parquet` by `checks/stanfood_agreement.py` |
| matmat202, mayahg | no | — | nothing unique (subset of NeilMin; subset of entree) | need git-history mining |
| hours-history | no adapter | `external-datasets/hours-history/` | hall schedule | replaced by the curated `hall_schedule.csv` (§4.4), which cites it |
| nutrition snapshot, OSF, R&DE PDFs | no | — | — | not menus (EDA §5) |

Cost of the recommendation, measured: 605 of the old table's 218,473 rows (0.3%) have no Stanfood counterpart and disappear, including 16 services no other source has; ingredient lists for 43 dates in 2025 are not in the unified table. Benefit: three fewer parsers, and halls other than Arrillaga have one source from 2024-03-27 to 2026-09-14.

If the owner wants a short scrape included, it is one more file in `ingest/` at priority 2.5 following §3.2's schema; FlammingFrost is the clean one (13 dates, plain JSON). For kevintran, `is_vegetarian` and `is_vegan` must be NULL (they are False on every row at source).

⚑ **Owner's choice 2: Arrillaga, 2024-03-27 → 2024-12-12, has both entree.today and Stanfood.** Default: entree.today wins (official-derived, has ingredients and explicit tags; lists 15% fewer items because it skips items without an ingredient list). The alternative is one edit to `sources.csv` (swap priorities 3 and 4): Arrillaga then matches the other halls' source from 2024-03-27 and loses ingredients for those 8 months.

### 3.2 Common row schema (stage 1 output, identical for every adapter)

One row = one dish listed in one service by one source, after format normalization and the *corrections* of §3.3. No rows are removed for quality here; selection happens in stage 2.

| column | type | meaning |
|---|---|---|
| `source` | VARCHAR | adapter name |
| `source_file` | VARCHAR | path of the raw file, relative to `DINING_DATA_DIR` |
| `date` | DATE | service date (after correction) |
| `hall` | VARCHAR | canonical hall, via exact lookup in `halls.csv`; unknown label = build failure |
| `meal` | VARCHAR | `Breakfast` / `Lunch` / `Dinner`. A source's "Brunch" maps to `Lunch` |
| `hall_label_raw`, `meal_label_raw` | VARCHAR | the source's own labels |
| `position` | INTEGER | 1-based rank of the dish within its service, in source order |
| `dish_name` | VARCHAR | name as published, trimmed |
| `dish_key` | VARCHAR | `common.dish_key(dish_name)` (§4.2) |
| `ingredients` | VARCHAR | ingredient string, whitespace collapsed; NULL if the source has none for this row |
| `allergens` | VARCHAR[] | sorted codes. `[]` = source declares none. NULL = source has no allergen field |
| `trace_allergens` | VARCHAR[] | "made on shared equipment with"; NULL if no such field |
| `is_vegetarian`, `is_vegan`, `is_gluten_free`, `is_halal` | BOOLEAN | True / False / NULL as the source can express it. `is_vegetarian` is True when the source tags vegetarian **or** vegan (R&DE tags vegan dishes only "vegan") |
| `recipe_code` | VARCHAR | R&DE item code; NULL if none |
| `stanfood_food_id`, `photo_url` | VARCHAR | Stanfood only |
| `captured_on` | DATE | date the content was captured, if known |
| `adjustments` | VARCHAR[] | ids from `known_defects.csv` applied to this row; `[]` if none |

Allowed tokens live in `common.py`: `ALLERGEN_CODES = {COCONUT, EGG, FISH, MILK, PEANUTS, SESAME, SHELLFISH, SOY, TREENUTS, WHEAT}` (`TREENUT`/`NUTS` → `TREENUTS`, `PEANUT` → `PEANUTS`), `DIET_TAGS = {vegetarian, vegan, gluten-free, halal}`, `IGNORED_TOKENS = {kosher, TRACEALLERGENS, ""}`. Any other token stops the build so that a new code is noticed and added on purpose.

Per-adapter rules:

**`stanfood`** — `raw/YYYY-MM-DD.json` = `{"status", "value": {"rows": [[foodId, hall, meal], …], "foods": {foodId: {name, allergens[], photo}}}}`.
- Date from the file name. Empty days produce no rows.
- `foods[id].allergens` mixes two things: upper-case tokens are allergen codes, the rest are diet tags. Split them.
- A diet tag that is present → True. A tag that is absent → **NULL, never False**.
- `allergens` is always a list (possibly empty), never NULL.
- Rows whose `foodId` is missing from `foods` are counted and dropped; exact duplicate `[foodId, hall, meal]` rows keep the first (`stanfood_duplicate_rows`, about 5.5k).
- Hall label `florence moore (conferences only)` → `Florence Moore` (`stanfood_flomo_conference`, 233 rows 2025-07-04 → 07-17).
- `captured_on` = `sources.csv.attributes_snapshot_date` = 2026-11-01 for every row. Every attribute of a Stanfood food is the single value the app held on that day, applied to all past dates (EDA P4).

**`entree_today`** — CSV, header `Ingredient,Dish,Meal,Date,Index,Vegetarian,Vegan,Gluten-Free`, one line per ingredient, dates `YYYY-MM-DD`, meals lower-case, hall is always Arrillaga, file not sorted.
- One row per `(Date, Meal, Dish, Index)`; ingredients joined with `", "` in file order.
- If a dish's ingredient list is the same sequence repeated 2–4 times, keep one copy (`entree_repeated_ingredients`, 340 dish-services). No ingredient text → NULL.
- `is_vegetarian` = Vegetarian or Vegan; `is_vegan`, `is_gluten_free` explicit True/False; `is_halal` NULL; `allergens`, `trace_allergens` NULL.
- **Date correction `entree_date_minus_1`**: a line whose `Date` ≥ 2024-11-04 gets `date − 1 day` (the file is one day late from the day after the 2024 DST change; evidence in the data directory's `research/06` §6.2). 888 rows. After the shift, where two rows share `(date, meal, dish_key)`, keep the one with the earlier original date. Last date becomes 2024-12-12.
- `entree_index_collision`: in a `(date, meal)` where two different dishes share one `Index` (two menu versions merged; 7 services), mark every row of that service.
- `position` = dense rank of `Index` within the service. `captured_on` NULL.

**`neilmin`** — `archive/YYYY/MM/YYYY-MM-DD.json` = `{date, scraped_at, halls: {hallkey: {Meal: [{name, ingredients, allergens[], trace_allergens[], tags[], order, recipe_id?}]}}}`. 47 files.
- Read `archive/` only. `live/` holds forecasts and is ignored; no git history is read.
- Tags are explicit: listed → True, not listed → False.
- `captured_on` = date part of `scraped_at`. `position` from `order`. `recipe_code` = `recipe_id` when present.

**`collector`** — `data/menus/YYYY-MM-DD.json` = `{date, halls: {HallKey: {name, meals: {Slot: {status, latest_capture, n_distinct_versions, captures[], items[]}}}}}`; slots are Breakfast, Brunch, Lunch, Dinner.
- Every hall × slot → one row of `1_collector_slots.parquet`: `date, hall, slot, status, n_items, n_captures, n_distinct_versions, first_capture, latest_capture, is_forecast (latest_capture < date), had_menu_earlier (latest is empty but an earlier capture had ≥ 2 items)`.
- `status == "ok"` → one source row per item: `diet{}` booleans are explicit True/False; `recipe_code` = `item_id`; `captured_on` = `latest_capture`.
- An item named exactly "Dining Hall Closed" is not a dish: no source row; the slot's status becomes `closed_notice`.
- Forecast rows (`captured_on < date`) are written to `1_source_rows` like any other and removed in stage 2.

**Shared rule `halal_not_emitted`** (neilmin, collector): if a source has ≥ 20 rows on a date and none has `is_halal` True, set `is_halal` NULL on that source-date. R&DE stopped emitting the halal icon on 2026-10-20.

### 3.3 `reference/known_defects.csv`

Columns: `id, source, applies_to, action, stage, rule, evidence, expected`. `action` ∈ `correct` (value changed, id added to `adjustments`), `exclude` (row kept in `1_source_rows`, left out of the unified table, recorded in `2_source_coverage`), `flag` (a column of §4 carries it). The builder transcribes this table; ids are stable.

| id | source | action | rule | expected (measured) |
|---|---|---|---|---|
| `entree_date_minus_1` | entree_today | correct | §3.2 | 888 rows |
| `entree_repeated_ingredients` | entree_today | correct | §3.2 | 340 dish-services |
| `entree_index_collision` | entree_today | flag (`adjustments`) | §3.2 | 7 services |
| `stanfood_duplicate_rows` | stanfood | correct | §3.2 | ≈5.5k raw rows |
| `stanfood_flomo_conference` | stanfood | correct | §3.2 | 233 rows |
| `stanfood_snapshot_attributes` | stanfood | flag (`attributes_as_of`) | every Stanfood row | all |
| `stanfood_tag_cliff` | stanfood | flag (`diet_tag_coverage`) | foodId first seen ≥ 2025-01-25 carries no diet tags (EDA §3.2) | 1,724 of 3,069 foodIds |
| `stanfood_meal_labels` | stanfood | flag (`meal_label_suspect`) | §4.4 | ≈490 hall-days, none on a weekday before 2025-04-07 |
| `stanfood_evgr_artifacts` | stanfood | exclude | hall = EVGR and date ≥ 2026-02-01: 18 one-item services and a Branner menu filed under EVGR (EDA P8) | 36 rows, 20 services |
| `halal_not_emitted` | neilmin, collector | correct | §3.2 | every date ≥ 2026-10-20 |
| `collector_forecast` | collector, neilmin | exclude | `captured_on < date` | all archive dates after the last same-day capture |
| `collector_closed_notice` | collector | correct | §3.2 | 1 slot so far |
| `fragment_service` | any | flag (`is_fragment`) | service with ≤ 3 dishes | 319 services |
| `unscheduled_service` | any | flag (`schedule_status`) | §4.4 | Branner breakfasts and weekends, Casper breakfasts and weekends from 2025-09, EVGR lunches from 2025-09-15 and weekends |

Defects of the old table that the new design removes rather than handles: enriched allergens copied from Stanfood into entree rows; forecast rows presented as menus; `dish_order` with three meanings; `snapshot_time` in three string formats; `meal_raw` that never said Brunch; junk allergen codes from maleeka; `date` stored as text.

### 3.4 Other reference files

- `sources.csv`: `source, priority, kind (first_party | official_scrape | official_derived | third_party), path, reports_false_tags, attributes_snapshot_date, attribution`. Stanfood's attribution string is required and is copied into the catalog.
- `halls.csv`: `hall, sort_order, aliases` (pipe-separated, matched exactly after lower-casing). Halls: Arrillaga, Branner, EVGR, Florence Moore, Gerhard Casper, Lakeside, Ricker, Stern, Wilbur. Aliases needed today: `arrillaga`; `branner`; `evgr`; `flomo`, `florencemoore`, `florence moore (conferences only)`; `casper`, `gerhardcasper`; `lakeside`; `ricker`; `stern`; `wilbur`.

## 4. Unified schema

Five tables. Keys are plain columns; there are no surrogate ids. `date` is a DATE everywhere.

### 4.1 Provenance classes

Same four as `docs/architecture.md` §7.3. Every column of every table has exactly one, recorded in `schema.csv`.

| class | meaning here |
|---|---|
| `observed` | published by a source; at most format-normalized or corrected by a `correct` defect |
| `derived` | computed from observed values by a counting or lookup rule with no judgment |
| `inferred` | output of a heuristic about meaning (a name pattern, a similarity rule) or of a model |
| `annotated` | a human decision: a curated reference row, a hand label |

A column built from several inputs takes the weakest (`observed` < `derived` < `inferred`, `annotated`).

### 4.2 Dish identity

- **`dish_key`**: `NFKC(name)`, then `“ ” → "` and `’ → '`, whitespace collapsed, trimmed, lower-cased. This is the old pipeline's key, kept unchanged so that the regression join is exact. It means "the same published name". It is the identity across days, halls and sources.
- **`dish_base_key`**: a looser key for grouping variants. Start from `dish_key`; remove `*…*` segments; remove a parenthetical that starts with a hall alias or `not halal`; strip accents (NFKD); `&` → ` and `; every non-alphanumeric run → one space; remove the words `not halal`, `non halal`, `halal`; collapse spaces. This is function `n2` in `eda/05_dish_identity.py`; move it to `common.py`. Measured on the old table: 3,288 keys → 3,213 base keys.
- **`name_marker`**: `not_halal` if the name carried a NOT HALAL marker, `hall_variant` if it carried a `(Hall)` suffix, else NULL. The marker is information ("(Branner)" items are the allergen-free variants), which is why `dish_key` keeps it.
- **`recipe_code`** is kept per offering where a source has it (from 2026-09-15). It is not the identity: nothing before that date has one, and within Fall 2026 it maps one-to-one to names for 1,255 of 1,261 codes.
- One name can hide several recipes, and one dish can have several names. Reviewed merges or splits, if the owner wants them, are an annotation variable keyed by `dish_key` (§6), never a change to `dish_key`.

### 4.3 `2_offerings.parquet` — the unified table

One row per dish name per service. Key `(date, hall, meal, dish_key)`. Sorted by date, hall `sort_order`, meal (Breakfast, Lunch, Dinner), position.

| column | type | class | meaning |
|---|---|---|---|
| `date`, `hall`, `meal` | DATE, VARCHAR, VARCHAR | observed | the service |
| `dish_key` | VARCHAR | derived | §4.2 |
| `dish_name` | VARCHAR | observed | as published by the kept source |
| `position` | INTEGER | derived | rank within the service in the kept source's order |
| `source` | VARCHAR | derived | which source this service's menu came from |
| `ingredients` | VARCHAR | observed | NULL unless the kept source lists them |
| `allergens`, `trace_allergens` | VARCHAR[] | observed | §3.2 semantics |
| `is_vegetarian`, `is_vegan`, `is_gluten_free`, `is_halal` | BOOLEAN | observed | §3.2 semantics |
| `diet_tag_coverage` | VARCHAR | derived | how to read a non-True tag on this row. `explicit`: the source states False. `positive_only`: Stanfood row whose foodId was first seen before 2025-01-25; a missing tag is very likely False (99% of official vegetarian/vegan tags present). `none`: Stanfood row with a later foodId; a missing tag means unknown |
| `attributes_as_of` | DATE | derived | `captured_on` if known, else `date`. For Stanfood rows it is 2026-11-01: tags, allergens and photo are that day's values, not the service date's |
| `recipe_code` | VARCHAR | observed | |
| `adjustments` | VARCHAR[] | derived | defect ids applied |

Stage 2 rules, in this order:

1. Union all `1_source_rows`.
2. Remove rows matched by an `exclude` defect.
3. Within one source and service, if a `dish_key` repeats keep the lowest `position`.
4. For each `(date, hall, meal)`, keep **every row of the one source with the lowest priority number** and none from the others. No field of one source is copied into another's row.
5. Compute `diet_tag_coverage` (Stanfood foodId first-seen date = minimum date of that foodId over all Stanfood source rows) and `attributes_as_of`; recompute `position` as a dense rank.

`2_source_coverage.parquet`: one row per `(date, hall, meal, source)`: `n_rows`, `outcome` ∈ `selected` / `lower_priority` / `forecast` / `excluded_defect`, `defect_id`. This replaces the old `coverage.csv` and `also_in_sources`.

Expected with the four recommended sources, for dates ≤ 2026-11-01 (measured): 215,874 offerings, 17,982 services, 1,520 dates, 3,270 dish keys; by source: stanfood 177,471 rows / 14,380 services, entree_today 21,959 / 2,571, neilmin 16,141 / 1,012, collector 303 / 19. Later collector dates add about 325 rows per day.

### 4.4 `3_services.parquet`

One row per `(date, hall, meal)` in `2_offerings`. All service-level facts and flags live here, once.

| column | type | class | meaning |
|---|---|---|---|
| `date`, `hall`, `meal` | | observed | key |
| `source` | VARCHAR | derived | kept source |
| `other_sources` | VARCHAR[] | derived | sources with outcome `lower_priority` for this service |
| `n_offerings`, `n_placeholders` | INTEGER | derived / inferred | counts (`n_placeholders` uses `is_placeholder`, §4.5) |
| `weekday`, `is_weekend` | VARCHAR, BOOLEAN | derived | |
| `term`, `term_start` | VARCHAR, DATE | derived | `common.term()`: `'2025 Fall'` etc. Winter Jan 1–Mar 25, Spring Mar 26–Jun 15, Summer Jun 16–Sep 14, Fall Sep 15–Dec 31. These are fixed approximations of the academic calendar, the same ones the EDA used |
| `listing_era` | VARCHAR | annotated | `E0`…`E3` from `listing_eras.csv` by date |
| `schedule_status` | VARCHAR | annotated | `scheduled` / `unscheduled` / `weekend_breakfast`, from `hall_schedule.csv` |
| `meal_label_suspect` | BOOLEAN | inferred | Stanfood hall-day whose meal labels look wrong; False for other sources |
| `is_fragment` | BOOLEAN | derived | `n_offerings <= 3` |
| `in_default_scope` | BOOLEAN | annotated | `schedule_status <> 'unscheduled' AND NOT is_fragment`. One shared default filter for EDA and exports; a table that uses a different filter says so in its header |

**`listing_eras.csv`** (`era, start, end, change, evidence`). These are the dates on which the official site began listing generic station items, which changes menu length and every share (EDA §2.9).

| era | from | to | what the site started listing |
|---|---|---|---|
| E0 | (start) | 2024-06-23 | baseline |
| E1 | 2024-06-24 | 2025-09-19 | Panini Station; pasta staples daily |
| E2 | 2025-09-20 | 2026-01-28 | Composed Salad, Soup of the Day, Seasonal Vegetable Board, Grilled Chicken, Burger Bar, Grilled Vegan Option, Handmade Pizza |
| E3 | 2026-01-29 | (open) | Craveable Grains, Flavor Forward Legumes |

**`hall_schedule.csv`** (`rule_id, hall, valid_from, valid_to, day_type, meal, evidence`), 39 rows, one per hall × day type × meal that the hall's published hours include:

| halls | day type | meals | valid |
|---|---|---|---|
| Arrillaga, Florence Moore, Lakeside, Ricker, Stern, Wilbur | weekday | Breakfast, Lunch, Dinner | always |
| same six | weekend | Lunch (brunch), Dinner | always |
| Branner | weekday | Lunch, Dinner | always |
| EVGR | weekday | Dinner | always |
| EVGR | weekday | Lunch | until 2025-09-14 |
| Gerhard Casper | weekday | Lunch, Dinner | always |
| Gerhard Casper | weekday | Breakfast | until 2025-08-31 |
| Gerhard Casper | weekend | Lunch, Dinner | until 2025-08-31 |

Evidence column: the data directory's `research/08-hours-history.md` and, for the Casper rows, the owner's report of 2026-11-01 (the old `hours_overrides.csv`).

`schedule_status`: `scheduled` if a row matches hall, meal, day type and date. Otherwise `weekend_breakfast` if the meal is Breakfast on a weekend and the hall has a weekend Lunch row valid that date (brunch may be filed under Breakfast; not verifiable). Otherwise `unscheduled`. The schedule is the weekly pattern only; it does not know breaks or summer closures, and the column does not claim a hall was open.

Measured against the old `service_validity` on its 18,170 services: all 509 `hall_closed_per_hours` → `unscheduled`; 238 of 243 `outside_published_hours` → `unscheduled` (the other 5 are opening-day breakfasts on 2026-09-15); 14,555 of 14,582 `ok` → `scheduled` and 27 → `weekend_breakfast` (summer 2024); all 1,272 `weekend_breakfast_likely_brunch` → `weekend_breakfast`; the 1,564 `unknown_no_hours_for_period` services get a definite value (1,449 / 106 / 9).

**`meal_label_suspect`** (replaces the old staple-word heuristic, which found 37 of 404 cases):
1. Meal profile: over source rows of `entree_today`, `neilmin` and non-forecast `collector`, for each `dish_key` with ≥ 5 rows, `p_breakfast` = share listed at Breakfast. `breakfast_only` if ≥ 0.9, `never_breakfast` if ≤ 0.1.
2. For each Stanfood `(date, hall)` that has a Breakfast service in the Stanfood source rows: count its `never_breakfast` dishes (`n_nb`) and `breakfast_only` dishes (`n_bf`).
3. The hall-day is suspect if `n_nb >= 3 AND n_nb > n_bf`. Every Stanfood-sourced service of that hall-day gets `meal_label_suspect = True` (on a rotated day all three labels are wrong).

Measured: 979 profiled names; 490 suspect hall-days (403 on weekdays, the first on 2025-04-07; 87 on weekends); 1,285 services and 18,246 offerings flagged. These move slightly as collector dates add names to the profile. The thresholds 5 / 0.9 / 0.1 / 3 are constants in `services.py`.

### 4.5 `4_dishes.parquet`

One row per `dish_key` in `2_offerings`.

| column | type | class | meaning |
|---|---|---|---|
| `dish_key` | VARCHAR | derived | key |
| `dish_name` | VARCHAR | observed | most frequent published spelling; ties → smallest in sort order |
| `dish_base_key`, `name_marker` | VARCHAR | derived | §4.2 |
| `n_offerings`, `n_dates`, `n_halls` | INTEGER | derived | |
| `first_date`, `last_date` | DATE | derived | left-censored at 2022-05-11 (Arrillaga) and 2024-03-27 (other halls) |
| `sources` | VARCHAR[] | derived | kept sources it appears under |
| `seen_in_official` | BOOLEAN | derived | appears in any source row of entree_today, neilmin or collector (kept or not) |
| `has_ingredients` | BOOLEAN | derived | any source row of this name has an ingredient string |
| `recipe_codes` | VARCHAR[] | observed | distinct codes seen with this name |
| `stanfood_first_seen` | DATE | derived | first date of its Stanfood foodId(s) |
| `photo_url` | VARCHAR | observed | Stanfood photo, if any. Hosted by Stanfood; 344 images exist |
| `is_placeholder` | BOOLEAN | inferred | `dish_name` matches the pattern below (the old pipeline's, unchanged). Measured: 21 names, 15,805 offerings |
| `ever_always_on` | BOOLEAN | derived | True in at least one cell of `4_dish_presence` |

```python
PLACEHOLDER = r"(?i)^\s*(?:chef'?s'?\s+choice|assorted\b|seasonal fruit\b|allergy[- ]friendly items|please refer|to be announced|tba\b|menu coming soon)"
```

### 4.6 `4_dish_presence.parquet` — always-on items

The representation of station items and staples. It is a count, not a curated list, and it is specific to hall, term and meal, so it follows the listing changes by itself.

One row per `(dish_key, hall, term, meal)` that occurs: `n_services_listed`, `n_services` (services of that hall, term and meal in `3_services`), `share`, `is_always_on` = `n_services >= 20 AND share >= 0.5`. All `derived`.

Measured on dates ≤ 2026-11-02: 1,490 always-on cells over 55 names, covering 41.8% of offerings (about 22% of offerings per term in 2022–23, 48–55% from Fall 2025). The names are the expected ones (Seasonal Steamed Vegetables, Performance Bar, Penne Pasta (Gluten-Free), Panini Station, Composed Salad, Scrambled Eggs, Steel Cut Oatmeal …). 38.9% of the old classifier's not-vegetarian rows are always-on.

An analysis accounts for the listing changes by (a) splitting or labelling by `listing_era`, and (b) computing with and without `is_always_on` rows. Both columns are on the `menu` view. A human-reviewed "station / dish / condiment" label, if wanted, is an annotation variable (§6).

### 4.7 Views (`common.connect()`)

In-memory DuckDB with read-only views over `build/`: `source_rows` (union of stage 1), `offerings`, `source_coverage`, `services`, `dishes`, `dish_presence`, `collector_slots`, `annotations`, and

**`menu`** = `offerings` ⋈ `services` (date, hall, meal) ⋈ `dishes` (dish_key) ⟕ `dish_presence` (dish_key, hall, term, meal): every offering column, plus `weekday, is_weekend, term, term_start, listing_era, schedule_status, meal_label_suspect, is_fragment, in_default_scope`, plus `dish_base_key, name_marker, is_placeholder, seen_in_official`, plus `is_always_on` (False when no presence row), plus `<variable>` and `<variable>_method` for each active annotation variable (§6). Exports and EDA scripts query `menu`.

### 4.8 Dropped from the old 59 columns

`description` (empty), `is_kosher` (6 True rows), `diet_flags` (duplicate of the booleans), `has_allergen_data` (= `allergens IS NOT NULL`), `meal_raw`/`hall_raw` (kept in `source_rows` only), `dish_order` (→ `position`), `item_id_kind`, `provisional` (forecasts are not in the table), `quality_note` (→ `adjustments` + flags), `source_priority`, `source_detail`, `also_in_sources`, `snapshot_time`, `source_ref` (→ `source_file` in `source_rows`), `weekday` on rows (→ services), `food_id` (→ `source_rows`), `enriched_from`, `official_match`, `official_reference_day`, `service_validity`, `validity_source`, `placeholder_like`, `service_placeholder_share`, and all 20 classifier, name-model and drift columns (§5).

## 5. The old pipeline, item by item

| old item | verdict | reason |
|---|---|---|
| Adapter registry, pandas `normalize()` | **rewritten** | four plain modules writing one explicit schema |
| Fuzzy hall matching (substring search) | **rewritten** | exact alias table; an unknown label fails |
| Whole-service choice by source priority | **kept** (rule), rewritten in SQL | simple and explainable; no dish-level merging |
| Allergen/halal enrichment of entree rows from Stanfood | **dropped** | copies a November-2026 snapshot into official rows (EDA P4); breaks "one source per service" |
| `provisional` rows in the table | **dropped** | forecasts differ from served menus on every date (EDA P2); they stay in `source_rows` and `collector_slots` |
| entree.today date shift | **kept** | as defect `entree_date_minus_1` |
| Halal "silent date" rule | **kept** | as `halal_not_emitted` |
| Placeholder detection | **kept** (same pattern), renamed `is_placeholder`, moved to `dishes` | `service_placeholder_share` dropped; counts are on `services` |
| Service validity from `hours.csv` (nearest capture run in the same quarter), NeilMin config, matmat202 hours, overrides | **rewritten** as the 39-row `hall_schedule.csv` | The old algorithm is about 150 lines over a 997-row scraped table with capture gaps and leaves 1,564 services "unknown". The curated table reproduces its definite answers (§4.4) and can be read in one screen. The override facts become rows with their evidence |
| `validate_stanfood.py` (per-row classes A/B1/B2/C/D/U), `official_match`, `official_reference_day` | **rewritten** as `checks/stanfood_agreement.py`, not part of the build | Reports same-service agreement by month, hall and meal, and the tag confusion by foodId cohort (the tables of EDA §3.2–3.3), using old `all_source_rows.parquet` for the short scrapes. Per-row columns dropped; `dishes.seen_in_official` covers the one filter people used |
| Stanfood rotation heuristic (breakfast staples under Lunch) | **rewritten** as `meal_label_suspect` | old rule flagged 37 of 404 affected weekday breakfasts |
| `coverage.csv`, `gaps_by_hall.csv`, README auto-section | **rewritten / dropped** | `2_source_coverage`; gaps are one query in `eda/02`; the catalog and `compare_to_old` report replace the generated README |
| `mine_git_history.py` | **dropped** | only served matmat202 and mayahg |
| `dishes.csv` (133 MiB) | **dropped** | Parquet only |
| Diet classifier (`diet_classifier.py`, 132-rule lexicon, 192 tests, 267-dish gold set) | ⚑ **owner's choice 3**, below | |
| Dish-name model (`train_name_model.py`, `models/`) | **dropped** | fallback that decided 3,904 rows; adds scikit-learn and a training path |
| `label_conflict`, `label_missed`, conflict review | **dropped** with the classifier | the reviewed list (10 mislabeled dishes) stays in the old directory as a reference |
| Diet drift (`diet_drift.py`, 70 events) | **dropped** | needs the classifier; small counts. If a recipe-change question is chosen later, `recipe_code` + `ingredients` from the collector give a direct version |

### ⚑ Owner's choice 3: the vegetarian/vegan classifier

It answers "does this dish contain meat / animal products" where no trustworthy tag exists: all Stanfood rows after the cliff, and anything before 2024.

| option | what it means | cost | what you get |
|---|---|---|---|
| A. Port now | rewrite rules + lexicon + ingredient borrowing + gold evaluation in the new pipeline | the largest single piece: about 1,000 lines plus the lexicon and tests; needs the strongest model and review | row-level inference that keeps working for new dish names |
| B. Defer | nothing diet-inferred in the new tables; published tags only (`diet_tag_coverage` says where they can be trusted) | none | tags are usable for entree rows, official rows, and Stanfood foodIds first seen before 2025-01-25 |
| C. Carry the labels over | a one-off script reads the old `dishes.parquet` and writes one annotation table per variable (`diet_vegetarian`, `diet_vegan`) keyed by `dish_key`, with `method = carried_over` and the old basis as evidence; the 267-dish gold set becomes its gold file | about 60 lines | a dish-level label for all 3,288 old names with stated provenance and a measured accuracy; no label for names that appear after 2026-11-08 (official rows from then on have explicit tags) |

Measured for C: 3,256 of 3,288 names have the same `inferred_vegetarian` value on every row (3,208 for vegan); 23 names agree on under 90% of their rows (5,609 rows) and would be labelled `mixed`.

**Recommendation: C now, and A only if the owner picks a question that needs more than a dish-level label.** C costs almost nothing, fits the annotation framework exactly, and keeps the old work's validation. Default if the owner does not answer: B (nothing is produced; C can be added any time).

## 6. Annotation framework (scaffold only)

No annotation is produced until the owner names a variable. Stage 5 with an empty `annotations/` writes empty outputs and passes.

```
annotations/
  variables.csv                      registry
  <variable>/taxonomy.v<N>.csv       allowed values
  <variable>/labels.v<N>.csv         the annotation table
  <variable>/gold.v<N>.csv           hand-labelled check set
  <variable>/notes.v<N>.md           optional: instructions given to annotators or the full model prompt
```

**`variables.csv`**: `variable, key_type, active_version, status (draft | active | retired), labels_sha256, description`. `key_type` ∈ `dish_key`, `dish_base_key`, `recipe_code`, `ingredient`. Only `active` variables reach the `menu` view. A version is immutable once active: stage 5 fails if a labels file's SHA-256 differs from the registry. A change is a new version.

**`taxonomy`**: `value, definition, notes`. `unknown` and `not_applicable` are always allowed and must be listed.

**`labels`**:

| column | content |
|---|---|
| `key` | one row per key; duplicates fail |
| `value` | must be in the taxonomy |
| `method` | `observed_from_source` / `rule` / `human` / `llm` / `model` / `carried_over` |
| `method_detail` | rule id; annotator initials; model name and version plus the SHA-256 of `notes.v<N>.md`; for `carried_over`, the origin |
| `inputs_seen` | what the method was shown: `name` / `name+ingredients` / `name+allergens` |
| `confidence` | 0–1 or empty. For a model: agreement across repeated runs, not a self-reported score |
| `evidence` | matched text or stated reason |
| `reviewed_by`, `review_date` | empty unless a human checked this row |
| `created` | date |

**`gold`**: `key, value, annotator, date, stratum, rationale, second_value` (second annotator, optional). Labelled by a human before any automatic pass and never shown to it. It must include every `ever_always_on` name and a sample across frequency bands.

**Stage 5** validates all of the above, writes `5_annotations.parquet` (`variable, version, key, value, method, confidence, reviewed`), and writes `5_annotation_eval.json` per variable: number of keys; share of dish names and share of offerings with a value other than `unknown`; share of offerings by `method`; accuracy against gold, both per name and weighted by offerings (30 names are half the rows); per-class precision and recall; agreement with `second_value` where present.

**Provenance class of an annotation column**: `annotated` if every label is `human` or has `reviewed_by`; otherwise `inferred`. The catalog carries the method shares so a chart can say what fraction of what it shows rests on which method.

## 7. Web delivery contract

Upstream of `public/data/` is this pipeline. Downstream (loading, TypeScript types, `src/data/`) is the architecture lane.

### 7.1 Tables

`pipeline/tables/<name>.sql`: one file per browser table, in the format already in `docs/architecture.md` §7.2 — a header of `-- grain:`, `-- shape: rows|columns`, optional `-- scope:` (what is filtered), one `-- col <name> <class> <description>` per result column, then one `SELECT` over the views of §4.7, ending in `ORDER BY`. Adding a table is adding a file.

Stage 6 fails if: a result column has no `-- col` line or the reverse; a class is not one of the four; a column passed through unchanged from a view carries a different class than `schema.csv` gives it; a result has a floating column that is not rounded; the result is not ordered.

Type mapping: `VARCHAR`, `DATE` → `string` (dates must be cast to ISO text in the SQL), integer and decimal types → `number`, `BOOLEAN` → `boolean`, `VARCHAR[]` → `string[]`. `nullable` is true only if the built data contains a NULL.

`shape: rows` → `[{col: value, …}, …]`. `shape: columns` → `{col: [values…], …}`.

Two starter tables ship with the build so the contract is exercised. They are neutral and are not design proposals; real tables follow the owner's questions.
- `coverage_by_month`: grain month × hall × source; `n_services`, `n_offerings`, `n_dates`; scope: all services.
- `listing_eras`: the four rows of `listing_eras.csv` with dates as text.

### 7.2 `public/data/catalog.json`

```json
{
  "catalog_version": 1,
  "snapshot": {
    "id": "<first 12 hex chars of inputs_sha256>",
    "inputs_sha256": "<§2.3>",
    "reference_sha256": "<sha256 over pipeline/reference/*.csv, sorted by name>",
    "sources": [
      {"source": "stanfood", "kind": "third_party", "priority": 4,
       "files": 967, "bytes": 0, "first_date": "2024-03-27", "last_date": "2026-11-01",
       "rows_ingested": 0, "rows_in_unified": 0,
       "attribution": "Stanfood (stanfood.live), used with the owner's permission"}
    ],
    "annotations": [
      {"variable": "", "version": "v1", "labels_sha256": "", "n_keys": 0, "class": "inferred",
       "method_share_of_offerings": {"human": 0.0, "llm": 0.0}}
    ],
    "unified": {"offerings": 0, "services": 0, "dishes": 0,
                "first_date": "2022-05-11", "last_date": "", "defects_applied": {"entree_date_minus_1": 888}}
  },
  "provenance_classes": {"observed": "…", "derived": "…", "inferred": "…", "annotated": "…"},
  "tables": {
    "<name>": {
      "file": "<name>.json", "sha256": "", "bytes": 0,
      "grain": "", "scope": "", "shape": "rows", "row_count": 0,
      "first_date": null, "last_date": null,
      "columns": [
        {"name": "", "type": "string", "nullable": false, "provenance": "observed", "description": ""}
      ]
    }
  }
}
```

- Key order is exactly as shown; `sources` by priority; `tables` and `annotations` by name. No timestamp, no git hash, no machine path anywhere.
- `first_date`/`last_date` of a table are filled when it has a column named `date` or `month`, else null.
- `snapshot.id` is what the site prints to say which data it shows.

### 7.3 Guarantees to the browser side

1. Every file in `public/data/` except `catalog.json` is listed in `catalog.tables`, with a matching SHA-256 and row count.
2. Every column has a type, nullability, one provenance class and a description.
3. Files change only when inputs, reference files, annotations, table SQL or pipeline code change.
4. A table name, column name or type is never changed silently: stage 6 compares with the committed catalog and prints removed or retyped columns before writing.

### 7.4 Edits needed in `docs/architecture.md` (architecture lane's file)

- §7.2: the build command is `uv run pipeline/build.py`; table SQL lives in `pipeline/tables/`; queries run against the `menu` view and the tables of §4, not the old `d`/`a`/`cov` views.
- §7.2 step 3: this pipeline writes `public/data/` only. `src/data/tables.gen.ts` is generated on the JavaScript side from `catalog.json`, which contains everything needed. If the architecture lane prefers the Python side to emit it, that is a 30-line addition to `export.py`; say so and it moves here.
- §7.3: column examples change to the names in §4 (`schedule_status` and `listing_era` are `annotated`; `is_placeholder` and `meal_label_suspect` are `inferred`; classifier columns exist only as annotation variables).
- §9.1 and §9.2: `data/` → `pipeline/`; the CI line becomes `uv run pytest pipeline/tests` (fixtures only, no raw data).
- §11 data lane: `export.py`, `tables/` and the catalog belong to lane B below; `src/data/index.ts` and the types stay with the architecture lane.

## 8. Validation

### 8.1 Regression against the old table (`checks/compare_to_old.py`)

`uv run pipeline/checks/compare_to_old.py` reads `build/` and the old `data/unified/dishes.parquet` and writes `build/checks/compare_to_old.md`. The old table is a reference to diff against, not ground truth. Window: dates ≤ 2026-11-01. The old table's later rows are not compared: its 2026-11-02 rows were captured before that day's services and 11-03 → 11-08 are forecasts (2,399 rows). Join key `(date, hall, meal, dish_key)`.

The report has four parts.

**(a) Counts** of offerings, services and dates by source, by hall and by term, old and new side by side.

**(b) Every row placed in one category.** Expected with the four recommended sources (measured):

| side | old source → new source | rows | intended difference |
|---|---|---|---|
| both | stanfood → stanfood | 169,540 | — |
| both | entree_today → entree_today | 21,959 | — |
| both | neilmin → neilmin | 16,141 | — |
| both | own_collector → collector | 303 | — |
| both | kevintran → stanfood | 3,792 | D1 short scrapes not adapted; Stanfood now supplies the service |
| both | flammingfrost → stanfood | 2,141 | D1 |
| both | maleeka_sql → stanfood | 1,538 | D1 |
| both | deanbarrow_savor → stanfood | 19 | D1 |
| new only | — → stanfood | 441 | D1: Stanfood dishes in those services that the scrape did not list |
| old only | kevintran / flammingfrost / maleeka_sql → — | 284 / 208 / 113 | D1: dish not in Stanfood's service, or one of 16 services Stanfood lacks |
| old only | stanfood → — | 36 | D3 `stanfood_evgr_artifacts` |

Totals in the window: old 216,074; 215,433 in both; 641 old only; 441 new only; new 215,874. A row that fits no category goes to an `unexplained` list printed in full. Outside the window the report only lists counts per date, old against new (D2: the old table's forecasts are replaced by served menus).

**(c) Field agreement on rows in both with the same source**: share equal for `dish_name`, each tag (including the NULL pattern), `allergens` as a set, `ingredients`, `recipe_code`. Expected 100% except: F1, entree rows' `allergens` and `is_halal` are NULL where the old table had copied Stanfood's (5,816 rows); F2, kevintran/maleeka-era rows changed source and are not compared.

**(d) Flags**: crosstab of old `service_validity` × new `schedule_status` on services in both (expected pattern in §4.4: no old `ok` service is `unscheduled`; every old closed/outside service is `unscheduled` except the five 2026-09-15 breakfasts); old `placeholder_like` equals new `is_placeholder` on every matched row; counts of `meal_label_suspect`, `is_fragment`, `is_always_on` against the expected values of §3.3 and §4.

Pass: `unexplained` is empty, or each of at most 50 rows is explained in writing by the builder; (c) and (d) match or each deviation is explained. If the owner changes the source choice, the builder recomputes the expected table the same way and records it in the report.

### 8.2 Invariant tests (`pipeline/tests/`, pytest)

Fixtures: `tests/fixtures/dining_data/` is a tiny synthetic tree in the real layout and formats, with invented dish names (no raw data is copied into the repo): 3 Stanfood days, a 40-line entree CSV spanning 2024-11-02 → 11-05, 1 NeilMin archive file, 3 collector files (one served, one forecast-only, one with an empty slot and a "Dining Hall Closed" item). Tests run the whole build with `DINING_DATA_DIR` pointing there and output directories in `tmp_path`. No network, no clock, no sleeps.

1. `(date, hall, meal, dish_key)` is unique in `offerings`; every offering has exactly one `services` row and one `dishes` row; each service has one `source`.
2. `hall` is one of the nine; `meal` one of three; no NULL in any key column.
3. No offering has `attributes_as_of < date` for collector or neilmin (no forecasts); the forecast-only fixture date is absent from `offerings` and present in `collector_slots`.
4. entree fixture: a line dated 2024-11-05 lands on 2024-11-04 with the adjustment id; a line dated 2024-11-03 is unchanged; repeated ingredient lists are collapsed.
5. Stanfood rows: no tag is ever False; `allergens` is never NULL; `attributes_as_of` equals the snapshot date; `diet_tag_coverage` is `none` exactly when the foodId's first date ≥ 2025-01-25.
6. A Stanfood EVGR row dated 2026-02-10 is in `source_rows`, absent from `offerings`, and `excluded_defect` in `source_coverage`.
7. A service present in two sources keeps only the higher-priority source's rows; the other appears in `other_sources`.
8. Branner Breakfast is `unscheduled`; Casper Saturday Dinner is `scheduled` on 2025-05-03 and `unscheduled` on 2025-10-04; Stern Sunday Breakfast is `weekend_breakfast`.
9. `listing_era` changes exactly at 2024-06-24, 2025-09-20, 2026-01-29.
10. An unknown hall label, an unknown tag token and a truncated JSON file each make the build fail with a message naming the file.
11. Running the build twice gives byte-identical `public/data/` and identical row content in every `build/` table.
12. The build leaves the fixture tree unchanged (file list and hashes before and after); `common.write_*` refuses a path inside `DINING_DATA_DIR`.
13. Every written table matches `schema.csv`; every `schema.csv` row names an existing column.
14. Catalog: each table's `row_count` and `sha256` match its file; every column has one of the four classes; no key named like a timestamp.
15. Annotations: a labels file with a value outside the taxonomy, a duplicate key, an unknown method, or a changed hash for an active version fails stage 5; an empty `annotations/` passes.

## 9. Build plan

Size: about 1,400 lines of Python and SQL including tests (old pipeline: about 3,450). Rough budget: `common.py` 130, four adapters 60–90 each, `reconcile.py` 80, `services.py` 120, `dishes.py` 100, `annotations.py` 110, `export.py` 150, `build.py` 40, `compare_to_old.py` 150, `stanfood_agreement.py` 80, tests 250.

**Lane A — unified tables.** Owns `pyproject.toml`, `uv.lock`, `pipeline/common.py`, `pipeline/reference/`, `pipeline/ingest/`, `reconcile.py`, `services.py`, `dishes.py`, `build.py`, `checks/compare_to_old.py`, the fixtures and tests 1–13.
Acceptance: `uv run pipeline/build.py` completes on the real data; `compare_to_old` passes (§8.1); tests pass; expected counts of §3.3 and §4 hold or are explained; no file under `DINING_DATA_DIR` changed.
**Use the strongest model.** This lane is correctness-critical: a wrong date shift, join or priority rule changes every number on the site and nothing crashes. It also needs judgment when the regression report shows a difference.

**Lane B — annotations, export, EDA.** Owns `pipeline/annotations.py`, `annotations/` (registry file and a README of the format only), `pipeline/export.py`, `pipeline/tables/`, `public/data/`, `checks/stanfood_agreement.py`, tests 14–15, and the `eda/` re-pointing of §10. Starts when lane A has committed `common.py`, `schema.csv` and the fixtures (first commit of lane A), and integrates when stage 4 exists.
Acceptance: adding a `.sql` file yields a JSON file and a catalog entry; `--check` detects a hand-edited output; the catalog validates against §7.2; an annotation variable added to the fixtures appears on `menu` with its method column; the EDA scripts run against the new tables.
A capable standard model is enough; the work is mechanical once the schema exists.

A single builder doing A then B is equally fine and avoids the hand-off.

**Out of scope for both lanes**: porting the classifier, name model or drift; any adapter beyond the four unless the owner opts in; reading git history; any network access; changes to the collector; producing annotations; nutrition; TypeScript types and loaders; choosing or designing aggregates beyond the two starter tables; editing `docs/architecture.md`.

## 10. What happens to `eda/`

One toolchain: `eda/` uses the same environment (`pyproject.toml`; the inline `# /// script` headers are removed) and the same connection helper.

- **Until lane A passes regression**: unchanged. The twelve scripts and `docs/research/03-eda.md` stay as the dated record of the old table (built 2026-11-02).
- **Then, in lane B**: `eda/common.py` shrinks to a shim that imports `pipeline/common.py` (`data_dir`, `out_dir`, `connect`, `term`) and keeps only what is EDA-specific (`show`, the crude `name_protein` tagger). The scripts are re-pointed at the new views. Main renames: `d` → `menu`; `a` → `source_rows`; `cov` → `source_coverage`; `dish` → `dish_name`; `placeholder_like` → `is_placeholder`; `service_validity` → `schedule_status`; `provisional` gone; `own_collector` → `collector`; `date` is a DATE (`strftime` instead of `substr`); the ad-hoc "≥ 1,000 rows" high-frequency list in `06`, `09`, `12` → `is_always_on`.
- **Absorbed and deleted**: `04_stanfood.py` → `checks/stanfood_agreement.py`; `10_data_problems.py` → the defects table, the tests and `compare_to_old`; `11_collector_archive.py` → the collector adapter and `collector_slots` (a short query script may remain).
- **Not re-pointed**: scripts that use the classifier columns (`06`, parts of `03` and `12`) keep working only if the owner picks option C or A; otherwise those sections are removed and the name-only tagger remains.
- The numbers in `03-eda.md` are not regenerated; the report gets one line stating which build it describes.

## 11. Open questions for the owner

1. ⚑ **Sources** (§3.1): four adapters, or also one or more of the short 2025 scrapes?
2. ⚑ **Arrillaga in 2024** (§3.1): entree.today (default) or Stanfood from 2024-03-27?
3. ⚑ **Classifier** (§5): carry labels over (recommended), port, or defer (default)?
4. **Hall schedule facts** (§4.4): are the Casper and EVGR change dates right (Casper breakfast and weekends end before Fall 2025; EVGR lunch ends before Fall 2025), and did Arrillaga serve in summers 2025 and 2026? The owner is the only source for these.
5. **Photos**: `photo_url` points at Stanfood's own storage. Keep it in the build tables only (default), or may the site link to those images?
6. **Published names**: `public/data/` is committed and deployed, and most dish names in it come from Stanfood. The catalog carries the attribution string; confirm that is the attribution the permission expects.
