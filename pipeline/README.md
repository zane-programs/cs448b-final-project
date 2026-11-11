# The data pipeline

This folder turns raw copies of Stanford dining-hall menus into a small set of tables: one row per dish listed in one meal service (date, hall, meal), from May 2022 to today. Seven sources overlap, so the pipeline keeps the whole menu of exactly one source per service, by a fixed priority, and never mixes fields from two sources in one row. Every correction and exclusion it applies is a named rule in a CSV with its evidence, and every flag (a service the hall's published schedule says was not served, a menu captured from a forecast, a dish that is really a station) is a column rather than a deleted row. The full design is in [`docs/data-pipeline.md`](../docs/data-pipeline.md); the evidence behind the rules is in [`docs/research/03-eda.md`](../docs/research/03-eda.md).

## Running it

| shortcut | what it runs | what it does |
|---|---|---|
| `just data-build` | `uv run pipeline/build.py` | Runs every stage and writes the tables to `build/` |
| `just data-build --from 3` | `uv run pipeline/build.py --from 3` | Starts at stage 3, reusing the files earlier stages wrote (`--to N` stops after stage N) |
| `just data-test` | `uv run pytest pipeline/tests` | Runs the tests on the small synthetic data tree in `tests/fixtures/`; needs no raw data |
| `just data-compare` | `uv run pipeline/checks/compare_to_old.py` | Compares the tables with the previous pipeline's table and writes `build/checks/compare_to_old.md` |
| `just data-export` | `uv run pipeline/export.py` | Rewrites the browser's files (`public/data/`, `src/data-types.ts`) from `build/` (stage 6 alone) |
| `just data-check` | `uv run pipeline/build.py --check` | Builds the browser's files in memory and fails if the committed ones differ (a hand edit, or a stale export) |
| `just data-agreement` | `uv run pipeline/checks/stanfood_agreement.py` | Compares Stanfood with the official menus of the same services and writes `build/checks/stanfood_agreement.md` |
| `just eda 02_coverage.py` | `uv run eda/02_coverage.py` | Runs one analysis script against the built tables (see [Analysis scripts](#analysis-scripts-eda)) |

`just` is optional: each shortcut wraps the one ordinary command beside it. The only requirement is [`uv`](https://docs.astral.sh/uv/), which installs the pinned Python packages (`pyproject.toml`, `uv.lock`) the first time it runs. A single stage can also be run by itself, for example `uv run pipeline/services.py`.

A full build takes about 20 seconds of processor time. By default it runs gently: DuckDB uses two threads, and the `just` recipes run at background priority on macOS, which makes it take a few minutes on a busy laptop. `just fast=1 data-build` (or `GENTLE= uv run pipeline/build.py`) lifts both limits. The results are the same either way.

## Inputs, and the promise not to touch them

The raw data is not in this repository. The build reads it in place from the directory named by `DINING_DATA_DIR` (default `~/stanford-dining-data-exploration`), where a collector adds new menus every hour. **Nothing under that directory is ever created, changed or deleted**: every file the pipeline writes goes through one function, `common.output_path`, which refuses a path inside the data directory, and a test checks it. The build makes no network request.

| source | what it is | covers |
|---|---|---|
| `collector` | this project's own captures of the official R&DE menu site | all halls from 2026-11-01, growing daily |
| `neilmin`, `flammingfrost`, `kevintran`, `deanbarrow` | other people's scrapes of the same site | 2026-09-15 to 10-31; 13 days in March 2025; 8 days in May 2025; one service |
| `entree_today` | a student site's archive of Arrillaga's menus | 2022-05-11 to 2024-12-12, one hall |
| `stanfood` | a student app (Stanfood, by Alexander Yue, used with permission) | 9 halls, 2024-03-27 to 2026-11-01: names and allergens, no ingredients |

`reference/sources.csv` has the priority order, links and credits.

## Stages

Each stage is one file that reads top to bottom and writes named tables. Stages 2 to 4 are short ordered lists of SQL statements, each creating one table; stage 1 is Python because its work is parsing.

| # | file | reads | writes (in `build/`) |
|---|---|---|---|
| 1 | `ingest/<source>.py`, one per source | the raw files of that source | `1_source_rows/<source>.parquet`: every dish every source lists, in one common schema. Also `1_collector_slots.parquet` and `1_inputs.json` (the files read, with hashes) |
| 2 | `reconcile.py` | stage 1 | `2_offerings.parquet`: **the unified table**, one row per dish per service, from one source per service. `2_source_coverage.parquet`: what happened to each source in each service |
| 3 | `services.py` | stages 1 and 2 | `3_services.parquet`: one row per service with its calendar facts, schedule status and quality flags. `3_source_runs.parquet`: where a hall's series switches source |
| 4 | `dishes.py` | stages 1 to 3 | `4_dishes.parquet`: one row per dish name. `4_dish_presence.parquet`: how constantly each dish is listed in each hall, term and meal |
| 5 | `annotations.py` | `annotations/`, stages 2 to 4 | `5_annotations.parquet`: the labels of every active annotation variable (none yet). `5_annotation_eval.json`: how much of the menu each variable labels, by which method, and how well against its gold set |
| 5b | `diet.py` | stages 1 to 4, `annotations/diet/` | the diet labels |
| 6 | `export.py` | everything above, `tables/*.sql` | the browser's files: `public/data/<table>.json`, `public/data/catalog.json` and `src/data-types.ts` |

After each stage the written file is compared with `reference/schema.csv`, the one place where every column's name, type, provenance class and description live.

## The browser's data files

The web app reads `public/data/` and nothing else, and only stage 6 writes there. Each file in `tables/` is one browser table: a short header, then one SQL query over the views described below. **Adding a table is adding one `.sql` file**; the next build writes its JSON file, lists it in the catalog and adds its TypeScript row type. For example, `tables/coverage_by_month.sql`:

```sql
-- grain: month x hall x source
-- shape: rows
-- scope: every service in the unified table; the default scope (in_default_scope) is not applied
-- col month derived Calendar month, YYYY-MM
-- col hall observed Canonical hall name
-- ...one `-- col <name> <class> <description>` line per column, in order
SELECT strftime(date, '%Y-%m') AS month, hall, source, ... FROM services GROUP BY month, hall, source
ORDER BY month, hall_order(hall), source
```

`shape: rows` writes `[{column: value}, ...]`; `shape: columns` writes `{column: [values]}`, which is smaller for long tables (the web app reads both as rows). The class is one of the four provenance classes: `observed` (published by a source), `derived` (counted or looked up, no judgment), `inferred` (a heuristic or a model) or `annotated` (a human decision). The two tables there now, `coverage_by_month` and `listing_eras`, are neutral starters that exercise the contract; the real tables will follow the project's questions.

The export stops, naming the table and the column, when a column has no `-- col` line (or a line has no column), when a class is unknown, when a column passed through from the build tables is given another class than `schema.csv` gives it (a computed column needs a name of its own), when a decimal is not `round()`ed, when a date is not cast to text, or when the query does not end in `ORDER BY`. **No photo URL can be exported**: Stanfood's photos stay in the build tables (the owner's decision), so the `menu` view has no `photo_url`, and the export fails if any column is named `photo_url` or any output contains Stanfood's photo host.

`public/data/catalog.json` describes everything else: the snapshot the data was built from (its `id`, the first 12 characters of the hash of every input file, is what the site prints), each source with its credit line and link, the annotation files, and for each table its file, hash, row count and columns with type, nullability, class and description. `src/data-types.ts` is made from the catalog in the same run, so the files and their types cannot drift; it must not be edited by hand. The files are byte-for-byte the same on every build from the same inputs, and `just data-check` fails if the committed ones differ from what `build/` produces. When a build removes or retypes a column the web app may use, the export prints it.

## Annotations

An annotation variable is a judgment about dishes that no source publishes: a cuisine, a dish's role on the menu, a reviewed merge of two names. Each lives in `annotations/<variable>/` as a list of allowed values (`taxonomy.v1.csv`), one label per dish with how it was made and why (`labels.v1.csv`), and optionally hand labels to measure it against (`gold.v1.csv`), and is registered in `annotations/variables.csv`. Stage 5 checks every label against its list of values and refuses an edited active version (the registry records its hash; a change is a new version). The `menu` view then carries a column `<variable>` and `<variable>_method` for each active variable. No generic variable exists yet. The diet labels follow the same conventions with files of their own shape, built by stage 5b.

## Analysis scripts (`eda/`)

The scripts behind [`docs/research/03-eda.md`](../docs/research/03-eda.md) use the same environment and connection as the pipeline, so they read the rebuilt tables: `uv run pipeline/build.py` first, then for example `just eda 06_meat_first_pass.py` (`uv run eda/06_meat_first_pass.py`). Figures and CSVs go to `build/eda/` (or `EDA_OUT_DIR`). The numbers in the report describe the old pipeline's table and were not regenerated, so a script's output now differs from the report where the rebuild changed the data. Until the diet labels exist the scripts' diet columns are empty.

## Looking at the tables

The tables are ordinary Parquet files. From Python, `common.connect()` gives a DuckDB connection with one view per table, plus `menu`, which joins every offering to the facts of its service and its dish:

```python
from pipeline import common
con = common.connect()
con.sql("SELECT term, count(*) FROM menu WHERE in_default_scope GROUP BY term, term_start ORDER BY term_start").show()
```

## The curated reference files

Everything the pipeline knows that is not in the raw data is a row in `reference/`, with its reason:

- `known_defects.csv`: each correction, exclusion and flag (for example: entree.today's dates are one day late from 2024-11-04; a menu captured before its day is a forecast and is left out), with the evidence and the number of rows it touches.
- `hall_schedule.csv` and `calendar_periods.csv`: which hall served which meal on weekdays and weekends, per academic year, summer and break, with the basis and confidence of every row. They were transcribed from the research in [`docs/research/04-hall-schedules.md`](../docs/research/04-hall-schedules.md), one hall, day type and meal per row. In an evidence cell, `H(timestamp)` is an archived copy of R&DE's hours page, as that report explains. Where nothing is established the status is `unknown`, never a guess; a service the schedule says was not served stays in the tables, marked `unscheduled`.
- `listing_eras.csv`: the three dates on which the official site began listing generic station items, which changes every per-menu share.
- `halls.csv`, `sources.csv`, `schema.csv`: hall names and aliases, the sources, and the table schema.

The build stops with a message on anything it does not expect: an unknown hall or meal label, an unknown allergen or diet token, a file that does not parse, a table that differs from the schema, overlapping schedule rows.
