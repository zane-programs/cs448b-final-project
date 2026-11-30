# Data pipeline spec

_EDA lane, 2026-11-10, revision 2 (owner decisions on sources, Arrillaga 2024, photos, Stanfood attribution and the hall schedule applied; diet classifier redesigned in §6). For a builder agent. Background and evidence: `docs/research/03-eda.md` (cited as "EDA §n"). Nothing here is built yet._

> **Read this first (2026-11-29).** This spec was written for the first version of the project (branch `v1-d3-scene`) and is kept as the design record of the pipeline, which was copied to `main` unchanged in its stages, rules and schema. Five things differ now, and `tools/pipeline/README.md` is the current description:
>
> 1. **The raw inputs are in the repository.** `DINING_DATA_DIR` defaults to `data/sources/`, a tracked copy of the files the adapters read, made by `tools/pipeline/sync_sources.py` from `~/stanford-dining-data-exploration`. Paths "under `DINING_DATA_DIR`" below are the same paths under `data/sources/`.
> 2. **The GitHub Action collector is retired** (§3.1). Its archive is a fixed, tracked folder, `data/collected/`; `pull_collected.sh` and `collect_official.py` are gone. Stanfood days are now fetched by hand (`tools/collector/README.md`).
> 3. **The laptop collector's capture times come from a file.** §3.1 says the `collector` merge rule reads a raw page's modification time. The raw pages are not in the repository, so `sync_sources.py` writes those times to `data/sources/data/capture_times.csv` and the adapter reads that.
> 4. **There is no web app.** §8 describes a contract with v1's 3D scene and cites `agents/web-app-spec.md`, which exists only on the v1 branch. Stage 6 still writes `public/data/` and `src/data/data-types.ts` as described; the reader is now the MDX article (`docs/AUTHORING.md`). The old pipeline's tables that §9.1 compares against are found through `DINING_OLD_PIPELINE_DIR`.
> 5. **(2026-11-30) There is a stage 7, which this spec does not describe.** `tools/pipeline/all_dishes.py` writes `public/data/all_dishes.csv`, one flat file of every offering with published labels and inferred facts. It added two annotation tables (`term_facts`, `dish_facts`), a missing-data marker (`__ZMD`) and two parser rules (allergen notes and halal marks are removed from terms; a multi-part "(contains ...)" bracket keeps the item's name). Its reference is `docs/all-dishes-csv.md`; how its labels were made is in `tools/pipeline/README.md`, "Dish facts".

The pipeline turns the raw mirrors and the collector archive into (a) a small set of unified tables on disk and (b) the browser's JSON files. It replaces the old pipeline in `~/stanford-dining-data-exploration/pipeline/` (3,450 lines of Python: one 1,100-line build script, a 990-line classifier). It is written fresh. The old code is a reference for source formats and nothing is copied from it without a reason given in §5.

Numbers marked "measured" were computed today by applying the rules of this spec to the old pipeline's `all_source_rows.parquet` (and, for §6, to a prototype parser and a downloaded taxonomy), so they are the builder's expected values, not guesses. Items still waiting on the owner are marked ⚑ and collected in §12.

## 1. Principles

1. **Readable first.** A few stages, each one file a grader can read top to bottom, each writing a named table that can be opened in DuckDB. No classes, no registry, no decorators, no framework, no orchestration tool.
2. **Read-only inputs.** `DINING_DATA_DIR` (default `~/stanford-dining-data-exploration`) is opened in place and never written. The build makes no network request and never calls a model. The collector and the old pipeline are never run.
3. **Deterministic.** Same input files + same repo state → byte-identical `public/data/`. No timestamps, no wall-clock logic, no random numbers, every written table has a total `ORDER BY`.
4. **Every correction and every exclusion is a named rule** in a CSV with a reason (§3.3), and leaves a mark on the rows it touches.
5. **Observed values are never overwritten by inferred ones.** Each column has one provenance class (§4.1).
6. **Fail loudly.** An unknown hall label, an unknown tag token, an unreadable input file, a column missing from the schema: the build stops with a message. The old pipeline skipped silently.

## 2. Shape

### 2.1 Layout

```
pyproject.toml  uv.lock        one Python environment for tools/pipeline/ and tools/eda/ (duckdb, pyarrow, pytest; pandas, matplotlib, numpy, brotli for tools/eda/)
tools/pipeline/
  build.py                     entry point: runs the stages in order
  common.py                    paths, read-only guard, DuckDB connection + views, name normalizers, term(), writers
  ingest/                      stage 1, one adapter per source
    collector.py  neilmin.py  flammingfrost.py  kevintran.py  deanbarrow.py  entree_today.py  stanfood.py
  reconcile.py                 stage 2
  services.py                  stage 3
  dishes.py                    stage 4
  annotations.py               stage 5: generic annotation tables (§7)
  diet.py                      stage 5b: ingredient parsing and diet labels from committed annotation files (§6)
  export.py                    stage 6
  tables/*.sql                 one file per browser table (§8.1)
  annotate/                    explicit, separate steps that prepare or ingest annotation files; never run by build.py (§6.9)
    seed_off.py  ingest_model_output.py
  reference/                   curated CSV inputs, every row has a reason (§3.3, §3.4)
    schema.csv  sources.csv  halls.csv  known_defects.csv  hall_schedule.csv  calendar_periods.csv  listing_eras.csv
  checks/
    compare_to_old.py          regression report against the old dishes.parquet (§9.1)
    stanfood_agreement.py      Stanfood vs official scrapes (§5)
    diet_checks.py             gold-set, old-classifier agreement, run-to-run agreement (§6.10)
  tests/                       pytest + fixtures (§9.2)
data/annotations/              versioned annotation tables, prompts, raw model output, gold sets (§6, §7)
data/build/                    intermediate tables and worklists; git-ignored
public/data/                   browser files + catalog.json; committed
tools/eda/                     analysis scripts; same environment, same connection helper (§11)
```

`tools/pipeline/` is the directory `agents/web-app-spec.md` currently calls `data/` (§8.4 lists the edits that document needs).

### 2.2 Stages

| # | file | reads | writes (`data/build/`) | language |
|---|---|---|---|---|
| 1 | `ingest/<source>.py` | raw files of one source | `1_source_rows/<source>.parquet`, `1_inputs.json`; collector also `1_collector_slots.parquet` | Python |
| 2 | `reconcile.py` | all `1_source_rows`, `sources.csv`, `known_defects.csv` | `2_offerings.parquet`, `2_source_coverage.parquet` | SQL |
| 3 | `services.py` | `2_offerings`, `1_source_rows`, `hall_schedule.csv`, `calendar_periods.csv`, `listing_eras.csv` | `3_services.parquet`, `3_source_runs.parquet` | SQL |
| 4 | `dishes.py` | `2_offerings`, `3_services`, `1_source_rows` | `4_dishes.parquet`, `4_dish_presence.parquet` | SQL + one Python name function |
| 5 | `annotations.py` | `data/annotations/` (generic variables), `4_dishes` | `5_annotations.parquet`, `5_annotation_eval.json` | Python |
| 5b | `diet.py` | `1_source_rows`, `2_offerings`, `4_dishes`, `data/annotations/diet/` | `5_diet_lists.parquet`, `5_diet_dishes.parquet`, `5_diet_offerings.parquet`, `worklists/*.jsonl`, `conflicts_for_owner.csv` | Python (parsing) + SQL (roll-up) |
| 6 | `export.py` | everything above through the views of §4.7, `tables/*.sql` | `public/data/*.json`, `public/data/catalog.json` | SQL per table + Python writer |

- **Python where the work is parsing or text**: reading JSON/CSV into rows, Unicode name normalization, splitting ingredient strings, hashing files, writing JSON. Adapters build a list of dicts and write it with `pyarrow` under an explicit schema. No pandas in `tools/pipeline/`.
- **SQL (DuckDB) where the work is relational**: choosing a source per service, counting, joining to reference CSVs, flags, shares, the diet roll-up, every exported table. Stages 2–4 are a Python file holding a short ordered list of commented SQL statements, each creating one named table; nothing else.
- Every stage file has `run()` and `if __name__ == "__main__": run()`. `uv run tools/pipeline/reconcile.py` re-runs one stage from the files on disk.
- `uv run tools/pipeline/build.py` runs all stages. `--from N` starts at stage N. `--check` runs stage 6 in memory and exits non-zero if `public/data/` differs (needs the raw data, so it is a local command, not a CI step).
- **Stages 5 and 5b work with empty `data/annotations/`**: they write empty or all-`unknown` tables plus the worklists of what is missing. The unified tables (stages 1–4) never depend on an annotation.
- After each stage, `common.check_schema(table)` compares the written file with `reference/schema.csv` (column names, order, types) and fails on any difference. `schema.csv` (`table,column,type,provenance,description`) is transcribed from §4 and §6 and is the single place column metadata lives; stage 6 reads provenance and descriptions from it.
- Target: full build under two minutes on a laptop.

### 2.3 Determinism rules

- File lists are sorted. The list of collector files is taken once at the start of stage 1 (the collector writes hourly).
- A raw file that fails to parse stops the build (re-run it; do not skip).
- `1_inputs.json` lists every file an adapter opened: relative path, bytes, SHA-256. `inputs_sha256` is the SHA-256 of those lines sorted.
- JSON output: UTF-8, `ensure_ascii=False`, separators `(",", ":")`, keys in column order, one trailing newline. Floats must be `round()`ed in the table's SQL.
- DuckDB and pyarrow versions are pinned by `uv.lock`.

## 3. Inputs

### 3.1 Sources (owner decision: tiered, maximum coverage)

Tier 1 is anything scraped from the official Stanford menu site, tier 2 is entree.today, tier 3 is Stanfood. Within a service the lowest priority number wins (§4.3).

| source | tier | priority | path under `DINING_DATA_DIR` | contributes |
|---|---|---|---|---|
| `collector` | 1 | 1 | `data/menus/*.json` | all halls from 2026-11-01, growing daily: names, recipe codes, ingredients, allergens, explicit tags |
| `neilmin` | 1 | 2 | `external-datasets/NeilMin__better-stanford-dining-menu/repo/data/menus/archive/` | 8 halls, 47 dates 2026-09-15 → 10-31, same fields |
| `flammingfrost` | 1 | 3 | `external-datasets/FlammingFrost__Dining-Hall-Explorer/data/stanford_dining_menus/` | 9 halls, 13 dates 2025-03-17 → 03-29: ingredients, allergens, explicit tags |
| `kevintran` | 1 | 4 | `external-datasets/kevintran-stanford_food/menu_*.json` | 9 halls, Lunch and Dinner, 8 dates with a same-day capture in 2025-05-06 → 05-26: ingredients, allergens, gluten-free tag only |
| `deanbarrow` | 1 | 5 | `external-datasets/Deanbarrow10__savor/stanford_inventory.json` | one service (Wilbur Lunch 2026-02-15), full detail |
| `entree_today` | 2 | 6 | `external-datasets/entree.today/FoodsFinal.csv` | Arrillaga 2022-05-11 → 2024-12-12: names, ingredients, 3 explicit tags |
| `stanfood` | 3 | 7 | `external-datasets/stanfood/raw/*.json` | 9 halls 2024-03-27 → 2026-11-01: names, allergens, positive-only tags, photos |

**A second archive, from a GitHub Action.** The laptop collector only captures a day while the laptop is on, and the official site cannot serve a past day. So a scheduled GitHub Action (`.github/workflows/collect-menus.yml`, `tools/collector/README.md`) also collects the official site and Stanfood, three times a day, onto a `collected-data` branch, in the same file formats. `tools/collector/pull_collected.sh` copies that branch into `data/collected/` (git-ignored; `DINING_COLLECTED_DIR` overrides it). When `data/collected/` is absent the build is exactly what it was without it. When present, the `collector` adapter also reads `data/collected/official/menus/*.json` and the `stanfood` adapter `data/collected/stanfood/raw/*.json`; their `source_file` and `1_inputs.json` paths start with `data/collected/`. The merge rule, each in one commented function:

- **`collector`** (`slot_rank()`): where both archives have a date, each hall × slot is taken whole (menu, `captures[]`, counts) from one archive: a capture made on the menu's own date beats a forecast; then the later capture date; then, between two same-day captures, the later capture time. The Action's files record that time (`captures[].collected_at`, a key the laptop's files lack); for a laptop capture it is the modification time of the raw page the capture names, which the laptop collector rewrites at every capture. This is the one place the build reads a file time, and it only matters when both archives captured the same slot on its day. Ties go to the laptop.
- **`stanfood`** (`day_files()`): the mirror covers dates through 2026-11-01, the Action's archive the dates after. Where both have a date the later retrieval wins, which is always the Action's (the mirror was retrieved once, before the Action existed); the mirror's file for that date is not opened. `captured_on` for an Action file is its own date or the snapshot date, whichever is later, because the Action fetches each day on the day.

Not adapted:

| source | decision | reason |
|---|---|---|
| maleeka (7 dates, Nov 2025) | **validation reference only** (my call, as asked) | Its rows are not cleanly separable. 11 lines of the SQL dump fail to parse, and 6 lines that *do* parse have diet codes (`GF`, `V`, `VGN`, `DF`) in the allergen field, so shifted fields exist in rows that look well-formed and cannot be detected by rule. It is also sparse: on the 133 services it shares with Stanfood it lists 12.4 items against 13.5 (−7.9%) and contains only 85.8% of Stanfood's rows. Putting it above Stanfood would add a week of visibly shorter menus. It stays readable for validation through the old `all_source_rows.parquet` |
| matmat202, mayahg | out | nothing unique (subset of NeilMin; subset of entree); need git-history mining |
| hours-history | no adapter | replaced by the curated `hall_schedule.csv` (§4.4), which cites it |
| nutrition snapshot, OSF, R&DE PDFs | out | not menus (EDA §5) |

**Forecast rows are excluded for every source, kevintran included** (rule `forecast_capture`, §3.3). This is a judgment I made within the owner's tiering: kevintran's files are 7-day forward windows, so 14 of its 22 dates were captured before the day. Measured against Stanfood on the same services, its same-day captures agree far better than its forecasts (97.7% vs 91.9% of rows found), which matches what the collector shows about forecasts (EDA P2). On those 14 dates Stanfood supplies the services.

**Arrillaga, 2024-03-27 → 2024-12-12** (owner decision): entree.today wins over Stanfood. It lists 14.7% fewer items for the same services because it skips items without an ingredient list (§3.5).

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
| `captured_on` | DATE | date the content was captured; NULL if the source does not record it |
| `adjustments` | VARCHAR[] | ids from `known_defects.csv` applied to this row; `[]` if none |

Allowed tokens live in `common.py`: `ALLERGEN_CODES = {COCONUT, EGG, FISH, MILK, PEANUTS, SESAME, SHELLFISH, SOY, TREENUTS, WHEAT}` (`TREENUT`/`NUTS` → `TREENUTS`, `PEANUT` → `PEANUTS`), `DIET_TAGS = {vegetarian, vegan, gluten-free, halal}` (matched after lower-casing and treating space, `_` and `-` alike), `IGNORED_TOKENS = {kosher, none, none mentioned, traceallergens, ""}`. Any other token stops the build so that a new code is noticed and added on purpose.

Per-adapter rules:

**`collector`** — `data/menus/YYYY-MM-DD.json` = `{date, halls: {HallKey: {name, meals: {Slot: {status, latest_capture, n_distinct_versions, captures[], items[]}}}}}`; slots are Breakfast, Brunch, Lunch, Dinner.
- Every hall × slot → one row of `1_collector_slots.parquet`: `date, hall, slot, status, n_items, n_captures, n_distinct_versions, first_capture, latest_capture, is_forecast (latest_capture < date), had_menu_earlier (latest is empty but an earlier capture had ≥ 2 items)`.
- `status == "ok"` → one source row per item: `diet{}` booleans are explicit True/False; `recipe_code` = `item_id`; `captured_on` = `latest_capture`.
- An item named exactly "Dining Hall Closed" is not a dish: no source row; the slot's status becomes `closed_notice`.

**`neilmin`** — `archive/YYYY/MM/YYYY-MM-DD.json` = `{date, scraped_at, halls: {hallkey: {Meal: [{name, ingredients, allergens[], trace_allergens[], tags[], order, recipe_id?}]}}}`. 47 files.
- Read `archive/` only. `live/` holds forecasts and is ignored; no git history is read.
- Tags are explicit: listed → True, not listed → False. `captured_on` = date part of `scraped_at`. `position` from `order`. `recipe_code` = `recipe_id` when present.

**`flammingfrost`** — `M-D-YYYY-<Meal>.json` = `{hall full name: [{dish_name, ingredients, allergens, trace_allergens, dietary_icons[]}]}`. 52 files, 13 dates.
- Date and meal from the file name. The 13 `Brunch` files are empty and are skipped.
- `allergens`, `trace_allergens` are comma-separated strings; `""` → `[]`.
- `dietary_icons` (`Gluten Free`, `Vegan`, `Vegetarian`, `Halal`) are explicit: listed → True, not listed → False.
- `position` = index in the list. `captured_on` NULL: the files carry no capture time, so these rows cannot be tested for forecast and are treated as served-day captures (recorded in `sources.csv`).

**`kevintran`** — six files `menu_YYYYMMDD-HHMM_<hash>.json`, each one snapshot of a 7-day window: `{"M/D/YYYY - Weekday": {Meal: {participating_halls_count, exclusive_by_hall: {hall: [dish]}, partially_shared: [{details: dish, served_at: [hall]}], available_everywhere: [dish]}}}`; `dish = {name, ingredients, allergens, trace_allergens, dietary_info{gluten_free, vegetarian, vegan, halal}}`. Meals are Lunch and Dinner only.
- **Snapshot choice**: for each menu date use the file with the latest timestamp in its name among those that contain the date. `captured_on` = that file's date.
- **Hall expansion**, per date and meal: `halls_seen` = the keys of `exclusive_by_hall` ∪ every `served_at` list. Emit one row per (hall, dish) for `exclusive_by_hall`; one row per hall in `served_at` for each `partially_shared` entry; one row per hall in `halls_seen` for each `available_everywhere` dish. If `len(halls_seen) != participating_halls_count`, stop the build. (Measured: equal in all 78 date × meal blocks of the mirror.)
- `position` = rank within the service in the order exclusive, partially shared, available everywhere.
- **`is_vegetarian` and `is_vegan` are NULL on every row** (`kevintran_veg_flags`: both are False on every dish at source, a scraper bug). `is_gluten_free` is explicit. `is_halal` falls under `halal_not_emitted` (never True).
- `allergens` `"None"` → `[]`; `trace_allergens` `"None mentioned"` → `[]`; otherwise comma-separated.

**`deanbarrow`** — one JSON object: `day.iso_date`, `location.value`, `meal`, `fetched_at`, `items[] = {name, ingredients, allergens[], shared_equipment_allergens[], dietary_tags[]}`. Tags explicit. `captured_on` = date part of `fetched_at`. 19 rows.

**`entree_today`** — CSV, header `Ingredient,Dish,Meal,Date,Index,Vegetarian,Vegan,Gluten-Free`, one line per ingredient, dates `YYYY-MM-DD`, meals lower-case, hall is always Arrillaga, file not sorted.
- One row per `(Date, Meal, Dish, Index)`; ingredients joined with `", "` in file order.
- If a dish's ingredient list is the same sequence repeated 2–4 times, keep one copy (`entree_repeated_ingredients`, 340 dish-services). No ingredient text → NULL.
- `is_vegetarian` = Vegetarian or Vegan; `is_vegan`, `is_gluten_free` explicit True/False; `is_halal` NULL; `allergens`, `trace_allergens` NULL.
- **Date correction `entree_date_minus_1`**: a line whose `Date` ≥ 2024-11-04 gets `date − 1 day` (the file is one day late from the day after the 2024 DST change; evidence in the data directory's `research/06` §6.2). 888 rows. After the shift, where two rows share `(date, meal, dish_key)`, keep the one with the earlier original date. Last date becomes 2024-12-12.
- `entree_index_collision`: in a `(date, meal)` where two different dishes share one `Index` (two menu versions merged; 7 services), mark every row of that service.
- `position` = dense rank of `Index` within the service. `captured_on` NULL.

**`stanfood`** — `raw/YYYY-MM-DD.json` = `{"status", "value": {"rows": [[foodId, hall, meal], …], "foods": {foodId: {name, allergens[], photo}}}}`.
- Date from the file name. Empty days produce no rows.
- `foods[id].allergens` mixes two things: upper-case tokens are allergen codes, the rest are diet tags. Split them.
- A diet tag that is present → True. A tag that is absent → **NULL, never False**. `allergens` is always a list (possibly empty), never NULL.
- Rows whose `foodId` is missing from `foods` are counted and dropped; exact duplicate `[foodId, hall, meal]` rows keep the first (`stanfood_duplicate_rows`, about 5.5k).
- Hall label `florence moore (conferences only)` → `Florence Moore` (`stanfood_flomo_conference`, 233 rows 2025-07-04 → 07-17).
- `captured_on` = `sources.csv.attributes_snapshot_date` = 2026-11-01 for every row. Every attribute of a Stanfood food is the single value the app held on that day, applied to all past dates (EDA P4).

**Shared rule `halal_not_emitted`** (all tier-1 sources): if a source has ≥ 20 rows on a date and none has `is_halal` True, set `is_halal` NULL on that source-date. R&DE stopped emitting the halal icon on 2026-10-20; kevintran never captured it.

### 3.3 `reference/known_defects.csv`

Columns: `id, source, applies_to, action, stage, rule, evidence, expected`. `action` ∈ `correct` (value changed, id added to `adjustments`), `exclude` (row kept in `1_source_rows`, left out of the unified table, recorded in `2_source_coverage`), `flag` (a column of §4 carries it). The builder transcribes this table; ids are stable.

| id | source | action | rule | expected (measured) |
|---|---|---|---|---|
| `entree_date_minus_1` | entree_today | correct | §3.2 | 888 rows |
| `entree_repeated_ingredients` | entree_today | correct | §3.2 | 340 dish-services |
| `entree_index_collision` | entree_today | flag (`adjustments`) | §3.2 | 7 services |
| `kevintran_veg_flags` | kevintran | correct | vegetarian and vegan flags → NULL | every kevintran row |
| `stanfood_duplicate_rows` | stanfood | correct | §3.2 | ≈5.5k raw rows |
| `stanfood_flomo_conference` | stanfood | correct | §3.2 | 233 rows |
| `stanfood_snapshot_attributes` | stanfood | flag (`attributes_as_of`) | every Stanfood row | all |
| `stanfood_tag_cliff` | stanfood | flag (`diet_tag_coverage`) | foodId first seen ≥ 2025-01-25 carries no diet tags (EDA §3.2) | 1,724 of 3,069 foodIds |
| `stanfood_meal_labels` | stanfood | flag (`meal_label_suspect`) | §4.4 | ≈490 hall-days, none on a weekday before 2025-04-07 |
| `stanfood_evgr_artifacts` | stanfood | exclude | hall = EVGR and date ≥ 2026-02-01: 18 one-item services and a Branner menu filed under EVGR (EDA P8) | 36 rows, 20 services |
| `halal_not_emitted` | tier 1 | correct | §3.2 | kevintran: all dates; others: every date ≥ 2026-10-20 |
| `forecast_capture` | collector, neilmin, kevintran | exclude | `captured_on < date` | kevintran: 14 dates, 2,608 rows; collector: all archive dates after the last same-day capture |
| `collector_closed_notice` | collector | correct | §3.2 | 1 slot so far |
| `fragment_service` | any | flag (`is_fragment`) | service with ≤ 3 dishes | 319 services |
| `unscheduled_service` | any | flag (`schedule_status`) | §4.4 | academic-year services only: Branner breakfasts and weekends, Casper breakfasts and weekends from academic year 2025-26, EVGR breakfasts and weekends (723 services of the old table) |

Defects of the old table that the new design removes rather than handles: enriched allergens copied from Stanfood into entree rows; forecast rows presented as menus; `dish_order` with three meanings; `snapshot_time` in three string formats; `meal_raw` that never said Brunch; junk allergen codes from maleeka; `date` stored as text.

### 3.4 Other reference files

- `sources.csv`: `source, tier, priority, kind (first_party | official_scrape | official_derived | third_party), path, reports_false_tags, attributes_snapshot_date, capture_date_known, name, author, url, attribution`. `name`, `author` and `url` are separate fields so the site can render a real link instead of parsing a string; all four are copied into the catalog (§8.2). Stanfood's row is the owner's wording: `name = Stanfood`, `author = Alexander Yue`, `url = https://stanfood.live`, `attribution = "Stanfood (https://stanfood.live) by Alexander Yue, used with permission"`. Attribution is required for Stanfood. For the mirrored scrapes, `name` and `url` are the repository's and `author` is the public handle; no email address goes in this file.
- `halls.csv`: `hall, sort_order, aliases` (pipe-separated, matched exactly after lower-casing). Halls: Arrillaga, Branner, EVGR, Florence Moore, Gerhard Casper, Lakeside, Ricker, Stern, Wilbur. Aliases cover each source's keys (`flomo`, `florencemoore`, `florence moore (conferences only)`, `casper`, `gerhardcasper`, …) and the official full names used by FlammingFrost and kevintran (`arrillaga family dining commons`, `branner dining`, `evgr dining`, `florence moore dining`, `gerhard casper dining`, `lakeside dining`, `ricker dining`, `stern dining`, `wilbur dining`).

### 3.5 What a source switch looks like (measured)

The short tier-1 scrapes make a hall's series change source for days or weeks inside the Stanfood period. Same services, as listed by each tier-1 or tier-2 source and by Stanfood:

| source | shared services | items per service: source / Stanfood | difference | source rows also in Stanfood's service | Stanfood rows also in the source | fields the source adds |
|---|---|---|---|---|---|---|
| flammingfrost | 202 | 11.0 / 10.8 | +2.0% | 96.5% | 98.4% | ingredients (99% of rows), explicit tags, trace allergens |
| kevintran, same-day | 140 | 10.4 / 10.3 | +0.5% | 97.7% | 98.1% | ingredients (100%), explicit gluten-free; no vegetarian/vegan; no Breakfast |
| kevintran, forecast (excluded) | 242 | 10.7 / 10.3 | +3.4% | 91.9% | 95.0% | — |
| deanbarrow | 1 | 19 / 19 | 0 | 100% | 100% | ingredients, explicit tags |
| neilmin | 1,012 | 15.9 / 16.0 | −0.1% | 90.8% | 90.8% | ingredients (94%), explicit tags, recipe codes |
| entree_today | 726 | 8.2 / 9.6 | −14.7% | 97.9% | 83.4% | ingredients (100%), explicit tags; no allergens |
| maleeka (not adapted) | 133 | 12.4 / 13.5 | −7.9% | 93.2% | 85.8% | — |

So the adapted short scrapes change item counts by 2% or less; what changes at a switch is which fields exist. The large step is entree.today ↔ Stanfood at Arrillaga. `checks/compare_to_old.py` reproduces this table from `1_source_rows` (§9.1).

## 4. Unified schema

Tables: `offerings`, `services`, `dishes`, `dish_presence`, `source_coverage`, `source_runs`, `collector_slots`, plus the diet tables of §6. Keys are plain columns; there are no surrogate ids. `date` is a DATE everywhere.

### 4.1 Provenance classes

Same four as `agents/web-app-spec.md` §7.3. Every column of every table has exactly one, recorded in `schema.csv`.

| class | meaning here |
|---|---|
| `observed` | published by a source; at most format-normalized or corrected by a `correct` defect |
| `derived` | computed from observed values by a counting or lookup rule with no judgment |
| `inferred` | output of a heuristic about meaning (a name pattern, a similarity rule), of a reference database lookup, or of a model |
| `annotated` | a human decision: a curated reference row, a hand label, an owner confirmation |

A column built from several inputs takes the weakest (`observed` < `derived` < `inferred`, `annotated`).

### 4.2 Dish identity

- **`dish_key`**: `NFKC(name)`, then `“ ” → "` and `’ → '`, whitespace collapsed, trimmed, lower-cased. This is the old pipeline's key, kept unchanged so that the regression join is exact. It means "the same published name". It is the identity across days, halls and sources.
- **`dish_base_key`**: a looser key for grouping variants. Start from `dish_key`; remove `*…*` segments; remove a parenthetical that starts with a hall alias or `not halal`; strip accents (NFKD); `&` → ` and `; every non-alphanumeric run → one space; remove the words `not halal`, `non halal`, `halal`; collapse spaces. This is function `n2` in `tools/eda/05_dish_identity.py`; move it to `common.py`. Measured on the old table: 3,288 keys → 3,213 base keys.
- **`name_marker`**: `not_halal` if the name carried a NOT HALAL marker, `hall_variant` if it carried a `(Hall)` suffix, else NULL. The marker is information ("(Branner)" items are the allergen-free variants), which is why `dish_key` keeps it.
- **`recipe_code`** is kept per offering where a source has it (from 2026-09-15). It is not the identity: nothing before that date has one, and within Fall 2026 it maps one-to-one to names for 1,255 of 1,261 codes.
- One name can hide several recipes, and one dish can have several names. §6 handles the first openly (a dish whose ingredient lists disagree is labelled `varies`). Reviewed merges or splits, if the owner wants them, are an annotation variable keyed by `dish_key` (§7), never a change to `dish_key`.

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
| `is_vegetarian`, `is_vegan`, `is_gluten_free`, `is_halal` | BOOLEAN | observed | the published tags, §3.2 semantics |
| `diet_tag_coverage` | VARCHAR | derived | how to read a non-True vegetarian/vegan tag on this row. `explicit`: the source states False. `positive_only`: Stanfood row whose foodId was first seen before 2025-01-25; a missing tag is very likely False (99% of official vegetarian/vegan tags present). `none`: a later Stanfood foodId, or kevintran; a missing tag means unknown |
| `attributes_as_of` | DATE | derived | `captured_on` if known, else `date`. For Stanfood rows it is 2026-11-01: tags, allergens and photo are that day's values, not the service date's |
| `recipe_code` | VARCHAR | observed | |
| `adjustments` | VARCHAR[] | derived | defect ids applied |

Stage 2 rules, in this order:

1. Union all `1_source_rows`.
2. Remove rows matched by an `exclude` defect (`forecast_capture`, `stanfood_evgr_artifacts`).
3. Within one source and service, if a `dish_key` repeats keep the lowest `position`.
4. For each `(date, hall, meal)`, keep **every row of the one source with the lowest priority number** and none from the others. No field of one source is copied into another's row.
5. Compute `diet_tag_coverage` (Stanfood foodId first-seen date = minimum date of that foodId over all Stanfood source rows) and `attributes_as_of`; recompute `position` as a dense rank.

`2_source_coverage.parquet`: one row per `(date, hall, meal, source)`: `n_rows`, `outcome` ∈ `selected` / `lower_priority` / `forecast` / `excluded_defect`, `defect_id`. This replaces the old `coverage.csv` and `also_in_sources`.

Expected for dates ≤ 2026-11-01 (measured): **216,069 offerings, 17,996 services, 1,520 dates, 3,272 dish keys.**

| source | offerings | services | dates |
|---|---|---|---|
| collector | 303 | 19 | 1 |
| neilmin | 16,141 | 1,012 | 47 |
| flammingfrost | 2,349 | 213 | 13 |
| kevintran | 1,468 | 143 | 8 |
| deanbarrow | 19 | 1 | 1 |
| entree_today | 21,959 | 2,571 | 874 |
| stanfood | 173,830 | 14,037 | 842 |

Later collector dates add about 325 rows per day.

### 4.4 `3_services.parquet` and `3_source_runs.parquet`

`3_services`: one row per `(date, hall, meal)` in `2_offerings`. All service-level facts and flags live here, once.

| column | type | class | meaning |
|---|---|---|---|
| `date`, `hall`, `meal` | | observed | key |
| `source`, `source_tier` | VARCHAR, INTEGER | derived | kept source and its tier (1 official site, 2 entree.today, 3 Stanfood) |
| `source_run_length` | INTEGER | derived | number of consecutive services of this hall × meal (in date order) that share this service's `source_tier`. Small values mark the short switch windows |
| `other_sources` | VARCHAR[] | derived | sources with outcome `lower_priority` for this service |
| `n_offerings`, `n_placeholders` | INTEGER | derived / inferred | counts (`n_placeholders` uses `is_placeholder`, §4.5) |
| `weekday`, `is_weekend` | VARCHAR, BOOLEAN | derived | |
| `term`, `term_start` | VARCHAR, DATE | derived | `common.term()`: `'2025 Fall'` etc. Winter Jan 1–Mar 25, Spring Mar 26–Jun 15, Summer Jun 16–Sep 14, Fall Sep 15–Dec 31. These are fixed approximations of the academic calendar, the same ones the EDA used |
| `listing_era` | VARCHAR | annotated | `E0`…`E3` from `listing_eras.csv` by date |
| `schedule_period` | VARCHAR | annotated | `academic_year` / `summer` / `break`, from `calendar_periods.csv` by date |
| `schedule_status` | VARCHAR | annotated | `scheduled` / `unscheduled` / `weekend_breakfast` / `unknown`, from `hall_schedule.csv` |
| `schedule_basis`, `schedule_confidence` | VARCHAR | annotated | `basis` and `confidence` of the schedule row that decided the status; NULL when no row matched |
| `meal_label_suspect` | BOOLEAN | inferred | Stanfood hall-day whose meal labels look wrong; False for other sources |
| `is_fragment` | BOOLEAN | derived | `n_offerings <= 3` |
| `in_default_scope` | BOOLEAN | annotated | `schedule_status <> 'unscheduled' AND NOT is_fragment`. `unknown` stays in scope: a service is dropped only when a schedule row says the hall did not serve it. One shared default filter for EDA and exports; a table that uses a different filter says so in its header |

**Source switches.** `3_source_runs.parquet` is the documented list of switch windows: one row per run, `hall, meal, source_tier, sources (VARCHAR[]), first_date, last_date, n_services`. Measured: 258 runs; 164 of them are shorter than 28 services and together hold 699 services (3.9%).

| where the short runs are | tier | runs | services |
|---|---|---|---|
| 2025-03-17 → 03-29, FlammingFrost | 1 | 22 | 213 |
| 2025-05-06 → 05-26, kevintran same-day dates (Lunch, Dinner) | 1 | 72 | 143 |
| the Stanfood days between those kevintran dates | 3 | 56 | 277 |
| 2026-02-15, Deanbarrow | 1 | 1 | 1 |
| Fall 2026, halls with interleaved Stanfood-only services (10 runs, 62 services); three one-service Stanfood runs in 2024-08 | 1 and 3 | 13 | 65 |

The two long-lived switches are Arrillaga tier 2 → 3 on 2024-12-13 and every hall tier 3 → 1 on 2026-09-15. An analysis that wants one field regime per series filters on `source_tier` or on `source_run_length >= 28`; §3.5 gives the size of the step.

**`listing_eras.csv`** (`era, start, end, change, evidence`). These are the dates on which the official site began listing generic station items, which changes menu length and every share (EDA §2.9).

| era | from | to | what the site started listing |
|---|---|---|---|
| E0 | (start) | 2024-06-23 | baseline |
| E1 | 2024-06-24 | 2025-09-19 | Panini Station; pasta staples daily |
| E2 | 2025-09-20 | 2026-01-28 | Composed Salad, Soup of the Day, Seasonal Vegetable Board, Grilled Chicken, Burger Bar, Grilled Vegan Option, Handmade Pizza |
| E3 | 2026-01-29 | (open) | Craveable Grains, Flavor Forward Legumes |

**The hall schedule** is two curated files. The owner's statement that shapes them: "Summer hours are often different from during the school year, and different subsets of the dining halls are open at different times." So the schedule is stated per period, and where nothing is stated the answer is `unknown`, never the academic-year pattern.

**`calendar_periods.csv`** (`period, start, end, label, basis, evidence`): the date ranges that are not the academic year. `period` ∈ `summer`, `break`. A date inside no row is `academic_year`. Seed: five rows, the summers of 2022–2026, each June 16 → September 14 (the same approximation `term()` uses), `basis = approximation`. No break rows yet.

**`hall_schedule.csv`** (`hall, day_type, meal, valid_from, valid_to, period, status, basis, confidence, evidence`):
- `day_type` ∈ `weekday`, `weekend`. `period` ∈ `academic_year`, `summer`, `break`. Blank `valid_from` / `valid_to` = open-ended.
- `status` ∈ `served`, `not_served`, `unknown`.
- `basis` ∈ `documented` (a published hours page), `menu_cadence` (inferred from when menus appear), `owner_report`. `confidence` ∈ `high`, `medium`, `low`.
- These are the columns of the table a separate research agent is preparing (`docs/research/04-hall-schedule-proposed.csv`, report `docs/research/04-hall-schedules.md`). **The builder seeds the file with the 59 rows below and replaces them with the researched table when it lands**, together with the summer and break dates the report gives for `calendar_periods.csv`. No code changes with that swap.

Seed, academic-year rows only (59 rows; one per hall × day type × meal, plus the date splits). There are no summer or break rows, so every summer service is `unknown` for now.

| halls | day type | meals | valid | status | basis | confidence |
|---|---|---|---|---|---|---|
| Arrillaga, Florence Moore, Lakeside, Ricker, Stern, Wilbur | weekday | Breakfast, Lunch, Dinner | always | served | documented | high |
| same six | weekend | Lunch (brunch), Dinner | always | served | documented | high |
| same six | weekend | Breakfast | always | not_served | documented | high |
| Branner | weekday | Lunch, Dinner | always | served | documented | high |
| Branner | weekday Breakfast; weekend, all meals | | always | not_served | documented | high |
| Gerhard Casper | weekday | Lunch, Dinner | always | served | documented | high |
| Gerhard Casper | weekday | Breakfast | through academic year 2024-25 | served | owner_report | medium |
| Gerhard Casper | weekday | Breakfast | from academic year 2025-26 | not_served | owner_report | medium |
| Gerhard Casper | weekend | Lunch, Dinner | through academic year 2024-25 | served | owner_report | low ⚑ |
| Gerhard Casper | weekend | Breakfast | through academic year 2024-25 | unknown | owner_report | low ⚑ |
| Gerhard Casper | weekend | all meals | from academic year 2025-26 | not_served | owner_report | low ⚑ |
| EVGR | weekday | Dinner | always | served | documented | low ⚑ |
| EVGR | weekday | Lunch | through academic year 2024-25 | served | documented | low ⚑ |
| EVGR | weekday | Lunch | from academic year 2025-26 | unknown | — | low ⚑ |
| EVGR | weekday Breakfast; weekend, all meals | | always | not_served | documented | low ⚑ |

- "Through academic year 2024-25" is written `valid_to = 2025-06-15`, and "from academic year 2025-26" `valid_from = 2025-09-15`. These are the calendar's period boundaries, not known cutoff dates. The summer between belongs to the `summer` period and is `unknown`.
- **Casper breakfast** (owner, 2026-11-10): 2024-25 was the last academic year Casper served breakfast; it did not in 2025-26. The owner does not know the exact date and is unsure whether Casper was open in summer. The `evidence` cell says exactly that. The Casper weekend rows come from the owner's earlier report (2026-11-01, the old `hours_overrides.csv`).
- **EVGR**: the owner does not know. Every EVGR row is `confidence = low` until the research lands. In practice only Dinner and pre-2025 Lunch matter: EVGR has no real menu data after 2025-06-22 (§3.3).
- **Summers**: no rows. Arrillaga's Stanfood-sourced summer services of 2025 and 2026 (7 and 13 dates in the old table) are treated as real, as the owner asked: they are `unknown`, and `unknown` is in the default scope.
- `documented` rows cite the data directory's `research/08-hours-history.md` (archived R&DE hours pages; no capture between 2025-06-13 and 2025-10-10).

**`schedule_status`**, per service:
1. `schedule_period` = the `calendar_periods` row containing the date, else `academic_year`.
2. Find the schedule rows with the same hall, day type, meal and period whose date range contains the date. More than one → the build fails (overlapping rows). None → `unknown`.
3. `served` → `scheduled`. `unknown` → `unknown`. `not_served` → `unscheduled`, except a weekend Breakfast at a hall whose weekend Lunch is `scheduled` that date → `weekend_breakfast` (brunch may be filed under Breakfast; not verifiable).

The column says what the published schedule implies. It does not claim a hall was open on a given day.

Measured with the seed against the old `service_validity` on its 18,170 services:

| new `schedule_status` | services | old flags they carried |
|---|---|---|
| `scheduled` | 13,445 | 12,906 `ok`, 534 `unknown_no_hours_for_period`, 5 `outside_published_hours` (opening-day breakfasts, 2026-09-15) |
| `unscheduled` | 723 | 489 `hall_closed_per_hours`, 234 `outside_published_hours` |
| `weekend_breakfast` | 1,090 | 1,066 `weekend_breakfast_likely_brunch`, 22 unknown, 2 `ok` |
| `unknown` | 2,912 | 2,841 summer services on 438 dates (old: 1,674 `ok`, 1,004 unknown, 139 weekend breakfast, 20 closed, 4 outside); 67 Casper weekend breakfasts; 4 EVGR lunches in 2026 |

No academic-year service that the old pipeline called closed or outside hours is `scheduled` except the five opening-day breakfasts, and none it called `ok` is `unscheduled`. The 2,912 `unknown` shrink as researched summer and break rows arrive.

**`meal_label_suspect`** (replaces the old staple-word heuristic, which found 37 of 404 cases):
1. Meal profile: over non-forecast source rows of tiers 1 and 2, for each `dish_key` with ≥ 5 rows, `p_breakfast` = share listed at Breakfast. `breakfast_only` if ≥ 0.9, `never_breakfast` if ≤ 0.1.
2. For each Stanfood `(date, hall)` that has a Breakfast service in the Stanfood source rows: count its `never_breakfast` dishes (`n_nb`) and `breakfast_only` dishes (`n_bf`).
3. The hall-day is suspect if `n_nb >= 3 AND n_nb > n_bf`. Every Stanfood-sourced service of that hall-day gets `meal_label_suspect = True` (on a rotated day all three labels are wrong).

Measured with a three-source profile: 979 profiled names; 490 suspect hall-days (403 on weekdays, the first on 2025-04-07; 87 on weekends); about 1,250 services flagged. These move slightly with the profile. The thresholds 5 / 0.9 / 0.1 / 3 are constants in `services.py`.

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
| `seen_in_official` | BOOLEAN | derived | appears in any tier-1 or tier-2 source row (kept or not) |
| `n_ingredient_lists` | INTEGER | derived | distinct ingredient strings seen for this name in any source row; 0 = none |
| `recipe_codes` | VARCHAR[] | observed | distinct codes seen with this name |
| `stanfood_first_seen` | DATE | derived | first date of its Stanfood foodId(s) |
| `photo_url` | VARCHAR | observed | Stanfood photo, if any. **Build tables only** (owner decision): never on the `menu` view, never exported (§8.3) |
| `is_placeholder` | BOOLEAN | inferred | `dish_name` matches the pattern below (the old pipeline's, unchanged). Measured: 21 names, about 15,800 offerings |
| `ever_always_on` | BOOLEAN | derived | True in at least one cell of `4_dish_presence` |

```python
PLACEHOLDER = r"(?i)^\s*(?:chef'?s'?\s+choice|assorted\b|seasonal fruit\b|allergy[- ]friendly items|please refer|to be announced|tba\b|menu coming soon)"
```

### 4.6 `4_dish_presence.parquet` — always-on items

The representation of station items and staples. It is a count, not a curated list, and it is specific to hall, term and meal, so it follows the listing changes by itself.

One row per `(dish_key, hall, term, meal)` that occurs: `n_services_listed`, `n_services` (services of that hall, term and meal in `3_services`), `share`, `is_always_on` = `n_services >= 20 AND share >= 0.5`. All `derived`.

Measured: about 1,490 always-on cells over 55 names, covering 41.8% of offerings (about 22% of offerings per term in 2022–23, 48–55% from Fall 2025). The names are the expected ones (Seasonal Steamed Vegetables, Performance Bar, Penne Pasta (Gluten-Free), Panini Station, Composed Salad, Scrambled Eggs, Steel Cut Oatmeal …).

An analysis accounts for the listing changes by (a) splitting or labelling by `listing_era`, and (b) computing with and without `is_always_on` rows. Both columns are on the `menu` view. A human-reviewed "station / dish / condiment" label, if wanted, is an annotation variable (§7).

### 4.7 Views (`common.connect()`)

In-memory DuckDB with read-only views over `data/build/`: `source_rows` (union of stage 1), `offerings`, `source_coverage`, `services`, `source_runs`, `dishes`, `dish_presence`, `collector_slots`, `annotations`, `diet_lists`, `diet_dishes`, `diet_offerings`, and

**`menu`** = `offerings` ⋈ `services` (date, hall, meal) ⋈ `dishes` (dish_key) ⟕ `dish_presence` (dish_key, hall, term, meal) ⟕ `diet_offerings` (offering key): every offering column, plus `source_tier, source_run_length, weekday, is_weekend, term, term_start, listing_era, schedule_period, schedule_status, schedule_basis, schedule_confidence, meal_label_suspect, is_fragment, in_default_scope`, plus `dish_base_key, name_marker, is_placeholder, seen_in_official`, plus `is_always_on` (False when no presence row), plus the diet columns of §6.7, plus `<variable>` and `<variable>_method` for each active generic annotation variable (§7). `photo_url` is not on this view. Exports and EDA scripts query `menu`.

### 4.8 Dropped from the old 59 columns

`description` (empty), `is_kosher` (6 True rows in all sources), `diet_flags` (duplicate of the booleans), `has_allergen_data` (= `allergens IS NOT NULL`), `meal_raw`/`hall_raw` (kept in `source_rows` only), `dish_order` (→ `position`), `item_id_kind`, `provisional` (forecasts are not in the table), `quality_note` (→ `adjustments` + flags), `source_priority`, `source_detail`, `also_in_sources`, `snapshot_time`, `source_ref` (→ `source_file` in `source_rows`), `weekday` on rows (→ services), `food_id` (→ `source_rows`), `enriched_from`, `official_match`, `official_reference_day`, `service_validity`, `validity_source`, `placeholder_like`, `service_placeholder_share`, and all 20 classifier, name-model and drift columns (replaced by §6).

## 5. The old pipeline, item by item

| old item | verdict | reason |
|---|---|---|
| Adapter registry, pandas `normalize()` | **rewritten** | seven plain modules writing one explicit schema |
| Fuzzy hall matching (substring search) | **rewritten** | exact alias table; an unknown label fails |
| Whole-service choice by source priority | **kept** (rule), rewritten in SQL | simple and explainable; no dish-level merging |
| Allergen/halal enrichment of entree rows from Stanfood | **dropped** | copies a November-2026 snapshot into official rows (EDA P4); breaks "one source per service" |
| `provisional` rows in the table | **dropped** | forecasts differ from served menus (EDA P2, §3.5); they stay in `source_rows` and `collector_slots` |
| entree.today date shift; halal "silent date" rule; kevintran flags treated as not reported | **kept** | as defects `entree_date_minus_1`, `halal_not_emitted`, `kevintran_veg_flags` |
| maleeka SQL tokenizer; matmat202 and mayahg git-history adapters; `mine_git_history.py` | **dropped** | §3.1 |
| Placeholder detection | **kept** (same pattern), renamed `is_placeholder`, moved to `dishes` | `service_placeholder_share` dropped; counts are on `services` |
| Service validity from `hours.csv` (nearest capture run in the same quarter), NeilMin config, matmat202 hours, overrides | **rewritten** as the curated `hall_schedule.csv` + `calendar_periods.csv` | The old algorithm is about 150 lines over a 997-row scraped table with capture gaps, and it applied one weekly pattern to summers. The curated table reproduces its definite academic-year answers (§4.4), states summers and breaks separately, says `unknown` where nothing is established, and carries basis and confidence per row. The override facts become rows with their evidence |
| `validate_stanfood.py` (per-row classes A/B1/B2/C/D/U), `official_match`, `official_reference_day` | **rewritten** as `checks/stanfood_agreement.py`, not part of the build | Reports same-service agreement by month, hall and meal, and the tag confusion by foodId cohort (EDA §3.2–3.3) from `1_source_rows`, plus maleeka from the old `all_source_rows.parquet`. Per-row columns dropped; `dishes.seen_in_official` covers the one filter people used |
| Stanfood rotation heuristic (breakfast staples under Lunch) | **rewritten** as `meal_label_suspect` | old rule flagged 37 of 404 affected weekday breakfasts |
| `coverage.csv`, `gaps_by_hall.csv`, README auto-section | **rewritten / dropped** | `2_source_coverage`; gaps are one query in `tools/eda/02`; the catalog and `compare_to_old` report replace the generated README |
| `dishes.csv` (133 MiB) | **dropped** | Parquet only |
| Diet classifier: 132-rule lexicon with overrides, contexts and deferral; ingredient borrowing by nearest date; confidence constants | **replaced** by §6 | A rule engine is hard to grade. §6 is two tables (ingredient → animal-source categories; dish review verdicts) and a three-line roll-up. Its parsing idea (top-level split, nested sub-lists) and its "unknown is a valid answer" stance are kept |
| Dish-name model (`train_name_model.py`, `models/`) | **dropped** | its job (dishes with no ingredient list) is done by the review pass of §6.6 with a written justification per dish |
| `label_conflict`, `label_missed`, conflict review CSV | **rewritten** as `diet_conflict` + `conflicts_for_owner.csv` (§6.8) | the old reviewed list (10 mislabeled dishes) is a check: those dishes must appear in the new conflict file |
| 267-dish gold set, 192 unit tests | **kept as checks** (§6.10) | regression evidence, with its limits stated |
| Diet drift (`diet_drift.py`, 70 events) | **dropped as a module**; its substance is the `varies` label and the per-list table of §6.5 | a date-ordered drift report is one query over `5_diet_lists` if a recipe-change question is chosen |

## 6. Diet labels (replaces the old classifier)

Owner's plan, with the coordinator's constraints, made concrete. The result is three readable tables and no rule engine:

1. **`ingredient_terms`** — one row per ingredient term: which animal-source categories it contains. Filled first by lookup in a public database, then by a model for the rest, each row with its method and justification.
2. **`dish_review`** — one row per dish that the deterministic path cannot settle: a reviewer's verdict with a justification. Filled by a model, blind to the published tags.
3. **`owner_decisions`** — the owner's hand confirmations of conflicts.

The build reads these committed files and never calls a model. With none of them present it still runs: every label is `unknown` and the worklists say what to annotate.

### 6.1 What I changed from the plan as given, and why

| change | reason |
|---|---|
| Finer meat categories (`beef`, `pork`, `other_red_meat`, `meat_unspecified` instead of one "red meat") | the halal check needs pork by itself, and a later "which kind of meat" question needs species |
| A term maps to a **set** `contains` plus a second set `may_contain`, not to one category | "Caesar dressing" contains egg, dairy and fish; "broth" contains nothing for certain and may contain three things. One-category-per-term would force a wrong choice |
| Lookup is **exact whole-term match only** (plus plural folding). No head-word or substring matching. Terms with an analogue or negation marker skip the lookup and go to the model as whole strings | measured: this is where lookups fail ("vegan butter", "No Chicken base"), while exact matching already gets "peanut butter", "coconut milk" and "oyster mushrooms" right because the database has those entries |
| Open Food Facts' **additives** taxonomy is used alongside its ingredients taxonomy; **USDA FDC is not used** | measured in §6.3: additives add 109 terms; FDC matches 6.8% of the unresolved terms and its food categories ("Soups, Sauces, and Gravies", "Fats and Oils") do not determine animal content |
| The reviewer sees neither the published tags **nor the trigger codes nor the ingredient-derived label** | a trigger named "tag conflict" would leak the tag, and the derived label would anchor the review the same way |
| When the ingredient-derived label and the review disagree, the final label is the **more restrictive** of the two and the dish goes to the owner | neither is silently trusted; a false "vegetarian" is the worse error |
| A dish with disagreeing ingredient lists is labelled `varies` and is **not** sent to the reviewer to pick one | the lists are evidence that the kitchen alternates recipes; a model cannot know which was served on a date. Allergen codes on the row narrow the choice where they can (§6.5) |
| No self-reported confidence from the model | repeated-run agreement (§6.10) is the reliability measure. The API accepts no sampling parameters on this model, so a run cannot be made repeatable by setting temperature |
| An explicit published tag is the **last** fallback for the final label when nothing else exists | official rows state True/False; using that only when lists and review are silent adds coverage without letting tags decide conflicts |
| No kosher check | the sources carry 6 kosher tags in total and the column is dropped (§4.8). The halal check is specified (§6.8); a kosher check would be the same three lines if a tag column ever exists |

### 6.2 Categories and policy

`data/annotations/diet/categories.csv` (`category, kind, definition`):

| category | kind | includes |
|---|---|---|
| `beef` | meat | cattle meat, veal, tallow, beef stock or base |
| `pork` | meat | pig meat, ham, bacon, lard, pork stock |
| `other_red_meat` | meat | lamb, mutton, goat, game |
| `meat_unspecified` | meat | meat whose species the term does not give (sausage, meatballs, deli meats, meat stock) |
| `poultry` | meat | chicken, turkey, duck, their fat, stock or base |
| `fish` | meat | finfish and products made from them (anchovy, fish sauce, bonito, Worcestershire sauce) |
| `shellfish` | meat | crustaceans and molluscs and products made from them |
| `other_animal` | meat | animal-derived, none of the above: gelatin, collagen, carmine, animal rennet, shellac, isinglass, unspecified animal fat |
| `dairy` | animal product | milk and anything made from it |
| `egg` | animal product | eggs and foods defined by them (mayonnaise, aioli, egg noodles) |
| `honey` | animal product | honey and other bee products |

Everything else (plant, fungal, mineral, microbial, synthetic, water, salt) is the empty set. "kind = meat" means "makes a dish not vegetarian".

`policy_class` (optional, one per term) marks terms whose status is a convention rather than a fact: `cheese` (rennet unknown), `refined_sugar` (bone char), `natural_flavor`, `mono_diglycerides`, `other_additive` (L-cysteine, vitamin D3, lactic acid, stearates), `alcohol` (wine, beer, mirin, liquor; used only by the halal check).

`data/annotations/diet/policy.csv` (`key, value, options, meaning`) — the switchable conventions. Defaults are the old pipeline's:

| key | default | meaning |
|---|---|---|
| `cheese_is_vegetarian` | `yes` | cheeses count as vegetarian although some use animal rennet. `unknown` or `no` makes every `cheese` term ambiguous or non-vegetarian |
| `refined_sugar_is_vegan` | `yes` | sugar counts as vegan |
| `natural_flavor_is_vegan` | `yes` | natural flavors count as vegan and vegetarian |
| `mono_diglycerides_is_vegan` | `yes` | |
| `other_additive_is_vegan` | `yes` | |
| `honey_is_vegan` | `no` | honey is not vegan |

⚑ These are the owner's to set (§12). Changing a value changes labels on the next build with no re-annotation.

**The roll-up rule**, for one ingredient list (the union `C` of `contains` over its terms, the union `M` of `may_contain`, after applying policy):

```
vegetarian = 'no'      if C has any category of kind meat
           = 'unknown' if a term is unclassified, or M has any category of kind meat
           = 'yes'     otherwise
vegan      = 'no'      if vegetarian = 'no', or C has dairy, egg, or (honey and honey_is_vegan = no)
           = 'unknown' if vegetarian = 'unknown', or a term is unclassified, or M is not empty
           = 'yes'     otherwise
```

"yes" means "the list names nothing that contradicts it". It is as good as the list.

### 6.3 Seed database: Open Food Facts (measured)

Source: `openfoodfacts/openfoodfacts-server`, files `taxonomies/food/ingredients.txt` and `taxonomies/additives.txt`, licence **ODbL 1.0**. Downloaded 2026-11-10 from `main` (latest commit touching the ingredients file: `0e703e0f4ee7633c5b5b8754fa938c99d31364f3`, 2026-11-09). SHA-256: ingredients `f4421d37be722b2cf03bcc4ed9476d5bf10252e99828abf83ee966710cc0c829` (3.1 MB), additives `049ba5e1bfe9bbaae9cef339b2cc71ea2cbf6c1df12e2ed8af6f4da831de4b18` (1.1 MB).

What it is: 4,967 ingredient nodes with English names (7,266 names and synonyms) and 742 additive nodes (2,166 names). `vegan:en` / `vegetarian:en` (yes / no / maybe) are set directly on 235 / 238 ingredient nodes and 546 additive nodes and inherited through `< en:parent` lines. Resolved over ingredient nodes: 2,688 yes/yes, 740 no/no, 264 vegetarian-not-vegan, 983 with a `maybe`, 286 with nothing.

How it is used:
- **Flattening** (`annotate/seed_off.py`, a separate step): parse blocks; resolve each property as the node's own value, else the most restrictive value among its parents (`no` > `maybe` > `yes`), recursively; write one row per English name or synonym.
- **Category** comes from the node's ancestors, not from the yes/no flags, through a 24-row anchor table committed with the script: a node at or under `en:pork`, `en:pork meat`, `en:pork fat` → `pork`; `en:beef`, `en:veal` → `beef`; `en:sheep` → `other_red_meat`; `en:meat` → `meat_unspecified`; `en:poultry` → `poultry`; `en:fish` → `fish`; `en:shellfish`, `en:crustacean`, `en:mollusc` → `shellfish`; `en:egg` → `egg`; `en:honey` → `honey`; `en:dairy`, `en:milk`, `en:milk proteins`, `en:cheese`, `en:butter`, `en:cream`, `en:whey` → `dairy` (and `policy_class = cheese` under `en:cheese`); `en:gelatin`, `en:animal fat`, `en:animal` → `other_animal`. The nearest anchor wins.
- A node with no anchor is accepted as "contains nothing" only if it resolves to vegetarian = yes and vegan = yes (or, for additives, vegan = yes). A node under `en:sugar` is accepted as plant with `policy_class = refined_sugar`.
- **Anything else that matches (a `maybe`, or no property) is not accepted from the lookup** and goes to the model.
- Matching: normalize both sides (NFKD accents stripped, lower-case, `&` → `and`, non-alphanumerics → space) and compare whole terms; then once more with the last word's plural folded. Nothing else. A term containing a marker (`vegan`, `vegetarian`, `plant-based/-forward/-powered`, `meatless`, `beyond`, `impossible`, `dairy-free`, `egg-free`, `non-dairy`, `imitation`, `substitute`, `style`, `flavor`, `free`, `no `, quotation marks, ` or `) skips the lookup.

Measured coverage:

| unit | distinct | resolved by lookup | share of distinct | share of occurrences |
|---|---|---|---|---|
| the 2,622 ingredient heads of the EDA (ingredients taxonomy only) | 2,622 | 856 | 32.6% | 64.8% |
| leaf terms of the §6.4 parser, seven sources (ingredients + additives) | 2,656 | 976 (867 + 109) | 36.7% | 73.0% |

Of the 2,656 leaf terms, 149 match a node that is only `maybe` (6.2% of occurrences) and 1,531 match nothing (20.8%). Resolved terms by category: 810 contain nothing, 28 sugar, 60 dairy (30 of them cheese), 14 egg, 13 poultry, 13 fish, 12 shellfish, 8 beef, 8 pork, 4 unspecified meat, 2 other red meat, 3 other animal, 1 honey.

So the database settles about a third of the vocabulary and three quarters of all ingredient mentions, and **1,680 terms go to the model**. They are concentrated: 128 of them carry 80% of the unresolved occurrences; 404 occur once. The largest are kitchen phrases no database has: "canola/olive oil blend" (12,414 occurrences), "seasonal vegetables", "pasta", "baked chicken", "natural flavors", "marinara sauce", "hummus", "vegetable soup base".

**USDA FoodData Central, not used.** Tested with SR Legacy (7,793 foods) and generous key forms ("Oil, canola" → "canola oil"): 115 of the 1,680 unresolved terms match (6.8%; 9.9% of unresolved occurrences), and the matched food category does not answer the question ("mayonnaise" → Fats and Oils; "pasta" → Cereal Grains and Pasta; "Worcestershire sauce" → Soups, Sauces, and Gravies).

**Vendoring.** `uv run tools/pipeline/annotate/seed_off.py` downloads the two files from `raw.githubusercontent.com` at a commit hash given on the command line, checks the SHA-256 values recorded in `data/annotations/diet/seed/SOURCE.md`, and writes `data/annotations/diet/seed/off_terms.csv` (`name_norm, off_id, taxonomy, vegetarian, vegan, anchor, contains, policy_class`; about 9,400 rows, well under 1 MB). The flat CSV and `SOURCE.md` (URL, commit, hashes, retrieval date, licence, the attribution line "Ingredient taxonomy © Open Food Facts contributors, ODbL 1.0") are committed; the raw taxonomy files are not. The CSV is a derived database, so it stays under ODbL; the catalog repeats the attribution. This is the only script in the repo that touches the network and `build.py` never runs it.

### 6.4 Parsing ingredient strings (`diet.py`, about 40 lines)

1. Split the string on `,` and `;` that are outside brackets `() [] {}`. Unbalanced brackets are tolerated.
2. For each item: drop a leading label up to 40 characters ending in `:` ("contains 2% or less of:", "filling:"). Trim spaces and trailing periods.
3. **Compound items.** If the item has a bracket whose content has two or more top-level parts, it is a sub-ingredient list: recurse into the parts and ignore the head. ("buttermilk fried chicken (chicken, flour, salt …)" is judged by its children; "chicken seasoning (garlic, salt, onion)" is spices.) Otherwise the bracket is a qualifier and the whole item, bracket included, is one term ("penne pasta (gluten-free)", "mayonnaise (vegan)").
4. The resulting leaf terms, lower-cased with whitespace collapsed, are looked up in `ingredient_terms` by their normalized form.

No word lists, no overrides. Fragments that are not ingredients ("this includes garlic", "see packaging") become terms like any other and are marked `is_ingredient = false` in the table.

`5_diet_lists.parquet`: one row per distinct `(dish_key, ingredients)` pair seen in any source row: `n_rows, first_date, last_date, sources, n_terms, terms (VARCHAR[]), n_unclassified, contains (VARCHAR[]), may_contain (VARCHAR[]), policy_classes (VARCHAR[]), list_vegetarian, list_vegan`. Measured: 2,957 distinct strings, 3,042 (dish, list) pairs over 2,158 dishes.

### 6.5 Three evidence levels

The unit that matters is the dish, and most offerings have no list of their own. Measured on the expected unified table (216,069 offerings, 3,272 dishes):

| level | condition | offerings | dishes |
|---|---|---|---|
| 1 `own_list` | the offering's own row has an ingredient list | 41,370 (19.1%) | — |
| 2 `dish_lists` | no own list, but the same `dish_key` has a list in some source row (any source, any date, forecasts included) | 161,844 (74.9%) | 2,157 dishes have a list somewhere |
| 3 `no_list` | no list for this dish anywhere | 12,855 (5.9%) | 1,115 |

The **deterministic label** (`det_vegetarian`, `det_vegan`, each `yes` / `no` / `unknown` / `varies`, with `det_basis`):

- **Level 1**: the roll-up of the row's own list. `det_basis = own_list`.
- **Level 2**: take every distinct list of the dish (`5_diet_lists`).
  - If the row has observed allergens, first drop lists that the allergens contradict: a list that contains dairy / egg / fish / shellfish while the row's allergens lack `MILK` / `EGG` / `FISH` / `SHELLFISH`, or a fully classified list without that category while the row declares the code. (For Stanfood rows the allergens are the November-2026 snapshot; the filter only narrows among lists that were actually observed.) If no list survives, use all lists.
  - If the remaining lists give one label → that label, `det_basis = dish_lists`. If they give both `yes` and `no` → **`varies`**, `det_basis = dish_lists`; nothing is resolved silently. If they differ only because one is `unknown` → `unknown` (owner's decision, 2026-11-10: measured after the ingredient pass, 7,327 of 7,878 `varies` offerings were a `yes` list beside an unclassifiable one, which is not recipe variation; the dish review or the published tag may then settle the label).
- **Level 3, and any row with observed allergens**: `MILK` or `EGG` → `det_vegan = no`; `FISH` or `SHELLFISH` → `det_vegetarian = no` and `det_vegan = no`; `det_basis = allergens` when this is the only evidence. Otherwise `unknown`, `det_basis = none`. Allergen codes never produce a "yes".

Measured: 638 dishes have more than one distinct list string. With lookup-only categories, the lists of 131 dishes differ in animal categories and 105 differ in level; the old classifier, with every term classified, found 29. Expect the count of `varies` dishes between those two numbers once the ingredient table is full.

`det_contains` (VARCHAR[]) carries the union of categories behind the label, which is what a "how much meat, of which kind" question would read.

### 6.6 Holistic review

A dish is sent to the reviewer when any trigger fires. Triggers are computed by `diet.py`, stored in `5_diet_dishes.triggers`, and never shown to the reviewer.

| trigger | fires when | size (measured or proxy) |
|---|---|---|
| `no_list` | the dish has no ingredient list anywhere. This is the review's main job | 1,115 dishes (measured) |
| `ambiguous_ingredient` | after the ingredient table is applied, some list of the dish has an unclassified term or a relevant `may_contain` | proxy: the old classifier left 113 dishes with lists `unknown` |
| `name_vs_ingredients` | a 1- to 3-word run of the dish name is a term in `ingredient_terms` with a category that no list of the dish contains | 183 dishes with lookup-only categories (upper bound; many are analogues such as "Beyond Beef") |
| `short_list` | every list of the dish has ≤ 2 terms | 95 dishes (measured) |
| `allergen_mismatch` | on a row with both, the allergens and the row's own list disagree about dairy, egg, fish or shellfish | 12 dish-list combinations in tier-1 rows (lookup-only) |
| `tag_conflict` | an explicit published vegetarian/vegan tag disagrees with `det_*` (tag True and label `no`, or tag False and label `yes`) | proxy: old `label_conflict` 17 dishes, `label_missed` 89 dishes |

Expected total: about 1,500–1,650 dishes, roughly half of all dish names. `varies` is not a trigger (§6.1).

**What the reviewer sees**, one JSON object per dish in the worklist: `dish_key`, `dish_name`, `halls`, `meals`, `n_offerings`, `first_date`, `last_date`, `ingredient_lists` (up to three distinct lists, most frequent first, each with its row count), `allergen_sets` (the distinct observed allergen lists with row counts, each marked `official` or `stanfood_snapshot`). **Not included**: published diet tags, the deterministic label, triggers, anything from the old classifier.

**What it returns**, justification first: `justification` (one or two sentences), `contains` (categories it believes the dish contains), `vegetarian` and `vegan` (`yes` / `no` / `cannot_tell`), `list_problem` (`none` / `incomplete` / `contradicts_name` / `other`).

Its verdict is stored in `dish_review` and overwrites nothing.

### 6.7 Columns and the precedence rule

`5_diet_dishes.parquet`, one row per `dish_key`: `evidence` (`has_lists` / `no_list`), `n_lists`, `list_labels_agree` (BOOLEAN), `triggers` (VARCHAR[]), `review_vegetarian`, `review_vegan`, `review_contains`, `review_justification`, `review_method`, `owner_vegetarian`, `owner_vegan`.

`5_diet_offerings.parquet`, one row per offering, joined onto `menu`:

| column | class | meaning |
|---|---|---|
| `is_vegetarian`, `is_vegan` (already on `offerings`) | observed | the published tags, untouched |
| `diet_evidence_level` | derived | `own_list` / `dish_lists` / `no_list` |
| `det_vegetarian`, `det_vegan`, `det_basis`, `det_contains` | inferred | §6.5 |
| `review_vegetarian`, `review_vegan` | inferred | the dish's review verdict, NULL if not reviewed |
| `final_vegetarian`, `final_vegan` | inferred | `yes` / `no` / `varies` / `unknown`, by the rule below |
| `final_vegetarian_basis`, `final_vegan_basis` | derived | `owner` / `own_list` / `dish_lists` / `allergens` / `review` / `restrictive_of_two` / `published_tag` / `none`. One per label, because the precedence below runs separately for each and the two often rest on different evidence (as built; the first draft had a single `final_basis`). `allergens` is reported wherever the codes, not the lists, made that label `no`. The catalog lists the two labels as `diet_vegetarian` and `diet_vegan`, each with its own evidence mix. |
| `diet_conflict` | derived | VARCHAR[] of conflict codes (§6.8); `[]` if none |

**Precedence**, applied separately to vegetarian and vegan:

1. An owner decision for the dish → that value (basis `owner`). Rows with this basis are the only `annotated` ones.
2. Deterministic label `yes` or `no`, and the review is absent, `cannot_tell`, or agrees → the deterministic label (its `det_basis`).
3. Deterministic label `yes` or `no`, and the review says the opposite → `no` (`restrictive_of_two`), with a conflict.
4. Deterministic label `varies` → `varies`.
5. Deterministic label `unknown`, review `yes` or `no` → the review (`review`).
6. Still unknown, and the row's published tag is explicit (`diet_tag_coverage = explicit`, or the tag is True) → the tag (`published_tag`).
7. Otherwise `unknown` (`none`).

### 6.8 Conflicts and the owner's file

`diet_conflict` codes: `det_vs_review` (rule 3), `final_vs_published` (final `yes`/`no` from rules 2–5 disagrees with an explicit published tag), `allergen_mismatch`, `halal_pork` (published `is_halal` True, or "halal" in the name without a NOT HALAL marker, and `pork` in `det_contains` or `review_contains`), `halal_alcohol` (same, and a term with `policy_class = alcohol` in the row's own list), `halal_name_marker` (`is_halal` True and `name_marker = not_halal`). Halal cannot be established from ingredients; these are contradiction checks only.

Stage 5b writes `data/build/conflicts_for_owner.csv`, one row per dish × variable × conflict code: `dish_key, dish_name, variable (vegetarian | vegan | halal), conflict, published_tag, det_label, det_basis, det_contains, review_label, review_justification, example_ingredients, n_offerings, halls, first_date, last_date`. The owner rules on these rows in the labelling app (`just label-conflicts`, `tools/pipeline/annotate/label_app/`), which appends to `data/annotations/diet/owner_decisions.csv` (`dish_key, variable (vegetarian | vegan | halal), value (yes | no | varies | unknown), decided_by, date, note`). Those rows are `annotated` and take precedence 1. The ten dishes the old pipeline's review confirmed as mislabeled (Chicken Tinga Tostada tagged vegetarian, honey glazes tagged vegan, …) must appear in the conflict file; that is an acceptance check.

### 6.9 The annotation steps (explicit, outside the build)

Files, all under `data/annotations/diet/` and all committed (they are the cache):

```
categories.csv  policy.csv  owner_decisions.csv
seed/off_terms.csv  seed/SOURCE.md
ingredient_terms.v1.csv                      the ingredient table
dish_review.v1.csv                           review verdicts
prompts/ingredient.v1.md  prompts/dish_review.v1.md
runs/ingredient.v1.run1/batch_001.in.jsonl   what was sent
runs/ingredient.v1.run1/batch_001.out.jsonl  what came back, unedited
runs/dish_review.v1.run1/…
gold/ingredient_gold.v1.csv  gold/dish_gold.v1.csv  gold/old_gold_267.csv
```

**`ingredient_terms.v1.csv`** — one row per normalized term:

| column | content |
|---|---|
| `term` | normalized term (key) |
| `is_ingredient` | false for notes and fragments |
| `contains`, `may_contain` | `;`-joined categories, possibly empty; disjoint |
| `policy_class` | one of §6.2's classes or empty |
| `method` | `lookup:openfoodfacts` / `llm:claude-haiku-5-5` / `human` |
| `method_detail` | Open Food Facts node id and commit; or prompt version and run id; or annotator initials |
| `justification` | one sentence (the model's, written before its labels; for lookups, the anchor that decided, e.g. "under en:poultry") |
| `date` | date the row was produced |
| `reviewed_by` | empty unless a human checked it |

A `human` row is never replaced; a `lookup` row is replaced only by `human`; an `llm` row is replaced by `human` or by a later run under a new file version.

**Step 1, worklists.** Every build writes `data/build/worklists/ingredient_terms.todo.jsonl` (terms used by any list and absent from the table, with their occurrence counts, most frequent first) and `data/build/worklists/dish_review.todo.jsonl` (triggered dishes without a verdict, in the form of §6.6).

**Step 2, model passes.** There is no API key on this machine, so the lead runs them as in-session Claude Haiku 5.5 subagents: one subagent call per batch file, given the committed prompt followed by the batch, returning JSON Lines that the lead saves unedited as the matching `.out.jsonl`. The same files can be sent through the API from a script later (model id `claude-haiku-5-5`, one request per batch, the output schema below as a structured-output format) with no change to any file format.

| pass | worklist size | batch | batches |
|---|---|---|---|
| ingredient terms | 1,680 terms (measured; average 17 characters) | 50 terms | 34 |
| dish review | about 1,500–1,650 dishes | 25 dishes | 60–66 |
| second independent run, ingredients | 170 terms (random 10%) | 50 | 4 |
| second independent run, dishes | 160 dishes (random 10%) | 25 | 7 |

The ingredient pass runs first; the dish worklist is regenerated after its results are ingested, because `ambiguous_ingredient` and `name_vs_ingredients` depend on the table.

Output line schemas (key order is part of the schema: the justification is written before the labels):

```json
{"term": "vegetable soup base", "justification": "A soup base named as vegetable; some brands add dairy or yeast extract but nothing animal is implied by the name.", "is_ingredient": true, "contains": [], "may_contain": [], "policy_class": null}
{"dish_key": "pasta bolognese", "justification": "Bolognese is a meat sauce, normally beef and often pork; the only listed ingredient is pasta, so the list is incomplete.", "contains": ["beef"], "vegetarian": "no", "vegan": "no", "list_problem": "incomplete"}
```

**Step 3, ingest.** `uv run tools/pipeline/annotate/ingest_model_output.py <pass> <version> <run>` validates every `.out.jsonl` against its `.in.jsonl` and refuses the whole batch on any failure: valid JSON per line; the same keys in the same order; every input key answered exactly once and nothing extra; every category and enum value in the vocabulary; `contains` and `may_contain` disjoint; `is_ingredient = false` implies both sets empty; justification present and at most 400 characters. Accepted lines are appended to `ingredient_terms.v1.csv` or `dish_review.v1.csv` with `method`, prompt version, run id and date. A failed batch is re-run; nothing is hand-edited in `runs/`.

**Prompts** (committed verbatim; changing a prompt means a new version file and a new run).

`prompts/ingredient.v1.md`:

```
You are helping build a reference table for a university dining-hall data project.
Each input line is one ingredient term copied from a kitchen's published ingredient list.
For each term, say which animal-source categories it contains. The table is used to work
out which dishes are vegetarian or vegan and which kinds of meat they contain, so "the
term alone does not tell" is a useful answer and a guess is not.

Categories (use these exact words):
  beef              cattle meat, veal, tallow, beef stock or base
  pork              pig meat, ham, bacon, lard, pork stock
  other_red_meat    lamb, mutton, goat, game
  meat_unspecified  meat whose species the term does not give (sausage, meatballs, deli meats)
  poultry           chicken, turkey, duck, their fat, stock or base
  fish              finfish and products made from them (anchovy, fish sauce, bonito, Worcestershire sauce)
  shellfish         crustaceans and molluscs and products made from them
  dairy             milk and anything made from it (butter, ghee, cream, cheese, yogurt, whey, casein)
  egg               eggs and foods defined by them (mayonnaise, aioli, egg noodles)
  honey             honey and other bee products
  other_animal      animal-derived, none of the above (gelatin, collagen, carmine, animal rennet, shellac)

For each term give:
  contains      categories the term includes by its ordinary meaning. [] if none.
  may_contain   categories it could include depending on recipe or brand, when the term
                does not settle it: "broth", "soup base", "sauce", "dressing", "pasta",
                "bread", "pesto", "kimchi", "curry paste", "chocolate chips", "margarine",
                or "X or Y" where one option is animal. [] if none.
  policy_class  "cheese" for any cheese; "refined_sugar" for cane or unspecified sugar;
                "natural_flavor"; "mono_diglycerides"; "other_additive" for additives whose
                source can be animal (L-cysteine, vitamin D3, lactic acid, stearates);
                "alcohol" for wine, beer, spirits, mirin, sake; otherwise null.
  is_ingredient false if the term is not a food ingredient at all: a note, a sentence
                fragment, "see packaging", or a diet word standing alone.

Read the whole term.
- Words such as vegan, plant-based, plant-forward, meatless, dairy-free, egg-free, imitation,
  substitute, "No Chicken", "beef-style", and quotation marks around a meat or dairy word
  mean the animal product is absent: vegan butter, plant-based "beef" crumbles, No Chicken
  base and beef-style vegetable soup base contain nothing animal.
- Some plant foods only sound animal: peanut butter, coconut milk, oyster mushrooms,
  butternut squash, eggplant, cocoa butter, cream of tartar.
- A seasoning blend named after a meat (chicken seasoning, steak seasoning, poultry
  seasoning) is a spice mix: nothing animal unless the term says so.
- A prepared item named for its meat or dairy (baked chicken, pork sausage, cheddar
  cheese) contains that category.

Answer with one JSON object per input line, in the input order, nothing else. Keys in this
order: term (copied exactly), justification (one sentence, written before you decide the
labels), is_ingredient, contains, may_contain, policy_class.
```

`prompts/dish_review.v1.md`:

```
You are reviewing dishes from Stanford dining-hall menus for a data project. For each dish
you get its name, where and how often it was listed, up to three ingredient lists that
were published for it (possibly none), and the allergen codes published with it.

Decide what the dish as served most plausibly contains. Use the name, the lists and the
allergens together, and use what you know about how such dishes are made.

Things to keep in mind:
- Published ingredient lists are sometimes incomplete ("Pasta Bolognese" listed as just
  "pasta") and sometimes wrong. A list that leaves out the thing the dish is named for is
  incomplete, not evidence that the thing is absent.
- Names can mislead in the other direction. Plant-forward, plant-based, vegan, Beyond,
  Impossible, "chick'n", and quotation marks around a meat word mean a plant substitute.
  "Chicken-fried" is a breading style. Oyster mushrooms and butter beans are plants.
- Allergen codes: MILK means dairy, EGG means egg, FISH and SHELLFISH mean those. A code
  marked stanfood_snapshot was recorded in November 2026 and may not match older recipes.
- Station names (Burger Bar, Performance Bar, Pasta Station) cover several items; say what
  the station certainly includes, and use cannot_tell where it depends on the diner's choice.
- If the information does not settle a question, answer cannot_tell. That is a correct
  and useful answer.

Categories for "contains": beef, pork, other_red_meat, meat_unspecified, poultry, fish,
shellfish, dairy, egg, honey, other_animal.
Vegetarian means no meat, poultry, fish, shellfish or other_animal. Vegan means vegetarian
and no dairy, egg or honey. Treat cheese as vegetarian and sugar as vegan.

Answer with one JSON object per dish, in the input order, nothing else. Keys in this
order: dish_key (copied exactly), justification (one or two sentences, written before you
decide the labels), contains (list), vegetarian ("yes" | "no" | "cannot_tell"),
vegan ("yes" | "no" | "cannot_tell"), list_problem ("none" | "incomplete" |
"contradicts_name" | "other").
```

The last sentence of the review prompt's definitions restates the default policy; if the owner changes `policy.csv`, the review prompt is re-versioned to match.

### 6.10 Validation (`checks/diet_checks.py` → `data/build/checks/diet.md`)

1. **Old gold set as a regression check.** `gold/old_gold_267.csv` is the old pipeline's 267 hand-labelled dishes (labels and rationale copied; ingredient text is read from `1_source_rows`). Report `det_*` and `final_*` against it: precision and recall of "no", exact agreement, by stratum. Stated limits: it was labelled by an agent, not the owner, and four of its disagreements were used to tune the old lexicon, so it is a regression check and not an accuracy claim. Expectation: no gold "no" becomes "yes".
2. **Agreement with the old classifier.** Join the old `dishes.parquet` on the offering key: crosstab of old `inferred_vegetarian` / `inferred_vegan` × new `final_*`, by evidence level, and the full list of disagreeing dishes with both sides' evidence. Disagreements are read, not assumed to be errors on either side.
3. **A reference sample**, drawn with a fixed seed. **Status as of 2026-11-10 (owner's decision):** the 150 ingredient terms and the 60 `no_list` dishes are already drawn (`tools/pipeline/annotate/draw_early_samples.py`) and labelled blind by a Sonnet agent, with a justification per label (`tools/pipeline/annotate/gold_by_model.py`; files and their standing are described in `data/annotations/diet/gold/README.md`). The owner has **provisionally accepted Sonnet's labels wholesale**, hand-labelled 52 of the terms blind before that, and may upgrade items one by one in the review app. So `diet_checks.py` reports three things separately and never pools them: agreement with the owner's 52 blind hand labels (the only human-accuracy figure), agreement with the Sonnet reference labels (model-to-model agreement), and agreement with any owner-reviewed rows. The remaining dish strata are drawn by `diet_checks.py --draw-gold`, appended to the existing sample file without re-drawing it, and labelled the same way. Original design, kept for the strata definitions: a fresh sample for the owner to hand-label, drawn by `diet_checks.py --draw-gold` with a fixed seed and labelled before looking at any model output. The draw writes the two input files of the labelling app (`tools/pipeline/annotate/label_app/`, already built; its README gives the formats): `data/annotations/diet/gold/ingredient_sample.v1.jsonl` with one object per term (`term`, `n_occurrences`, `examples` — up to two ingredient lists containing the term — and `stratum`), and `data/annotations/diet/gold/dish_sample.v1.jsonl` with one object per dish in the reviewer's form of §6.6 plus `stratum`. The app hides `stratum`, shows no tags or model output, and writes `gold/ingredient_gold.v1.csv` (`term,is_ingredient,contains,may_contain,unsure,annotator,date,stratum,note`) and `gold/dish_gold.v1.csv` (`dish_key,vegetarian,vegan,contains,annotator,date,stratum,note`; values `yes`, `no`, `cannot_tell`, `varies`). Samples:
   - **150 ingredient terms**: the 50 most frequent model-classified terms, 50 random model-classified, 30 random lookup-classified (tests the Open Food Facts mapping), 20 with an analogue or negation marker.
   - **200 dishes**: 60 untriggered with lists (the deterministic path), 60 `no_list` (review only), 50 triggered with lists, 30 from the conflict file.
   - What that supports: at 95% observed accuracy, a 95% Wilson interval of 91.0–97.3% on 200 dishes and 86–98% within a stratum of 60; at 97% on 150 terms, 92–99%. Report accuracy per stratum and re-weighted to offerings (the strata are not proportional).
4. **Reliability of the model passes.** The second independent runs of §6.9 on a random 10%: report raw agreement and Cohen's κ on `contains` (as a set), `vegetarian` and `vegan`. Terms and dishes on which two runs disagree are listed for human review and are natural additions to the owner's sample.
5. **Coverage report**: share of offerings by each label's basis column and by `final_*` value, per term, so the time-varying evidence mix is visible next to any trend.

## 7. Generic annotation framework (scaffold)

For variables other than diet (cuisine, dish role, reviewed name merges). Nothing is produced until the owner names a variable. Stage 5 with no generic variables writes empty outputs and passes. §6 follows the same conventions (versioned files, method columns, justification, gold sets, immutability) with table shapes of its own.

```
data/annotations/
  variables.csv                      registry (diet's files are listed here too)
  <variable>/taxonomy.v<N>.csv       allowed values
  <variable>/labels.v<N>.csv         the annotation table
  <variable>/gold.v<N>.csv           hand-labelled check set
  <variable>/prompt.v<N>.md          instructions given to annotators or the full model prompt
```

**`variables.csv`**: `variable, key_type, active_version, status (draft | active | retired), labels_sha256, description`. `key_type` ∈ `dish_key`, `dish_base_key`, `recipe_code`, `ingredient`. Only `active` variables reach the `menu` view. A version is immutable once active: stage 5 fails if a labels file's SHA-256 differs from the registry. A change is a new version.

**`taxonomy`**: `value, definition, notes`. `unknown` and `not_applicable` are always allowed and must be listed.

**`labels`**: `key` (one row per key), `value` (in the taxonomy), `method` (`observed_from_source` / `rule` / `lookup:<database>` / `human` / `llm:<model id>`), `method_detail` (rule id; annotator initials; prompt version and run id), `inputs_seen` (`name` / `name+ingredients` / `name+allergens`), `justification`, `reviewed_by`, `review_date`, `date`.

**`gold`**: `key, value, annotator, date, stratum, rationale, second_value` (second annotator, optional). Labelled by a human before any automatic pass and never shown to it. It must include every `ever_always_on` name and a sample across frequency bands.

**Stage 5** validates all of the above, writes `5_annotations.parquet` (`variable, version, key, value, method, reviewed`), and writes `5_annotation_eval.json` per variable: number of keys; share of dish names and of offerings with a value other than `unknown`; share of offerings by `method`; accuracy against gold, per name and weighted by offerings; per-class precision and recall; agreement with `second_value`.

**Provenance class of an annotation column**: `annotated` if every label is `human` or has `reviewed_by`; otherwise `inferred`. The catalog carries the method shares so a chart can say what fraction of what it shows rests on which method.

## 8. Web delivery contract

Upstream of `public/data/` is this pipeline. Downstream (loading: `src/data/Data.ts`) is the web app. Stage 6 also writes `src/data/data-types.ts`, one row interface per table, in the format fixed by `agents/web-app-spec.md` §8, so the files and their types come from the same run and cannot drift.

### 8.1 Tables

`tools/pipeline/tables/<name>.sql`: one file per browser table, in the format already in `agents/web-app-spec.md` §7.2 — a header of `-- grain:`, `-- shape: rows|columns`, optional `-- scope:` (what is filtered), one `-- col <name> <class> <description>` per result column, then one `SELECT` over the views of §4.7, ending in `ORDER BY`. Adding a table is adding a file.

Stage 6 fails if: a result column has no `-- col` line or the reverse; a class is not one of the four; a column passed through unchanged from a view carries a different class than `schema.csv` gives it; a result has a floating column that is not rounded; the result is not ordered; any rule of §8.3 is broken.

Type mapping: `VARCHAR`, `DATE` → `string` (dates must be cast to ISO text in the SQL), integer and decimal types → `number`, `BOOLEAN` → `boolean`, `VARCHAR[]` → `string[]`. `nullable` is true only if the built data contains a NULL.

`shape: rows` → `[{col: value, …}, …]`. `shape: columns` → `{col: [values…], …}`.

Two starter tables ship with the build so the contract is exercised. They are neutral and are not design proposals; real tables follow the owner's questions.
- `coverage_by_month`: grain month × hall × source; `n_services`, `n_offerings`, `n_dates`; scope: all services.
- `listing_eras`: the four rows of `listing_eras.csv` with dates as text.

### 8.2 `public/data/catalog.json`

```json
{
  "catalog_version": 1,
  "snapshot": {
    "id": "<first 12 hex chars of inputs_sha256>",
    "inputs_sha256": "<§2.3>",
    "reference_sha256": "<sha256 over tools/pipeline/reference/*.csv, sorted by name>",
    "sources": [
      {"source": "stanfood", "tier": 3, "kind": "third_party", "priority": 7,
       "files": 967, "bytes": 0, "first_date": "2024-03-27", "last_date": "2026-11-01",
       "rows_ingested": 0, "rows_in_unified": 0,
       "name": "Stanfood", "author": "Alexander Yue", "url": "https://stanfood.live",
       "attribution": "Stanfood (https://stanfood.live) by Alexander Yue, used with permission"}
    ],
    "annotations": [
      {"variable": "diet", "files": [{"file": "ingredient_terms.v1.csv", "sha256": "", "rows": 0}],
       "class": "inferred",
       "method_share_of_offerings": {"own_list": 0.0, "dish_lists": 0.0, "review": 0.0, "published_tag": 0.0, "owner": 0.0, "none": 0.0},
       "attribution": "Ingredient taxonomy © Open Food Facts contributors, ODbL 1.0"}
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
- Every source entry has `name`, `author`, `url` and `attribution` (`author` and `url` may be null). The site builds its credit link from `name` and `url`; `attribution` is the full sentence for plain-text contexts.

### 8.3 Guarantees to the browser side

1. Every file in `public/data/` except `catalog.json` is listed in `catalog.tables`, with a matching SHA-256 and row count.
2. Every column has a type, nullability, one provenance class and a description.
3. Files change only when inputs, reference files, annotations, table SQL or pipeline code change.
4. A table name, column name or type is never changed silently: stage 6 compares with the committed catalog and prints removed or retyped columns before writing.
5. **No photo URLs** (owner decision): `photo_url` is not on the `menu` view, and stage 6 fails if any exported string contains the Stanfood storage host (`convex.cloud`) or any column is named `photo_url`.

### 8.4 Division of work with the web app (settled)

- This pipeline is the only writer of `public/data/` and of `src/data/data-types.ts` (lead's decision, 2026-11-10). `export.py` writes both in one run; `agents/web-app-spec.md` §8 fixes the format of `src/data/data-types.ts` (`<PascalName>Row` interfaces plus a `Tables` map). The file carries a header saying it is generated and must not be edited by hand.
- The web app's loader (`src/data/Data.ts`) reads `catalog.json` and the table files and nothing else. Its `Catalog` type in `src/data/Data.ts` mirrors §8.2 field for field; a change to §8.2 is a change to that type in the same commit.
- Commands are exposed through the repo's single `justfile` (owned by the lead): `data-build`, `data-test`, `data-compare`, and for the later lanes `data-check`, `data-seed-off`, `diet-ingest`, `diet-checks`. Lanes document the shortcut beside the raw command in `tools/pipeline/README.md` and do not create justfiles.

## 9. Validation of the unified tables

### 9.1 Regression against the old table (`checks/compare_to_old.py`)

`uv run tools/pipeline/checks/compare_to_old.py` reads `data/build/` and the old `data/unified/dishes.parquet` and writes `data/build/checks/compare_to_old.md`. The old table is a reference to diff against, not ground truth. Window: dates ≤ 2026-11-01. The old table's later rows are not compared: its 2026-11-02 rows were captured before that day's services and 11-03 → 11-08 are forecasts (2,399 rows). Join key `(date, hall, meal, dish_key)`.

The report has five parts.

**(a) Counts** of offerings, services and dates by source, by hall and by term, old and new side by side.

**(b) Every row placed in one category.** Expected (measured):

| side | old source → new source | rows | intended difference |
|---|---|---|---|
| both | stanfood → stanfood | 169,540 | — |
| both | entree_today → entree_today | 21,959 | — |
| both | neilmin → neilmin | 16,141 | — |
| both | flammingfrost → flammingfrost | 2,349 | — |
| both | kevintran → kevintran | 1,468 | — |
| both | own_collector → collector | 303 | — |
| both | deanbarrow_savor → deanbarrow | 19 | — |
| both | kevintran → stanfood | 2,373 | D1 kevintran forecast dates: Stanfood now supplies the service |
| both | maleeka_sql → stanfood | 1,538 | D2 maleeka not adapted |
| new only | — → stanfood | 379 | D1, D2: Stanfood dishes in those services that the scrape did not list |
| old only | kevintran → — | 235 | D1: forecast dish not in Stanfood's service, or in one of the 2 forecast services Stanfood lacks |
| old only | maleeka_sql → — | 113 | D2 |
| old only | stanfood → — | 36 | D3 `stanfood_evgr_artifacts` |

Totals in the window: old 216,074; 215,690 in both; 384 old only; 379 new only; new 216,069. A row that fits no category goes to an `unexplained` list printed in full. Outside the window the report only lists counts per date, old against new (the old table's forecasts are replaced by served menus).

**(c) Field agreement on rows in both with the same source**: share equal for `dish_name`, each tag (including the NULL pattern), `allergens` as a set, `ingredients`, `recipe_code`. Expected 100% except F1: entree rows' `allergens` and `is_halal` are NULL where the old table had copied Stanfood's (5,816 rows).

**(d) Flags**: crosstab of old `service_validity` × new `schedule_status` × `schedule_period` on services in both (expected pattern in §4.4: no old `ok` service is `unscheduled`; every old closed/outside service in the academic year is `unscheduled` except the five 2026-09-15 breakfasts; summer services are `unknown` while the seed schedule is in place); old `placeholder_like` equals new `is_placeholder` on every matched row; counts of `meal_label_suspect`, `is_fragment`, `is_always_on` against the expected values of §3.3 and §4.

**(e) The size of the source steps**: the table of §3.5, recomputed from `1_source_rows` (same services as listed by each tier-1/tier-2 source and by Stanfood: item counts, row overlap both ways, field completeness), plus the run list of §4.4 from `3_source_runs`.

Pass: `unexplained` is empty, or each of at most 50 rows is explained in writing by the builder; (c), (d) and (e) match or each deviation is explained.

### 9.2 Invariant tests (`tools/pipeline/tests/`, pytest)

Fixtures: `tests/fixtures/dining_data/` is a tiny synthetic tree in the real layout and formats, with invented dish names (no raw data is copied into the repo): 3 Stanfood days, a 40-line entree CSV spanning 2024-11-02 → 11-05, 1 NeilMin archive file, 3 collector files (one served, one forecast-only, one with an empty slot and a "Dining Hall Closed" item), 2 FlammingFrost files, 2 kevintran snapshots with overlapping windows, 1 Deanbarrow file; and `tests/fixtures/annotations/` with a 30-row ingredient table, 3 review verdicts and 1 owner decision. Tests run the whole build with `DINING_DATA_DIR` pointing there and output directories in `tmp_path`. No network, no clock, no sleeps.

1. `(date, hall, meal, dish_key)` is unique in `offerings`; every offering has exactly one `services` row and one `dishes` row; each service has one `source`.
2. `hall` is one of the nine; `meal` one of three; no NULL in any key column.
3. No offering has `attributes_as_of < date` for collector, neilmin or kevintran (no forecasts); the forecast-only fixture date is absent from `offerings` and present in `collector_slots`.
4. entree fixture: a line dated 2024-11-05 lands on 2024-11-04 with the adjustment id; a line dated 2024-11-03 is unchanged; repeated ingredient lists are collapsed.
5. Stanfood rows: no tag is ever False; `allergens` is never NULL; `attributes_as_of` equals the snapshot date; `diet_tag_coverage` is `none` exactly when the foodId's first date ≥ 2025-01-25.
6. kevintran fixture: a dish under `available_everywhere` appears once for every hall seen in that meal; a date present in two snapshots comes from the later one; `is_vegetarian` and `is_vegan` are NULL; a block whose hall count differs from `participating_halls_count` fails the build.
7. A Stanfood EVGR row dated 2026-02-10 is in `source_rows`, absent from `offerings`, and `excluded_defect` in `source_coverage`.
8. A service present in several sources keeps only the lowest-priority-number source's rows; the others appear in `other_sources`. `source_run_length` equals the hand-counted run in the fixture.
9. Branner Breakfast is `unscheduled`; Casper Saturday Dinner is `scheduled` on 2025-05-03 and `unscheduled` on 2025-10-04; Stern Sunday Breakfast is `weekend_breakfast`; a Stern service on 2025-07-15 has `schedule_period = summer` and `schedule_status = unknown` with the seed, and `scheduled` once a fixture summer row with `status = served` is added; a service with no matching row is `unknown` and in the default scope; two overlapping schedule rows fail the build. `listing_era` changes exactly at 2024-06-24, 2025-09-20, 2026-01-29.
10. An unknown hall label, an unknown tag token and a truncated JSON file each make the build fail with a message naming the file.
11. Running the build twice gives byte-identical `public/data/` and identical row content in every `data/build/` table.
12. The build leaves the fixture tree unchanged (file list and hashes before and after); `common.write_*` refuses a path inside `DINING_DATA_DIR`; no module under `tools/pipeline/` except `annotate/seed_off.py` imports a network library.
13. Every written table matches `schema.csv`; every `schema.csv` row names an existing column.
14. Catalog: each table's `row_count` and `sha256` match its file; every column has one of the four classes; no key named like a timestamp; no exported string contains `convex.cloud`.
15. Generic annotations: a labels file with a value outside the taxonomy, a duplicate key, an unknown method, or a changed hash for an active version fails stage 5; an empty `data/annotations/` passes.
16. Diet parsing: `"a, b (c, d), e (gluten-free)"` yields terms `a`, `c`, `d`, `e (gluten-free)`; a leading `"contains 2% or less of:"` label is dropped; unbalanced brackets do not raise.
17. Diet roll-up, using the fixture ingredient table: a list with a `poultry` term is `no`/`no`; a list with only `dairy` is `yes`/`no`; an unclassified term gives `unknown`; flipping `honey_is_vegan` in a fixture policy file changes exactly the honey dish.
18. Evidence levels: a dish with two lists that disagree is `varies` at level 2; the same dish on a row whose allergens exclude one list takes the other's label; a `no_list` dish with `MILK` is `det_vegan = no`, `det_vegetarian = unknown`.
19. Precedence: owner decision beats everything; opposite deterministic and review labels give `no` with `det_vs_review`; a published tag is used only when both are silent; a `pork` dish tagged halal produces `halal_pork`.
20. With no files under `data/annotations/diet/`, the build passes, every `final_*` is `unknown` or `published_tag`-based, and both worklists are non-empty.
21. `ingest_model_output.py` rejects: a missing key, an extra line, a category outside the vocabulary, overlapping `contains`/`may_contain`, keys out of order; and it never overwrites a `human` row.

## 10. Build plan

Size: about 2,100 lines of Python and SQL including tests (old pipeline: about 3,450). Rough budget: `common.py` 140; seven adapters 40–90 each (≈450); `reconcile.py` 80; `services.py` 150; `dishes.py` 100; `annotations.py` 110; `diet.py` 220; `annotate/` 200; `export.py` 150; `build.py` 40; checks 330; tests 400.

**Lane A — unified tables.** Owns `pyproject.toml`, `uv.lock`, `tools/pipeline/common.py`, `tools/pipeline/reference/`, `tools/pipeline/ingest/`, `reconcile.py`, `services.py`, `dishes.py`, `build.py`, `checks/compare_to_old.py`, the data fixtures and tests 1–13. Needs no annotation and starts immediately.
Acceptance: `uv run tools/pipeline/build.py` completes on the real data; `compare_to_old` passes (§9.1); tests pass; expected counts of §3.3 and §4 hold or are explained; no file under `DINING_DATA_DIR` changed.
The hall schedule starts as the 59 seed rows of §4.4. When `docs/research/04-hall-schedule-proposed.csv` lands, this lane copies it into `reference/hall_schedule.csv`, adds the report's summer and break dates to `calendar_periods.csv`, re-runs stage 3 and reports the change in `schedule_status` counts.
**Use the strongest model.** This lane is correctness-critical: a wrong date shift, join or priority rule changes every number on the site and nothing crashes. It also needs judgment when the regression report shows a difference.

**Lane B — delivery and EDA.** Owns `tools/pipeline/annotations.py`, `data/annotations/variables.csv`, `tools/pipeline/export.py`, `tools/pipeline/tables/`, `public/data/`, the generated `src/data/data-types.ts`, `checks/stanfood_agreement.py`, tests 14–15, and the `tools/eda/` re-pointing of §11. Starts when lane A has committed `common.py`, `schema.csv` and the fixtures (first commit of lane A), and integrates when stage 4 exists.
Acceptance: adding a `.sql` file yields a JSON file and a catalog entry; `--check` detects a hand-edited output; the catalog validates against §8.2; no photo URL can be exported; the EDA scripts run against the new tables.
A capable standard model is enough.

**Lane C — diet.** Owns `tools/pipeline/diet.py`, `tools/pipeline/annotate/` (except `tools/pipeline/annotate/label_app/`, which exists and is not this lane's to change), `data/annotations/diet/` (categories, policy, seed, prompts, the empty tables), `checks/diet_checks.py`, the annotation fixtures and tests 16–21. Starts when lane A's stage 2 exists; it can be the lane B builder's second job.
Code acceptance (no model needed): tests 16–21 pass; on the real data the worklists are produced and the ingredient worklist has about 1,680 terms after the seed is applied (§6.3); the lookup reproduces the measured coverage within a few terms; with empty annotations the build passes.
Then, in order, as explicit steps: (1) lead runs the ingredient pass (34 batches) and its 10% second run, ingests; (2) build; lead runs the dish review (60–66 batches) and its second run, ingests; (3) build; `diet_checks.py` report; (4) owner hand-labels the fresh sample and works through `conflicts_for_owner.csv`.
Annotation acceptance: every worklist empty or explained; gold-267 check shows no gold "no" turned "yes"; the ten known mislabeled dishes are in the conflict file; run-to-run agreement reported; owner-sample accuracy reported with intervals.
`diet.py` (parsing and roll-up) deserves the strongest model or a careful review; the rest of the lane is mechanical.

**Out of scope for all lanes**: any other adapter (maleeka, matmat202, mayahg); reading git history; network access outside `annotate/seed_off.py`; calling a model from code in this pass (the API route of §6.9 is specified, not built); changes to the collector; generic annotation variables beyond the scaffold; nutrition; the web app's loader (`src/data/Data.ts`); choosing or designing aggregates beyond the two starter tables; editing `agents/web-app-spec.md`.

## 11. What happens to `tools/eda/`

One toolchain: `tools/eda/` uses the same environment (`pyproject.toml`; the inline `# /// script` headers are removed) and the same connection helper.

- **Until lane A passes regression**: unchanged. The twelve scripts and `docs/research/03-eda.md` stay as the dated record of the old table (built 2026-11-02).
- **Then, in lane B**: `tools/eda/common.py` shrinks to a shim that imports `tools/pipeline/common.py` (`data_dir`, `out_dir`, `connect`, `term`) and keeps only what is EDA-specific (`show`, the crude `name_protein` tagger). The scripts are re-pointed at the new views. Main renames: `d` → `menu`; `a` → `source_rows`; `cov` → `source_coverage`; `dish` → `dish_name`; `placeholder_like` → `is_placeholder`; `service_validity` → `schedule_status`; `provisional` gone; `own_collector` → `collector`; `date` is a DATE (`strftime` instead of `substr`); the ad-hoc "≥ 1,000 rows" high-frequency list in `06`, `09`, `12` → `is_always_on`; `inferred_vegetarian` / `inferred_vegan` → `final_vegetarian` / `final_vegan` (available once lane C's annotation steps have run; `det_*` before that).
- **Absorbed and deleted**: `04_stanfood.py` → `checks/stanfood_agreement.py`; `10_data_problems.py` → the defects table, the tests and `compare_to_old`; `11_collector_archive.py` → the collector adapter and `collector_slots` (a short query script may remain).
- The numbers in `03-eda.md` are not regenerated; the report gets one line stating which build it describes.

## 12. Open items for the owner

Decided and applied: the six diet policy defaults of §6.2 (owner confirmed 2026-11-10); the owner will hand-label the samples of §6.10 in the labelling app; tiered sources with FlammingFrost, kevintran and Deanbarrow adapted; entree.today wins at Arrillaga in 2024; photo URLs never leave the build tables; the diet design of §6; the Stanfood attribution wording with separate name, author and link fields; Casper breakfast ending with academic year 2024-25; a schedule stated per period with `unknown` as a value.

Still open (⚑):

1. **Hall schedule facts** (§4.4), waiting on the research agent's `docs/research/04-hall-schedules.md`, not on the owner: EVGR's status, Casper's weekend service, every summer and break. Until it lands those rows are `confidence = low` or absent (`unknown`).
2. **Academic-calendar dates** (§4.4). `calendar_periods.csv` and `term()` use fixed approximations (summer = June 16 → September 14). If the research gives real dates per year, the calendar file takes them; say whether `term()` should follow or stay fixed for comparability with the EDA.
3. **Forecast rows** (§3.1). I excluded kevintran's 14 forecast dates under the same rule as the collector. If the owner prefers tier order over capture time, deleting `kevintran` from the `forecast_capture` rule restores them (2,608 rows; measured agreement with Stanfood 91.9% against 97.7% for same-day captures).
4. **maleeka** (§3.1) stays validation-only by my judgment. Say so if those 7 November-2025 dates should be adapted anyway.
