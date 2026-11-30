# The data pipeline

This folder turns raw copies of Stanford dining-hall menus into a small set of tables: one row per dish listed in one meal service (date, hall, meal), from May 2022 to today. Seven sources overlap, so the pipeline keeps the whole menu of exactly one source per service, by a fixed priority, and never mixes fields from two sources in one row. Every correction and exclusion it applies is a named rule in a CSV with its evidence, and every flag (a service the hall's published schedule says was not served, a menu captured from a forecast, a dish that is really a station) is a column rather than a deleted row. The full design is in [`agents/data-pipeline.md`](../../agents/data-pipeline.md); the evidence behind the rules is in [`docs/research/03-eda.md`](../../docs/research/03-eda.md).

## Running it

| shortcut | what it runs | what it does |
|---|---|---|
| `just data-sync` | `uv run tools/pipeline/sync_sources.py` | Copies the raw files the build reads from the laptop's collector folder into `data/sources/` (`--check` only reports) |
| `just data-build` | `uv run tools/pipeline/build.py` | Runs every stage and writes the tables to `data/build/` and the article's files to `public/data/` |
| `just data-build --from 3` | `uv run tools/pipeline/build.py --from 3` | Starts at stage 3, reusing the files earlier stages wrote (`--to N` stops after stage N) |
| `just data-test` | `uv run pytest tools/pipeline/tests tools/pipeline/annotate`, then the collector's tests | Runs the tests on the small synthetic data tree in `tests/fixtures/`; needs no raw data |
| `just data-compare` | `uv run tools/pipeline/checks/compare_to_old.py` | Compares the tables with the previous pipeline's table and writes `data/build/checks/compare_to_old.md`. Needs that pipeline's tables, which are not in the repository: `DINING_OLD_PIPELINE_DIR`, default `~/stanford-dining-data-exploration/data/unified` |
| `just data-export` | `uv run tools/pipeline/export.py` | Rewrites the article's files (`public/data/`, `src/data/data-types.ts`) from `data/build/` (stage 6 alone) |
| `just data-check` | `uv run tools/pipeline/build.py --check` | Builds the article's files in memory, `all_dishes.csv` included, and fails if the committed ones differ (a hand edit, or a stale export) |
| `just data-dishes-report` | `uv run tools/pipeline/checks/all_dishes_report.py` | Reads `public/data/all_dishes.csv` back and writes `data/build/checks/all_dishes.md`: missing values by source, labels against inferred values, and the checks that must hold in every row |
| `just data-agreement` | `uv run tools/pipeline/checks/stanfood_agreement.py` | Compares Stanfood with the official menus of the same services and writes `data/build/checks/stanfood_agreement.md` |
| `just eda 02_coverage.py` | `uv run tools/eda/02_coverage.py` | Runs one analysis script against the built tables (see [Analysis scripts](#analysis-scripts-eda)) |

`just` is optional: each shortcut wraps the one ordinary command beside it. The only requirement is [`uv`](https://docs.astral.sh/uv/), which installs the pinned Python packages (`pyproject.toml`, `uv.lock`) the first time it runs. A single stage can also be run by itself, for example `uv run tools/pipeline/services.py`.

A full build takes about 20 seconds of processor time. By default it runs gently: DuckDB uses two threads, and the `just` recipes run at background priority on macOS, which makes it take a few minutes on a busy laptop. `GENTLE= uv run tools/pipeline/build.py` lifts both limits. The results are the same either way.

## Inputs

Everything the build reads is in this repository, under `data/` (`data/README.md` describes each folder):

- `data/sources/` is a copy of the raw files the adapters open: other people's scrapes, and the menus this project's laptop collector gathers every hour. The originals live outside the repository, in `~/stanford-dining-data-exploration`, where the collector writes. `just data-sync` refreshes the copy; it copies only the files listed at the top of `sync_sources.py`, to the same relative paths, and never writes to the original folder. Run it before a build to pick up new menus.
- `data/collected/` holds the menus this repository's own scripts fetched: a short archive from a GitHub Action that has been retired, and the Stanfood days fetched by hand (`tools/collector/README.md`).

**The build never changes its inputs**: every file it writes goes through one function, `common.output_path`, which refuses a path inside `data/sources/`, and a test checks it. The build makes no network request. `DINING_DATA_DIR` points it at another copy of the raw data (for example the original folder).

| source | what it is | covers (in the unified table, as of 2026-11-29) |
|---|---|---|
| `collector` | this project's own captures of the official R&DE menu site | all halls from 2026-11-01, growing daily |
| `neilmin`, `flammingfrost`, `kevintran`, `deanbarrow` | other people's scrapes of the same site | 2026-09-15 to 11-22 where the collector has no same-day capture; 13 days in March 2025; 8 days in May 2025; one service |
| `entree_today` | a student site's archive of Arrillaga's menus | 2022-05-11 to 2024-12-12, one hall |
| `stanfood` | a student app (Stanfood, by Alexander Yue, used with permission) | 9 halls, 2024-03-27 to 2026-11-11: names and allergens, no ingredients |

`reference/sources.csv` has the priority order, links and credits.

## Stages

Each stage is one file that reads top to bottom and writes named tables. Stages 2 to 4 are short ordered lists of SQL statements, each creating one table; stage 1 is Python because its work is parsing.

| # | file | reads | writes (in `data/build/`) |
|---|---|---|---|
| 1 | `ingest/<source>.py`, one per source | the raw files of that source | `1_source_rows/<source>.parquet`: every dish every source lists, in one common schema. Also `1_collector_slots.parquet` and `1_inputs.json` (the files read, with hashes) |
| 2 | `reconcile.py` | stage 1 | `2_offerings.parquet`: **the unified table**, one row per dish per service, from one source per service. `2_source_coverage.parquet`: what happened to each source in each service |
| 3 | `services.py` | stages 1 and 2 | `3_services.parquet`: one row per service with its calendar facts, schedule status and quality flags. `3_source_runs.parquet`: where a hall's series switches source |
| 4 | `dishes.py` | stages 1 to 3 | `4_dishes.parquet`: one row per dish name. `4_dish_presence.parquet`: how constantly each dish is listed in each hall, term and meal |
| 5 | `annotations.py` | `data/annotations/`, stages 2 to 4 | `5_annotations.parquet`: the labels of every active annotation variable (none yet). `5_annotation_eval.json`: how much of the menu each variable labels, by which method, and how well against its gold set |
| 5b | `diet.py` | stages 1, 2, 4 and `data/annotations/diet/` | `5_diet_lists.parquet`, `5_diet_dishes.parquet`, `5_diet_offerings.parquet`: vegetarian and vegan labels with the evidence behind each (see [Diet labels](#diet-labels-stage-5b) below) |
| 6 | `export.py` | everything above, `tables/*.sql` | the article's files: `public/data/<table>.json`, `public/data/catalog.json` and `src/data/data-types.ts` |
| 7 | `all_dishes.py` | everything above, `data/annotations/diet/term_facts.v1.csv` and `dish_facts.v1.csv` | `public/data/all_dishes.csv`: every dish listing in one flat file, with published labels and inferred facts, and `public/data/ingredients.csv`: what each ingredient name contains (see [Dish facts](#dish-facts-stage-7) below; the file's reference is [`docs/all-dishes-csv.md`](../../docs/all-dishes-csv.md)) |

After each stage the written file is compared with `reference/schema.csv`, the one place where every column's name, type, provenance class and description live.

## The article's data files

The article can fetch what is in `public/data/` and nothing else of the pipeline, and only stage 6 writes there (`docs/AUTHORING.md`, "Tables from the data pipeline", shows how a cell reads one). Each file in `tables/` is one browser table: a short header, then one SQL query over the views described below. **Adding a table is adding one `.sql` file**; the next build writes its JSON file, lists it in the catalog and adds its TypeScript row type. For example, `tables/coverage_by_month.sql`:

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

`shape: rows` writes `[{column: value}, ...]`; `shape: columns` writes `{column: [values]}`, which is smaller for long tables. The class is one of the four provenance classes: `observed` (published by a source), `derived` (counted or looked up, no judgment), `inferred` (a heuristic or a model) or `annotated` (a human decision). The two tables there now, `coverage_by_month` and `listing_eras`, are neutral starters that exercise the contract; the real tables will follow the project's questions.

The export stops, naming the table and the column, when a column has no `-- col` line (or a line has no column), when a class is unknown, when a column passed through from the build tables is given another class than `schema.csv` gives it (a computed column needs a name of its own), when a decimal is not `round()`ed, when a date is not cast to text, or when the query does not end in `ORDER BY`. **No photo URL can be exported**: Stanfood's photos stay in the build tables (the owner's decision), so the `menu` view has no `photo_url`, and the export fails if any column is named `photo_url` or any output contains Stanfood's photo host.

`public/data/catalog.json` describes everything else: the snapshot the data was built from (its `id`, the first 12 characters of the hash of every input file, is what the site prints), each source with its credit line and link, the annotation files, and for each table its file, hash, row count and columns with type, nullability, class and description. `src/data/data-types.ts` is made from the catalog in the same run, so the files and their types cannot drift; it must not be edited by hand. The files are byte-for-byte the same on every build from the same inputs, and `just data-check` fails if the committed ones differ from what `data/build/` produces. When a build removes or retypes a column the article may use, the export prints it.

## Annotations

An annotation variable is a judgment about dishes that no source publishes: a cuisine, a dish's role on the menu, a reviewed merge of two names. Each lives in `data/annotations/<variable>/` as a list of allowed values (`taxonomy.v1.csv`), one label per dish with how it was made and why (`labels.v1.csv`), and optionally hand labels to measure it against (`gold.v1.csv`), and is registered in `data/annotations/variables.csv`. Stage 5 checks every label against its list of values and refuses an edited active version (the registry records its hash; a change is a new version). The `menu` view then carries a column `<variable>` and `<variable>_method` for each active variable. No generic variable exists yet. The diet labels follow the same conventions with files of their own shape, built by stage 5b.

## Analysis scripts (`tools/eda/`)

The scripts behind [`docs/research/03-eda.md`](../../docs/research/03-eda.md) use the same environment and connection as the pipeline, so they read the rebuilt tables: `uv run tools/pipeline/build.py` first, then for example `just eda 06_meat_first_pass.py` (`uv run tools/eda/06_meat_first_pass.py`). Figures and CSVs go to `data/build/eda/` (or `EDA_OUT_DIR`). The numbers in the report describe the old pipeline's table and were not regenerated, so a script's output now differs from the report where the rebuild changed the data. Until the diet labels exist the scripts' diet columns are empty.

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
- `hall_schedule.csv` and `calendar_periods.csv`: which hall served which meal on weekdays and weekends, per academic year, summer and break, with the basis and confidence of every row. They were transcribed from the research in [`docs/research/04-hall-schedules.md`](../../docs/research/04-hall-schedules.md), one hall, day type and meal per row. In an evidence cell, `H(timestamp)` is an archived copy of R&DE's hours page, as that report explains. Where nothing is established the status is `unknown`, never a guess; a service the schedule says was not served stays in the tables, marked `unscheduled`.
- `listing_eras.csv`: the three dates on which the official site began listing generic station items, which changes every per-menu share.
- `halls.csv`, `sources.csv`, `schema.csv`: hall names and aliases, the sources, and the table schema.

The build stops with a message on anything it does not expect: an unknown hall or meal label, an unknown allergen or diet token, a file that does not parse, a table that differs from the schema, overlapping schedule rows.

## Diet labels (stage 5b)

`diet.py` labels every offering vegetarian and vegan as `yes`, `no`, `varies` or `unknown`, and says what each label rests on. The judgements live in tables anyone can open, under [`data/annotations/diet/`](../../data/annotations/diet/); the build only reads them, and never calls a model or uses the network.

- **Ingredient terms.** Each published ingredient list is split into leaf terms (a bracket of two or more parts is a sub-list; one part is a qualifier, so `mayonnaise (vegan)` stays one term). Since 2026-11-30 the allergen notes and halal marks the official site writes inside its lists (`cheese (milk)`, `[halal] beef`) are removed from the terms, and a bracket of several parts that begins "contains" keeps the item's own name. Each term is looked up by its whole name in a flattened copy of the Open Food Facts taxonomy (`seed/off_terms.csv`), which settles about a third of the terms and three quarters of all mentions. The rest are classified once, by a model or a person, in `ingredient_terms.v1.csv`: which of 11 animal-source categories (`categories.csv`) a term contains or may contain.
- **The label of a list** follows from its terms: any meat category makes it not vegetarian; dairy or egg makes it not vegan; an unclassified term or a "may contain" leaves it `unknown`. Conventions such as "cheese counts as vegetarian" are rows of `policy.csv`; changing one changes the labels on the next build.
- **The label of an offering** comes from its own list, else from all the lists ever published for that dish name (`varies` if they disagree, unless the offering's allergen codes rule some out), and allergen codes can only ever make it `no`. Then, in order: the owner's decision (`owner_decisions.csv`), the lists, a reviewer's verdict on the dish (`dish_review.v1.csv`, written blind to the published tags; where it opposes the lists the more restrictive label wins), and last the published tag. `final_vegetarian_basis` and `final_vegan_basis` name the rule that decided.
- **Outputs**: `5_diet_lists`, `5_diet_dishes`, `5_diet_offerings` (columns in `reference/schema.csv`; on the `menu` view), `data/build/diet_terms.csv` (every term in use, what it contains and who said so), `data/build/worklists/` (what is still to annotate) and `data/build/conflicts_for_owner.csv` (one row per dish, variable and conflict).

With the annotation tables empty the stage still runs: labels then rest on the lookup, the allergen codes and the published tags, and the worklists list everything else.

### Filling the tables: the steps, in order

These are explicit commands, never run by the build. Each prints what to do next.

| step | shortcut | what it runs | what it does |
|---|---|---|---|
| 0 | `just data-seed-off 0e703e0f4ee7633c5b5b8754fa938c99d31364f3` | `uv run tools/pipeline/annotate/seed_off.py <commit>` | Done once, already committed. Downloads the two Open Food Facts taxonomy files at that commit, checks their SHA-256 against `seed/SOURCE.md`, and rewrites `seed/off_terms.csv`. The only command in the repository that uses the network |
| 1 | `just data-build` | `uv run tools/pipeline/build.py` | Writes `data/build/worklists/ingredient_terms.todo.jsonl` (unclassified terms, most frequent first) |
| 2 | `just diet-batches ingredient` | `uv run tools/pipeline/annotate/make_batches.py ingredient` | Cuts the worklist into `data/annotations/diet/runs/ingredient.v1.run1/batch_001.in.jsonl`, … (50 terms each) and records the run in `run.json` |
| 3 | — | — | For each batch, one model call (Claude Haiku) whose message is exactly: the text of `data/annotations/diet/prompts/ingredient.v1.md`, one empty line, then the lines of `batch_NNN.in.jsonl`. Save the reply, unedited, as `batch_NNN.out.jsonl` beside it |
| 4 | `just diet-ingest ingredient v1 1` | `uv run tools/pipeline/annotate/ingest_model_output.py ingredient v1 1` | Checks every reply against its batch and appends the accepted lines to `ingredient_terms.v1.csv`. A batch with any fault is refused whole: delete its `.out.jsonl`, ask again, ingest again. Rows already in the table (above all a person's) are never replaced |
| 5 | `just diet-batches ingredient --repeat` | `uv run tools/pipeline/annotate/make_batches.py ingredient --repeat` | A second, independent run on a fixed random 10% of run 1 (`run2`). Answer and ingest it as in steps 3–4 (`just diet-ingest ingredient v1 2`); it adds nothing to the table and is kept for the run-to-run agreement |
| 6 | `just data-build --from 5` | `uv run tools/pipeline/build.py --from 5` | Rebuilds the labels and `data/build/worklists/dish_review.todo.jsonl`, the dishes the lists cannot settle, as the reviewer will see them (no tags, no labels, no triggers) |
| 7 | `just diet-batches dish_review`, then as steps 3–5 with `prompts/dish_review.v1.md` | `uv run tools/pipeline/annotate/make_batches.py dish_review` | Batches of 25 dishes; ingest with `just diet-ingest dish_review v1 1`, and the repeat run with `--repeat` and `just diet-ingest dish_review v1 2` |
| 8 | `just data-build --from 5`, then `just diet-checks` | `uv run tools/pipeline/checks/diet_checks.py` | `data/build/checks/diet.md`: the old gold set, agreement with the old classifier, the reference sample (owner's blind labels, Sonnet's, owner-reviewed: three separate figures), run-to-run agreement, coverage |
| 9 | `just diet-checks --draw-gold`, then `just label-dishes` and `just label-conflicts` | `uv run tools/pipeline/checks/diet_checks.py --draw-gold` | Appends the remaining dish strata to the reference sample for the owner to label blind (only once both worklists are empty), then the owner rules on `conflicts_for_owner.csv`; decisions land in `owner_decisions.csv` and win on the next build |

Nothing under `data/annotations/diet/gold/` (the reference sample and its labels) is ever put into a worklist, a batch or a prompt; a test checks it.

## Dish facts (stage 7)

`all_dishes.py` writes `public/data/all_dishes.csv`: every dish listing in one flat file, with what the source published (`labeled_` columns) beside what this project inferred (`inferred_` columns). [`docs/all-dishes-csv.md`](../../docs/all-dishes-csv.md) is the file's reference: every column, the missing-data marker `__ZMD`, and the rule behind each inferred value. This section is about how the judgements behind it were made.

The stage calls no model. It reads two more tables in `data/annotations/diet/`, made the same way as the diet tables above:

| table | one row per | columns |
|---|---|---|
| `term_facts.v1.csv` | ingredient term | `canonical` (its normalized, singular name: what the `ingredients` column shows), `alcohol`, `root`, `gluten` (`yes` / `no` / `maybe`), `allergens` |
| `dish_facts.v1.csv` | dish | `pork`, `alcohol`, `root`, `gluten` (`yes` / `no` / `cannot_tell`), `allergens`: what the dish as served most plausibly contains, judged from its name and up to three of its published lists |

Vegetarian, vegan, meat and animal products come from stage 5b. The two tables here add what 5b does not judge. A dish's published allergen codes and diet tags are never shown to a labeller of these two tables, so that an inferred value is not the published one repeated.

### Three tiers of models

Each table was filled in three steps, and every row says which model decided it (`method`) and why (`justification`):

| step | model | what it does | command |
|---|---|---|---|
| 1. label | Claude Haiku 5.5, one run per batch (40 terms or 25 dishes), each with no memory of the others | Answers `prompts/term_facts.v1.md` or `prompts/dish_facts.v1.md` for every line of its batch | `just diet-batches term_facts`, the model calls, `just diet-ingest term_facts v1 1` (likewise `dish_facts`). The ingest refuses a whole batch on any fault, and the batch is asked again |
| 2. red-team | Claude Sonnet 5.5, a few reviewers, each reading one part of a table from top to bottom | Looks for Haiku's mistakes and writes whole replacement lines to `reviews/<table>.v1.sonnet_N.jsonl` | `uv run tools/pipeline/annotate/make_review_parts.py term_facts v1 --parts 3`, the reviewers, then `just diet-review term_facts v1 <file> claude-sonnet-5-5` |
| 3. final check | Claude Opus 5.5, one or two reviewers | Reads the built file for contradictions between columns, between labels and inferred values, and between spellings of one ingredient; writes corrections the same way (`reviews/*.opus_N.jsonl`) and a report | `just diet-review ... claude-opus-5-5` |

A reviewer never edits a table. `apply_review.py` checks each correction with the ingest's rules, replaces the row, sets `method` to the reviewing model and records in `method_detail` which file made the change and what it replaced. A row made by a person is never replaced. `reviews/README.md` has what each step found.

The same three steps were also run on the new rows of the two stage-5b tables (terms and dishes first seen after 2026-11-10).

### When new menus arrive

A build with new menus may meet an ingredient term or a dish that has no row yet. The stage still runs: an ingredient list with such a term is not usable until the term is labelled (its `ingredients` cell is `__ZMD`), and a dish without a row has `__ZMD` in the values that need one. The build prints how many are waiting and writes them to `data/build/worklists/term_facts.todo.jsonl` and `dish_facts.todo.jsonl`; steps 1 to 3 above fill them.
