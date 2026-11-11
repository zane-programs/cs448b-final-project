# The data pipeline

This folder turns raw copies of Stanford dining-hall menus into a small set of tables: one row per dish listed in one meal service (date, hall, meal), from May 2022 to today. Seven sources overlap, so the pipeline keeps the whole menu of exactly one source per service, by a fixed priority, and never mixes fields from two sources in one row. Every correction and exclusion it applies is a named rule in a CSV with its evidence, and every flag (a service the hall's published schedule says was not served, a menu captured from a forecast, a dish that is really a station) is a column rather than a deleted row. The full design is in [`docs/data-pipeline.md`](../docs/data-pipeline.md); the evidence behind the rules is in [`docs/research/03-eda.md`](../docs/research/03-eda.md).

## Running it

| shortcut | what it runs | what it does |
|---|---|---|
| `just data-build` | `uv run pipeline/build.py` | Runs every stage and writes the tables to `build/` |
| `just data-build --from 3` | `uv run pipeline/build.py --from 3` | Starts at stage 3, reusing the files earlier stages wrote (`--to N` stops after stage N) |
| `just data-test` | `uv run pytest pipeline/tests` | Runs the tests on the small synthetic data tree in `tests/fixtures/`; needs no raw data |
| `just data-compare` | `uv run pipeline/checks/compare_to_old.py` | Compares the tables with the previous pipeline's table and writes `build/checks/compare_to_old.md` |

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
| 5, 5b, 6 | `annotations.py`, `diet.py`, `export.py` | the tables above | annotation tables, diet labels, and the browser's JSON files |

After each stage the written file is compared with `reference/schema.csv`, the one place where every column's name, type, provenance class and description live.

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
