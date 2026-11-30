# data/

Everything the data pipeline reads, and the judgments it applies, are tracked here so the data
behind the article can be inspected. How the tables are built from it: `tools/pipeline/README.md`.

| folder | what it holds | who writes it |
|---|---|---|
| `sources/` | The raw inputs, 57 MB: a copy of the files the pipeline's adapters open. Nothing in it has been edited. | `just data-sync` (`tools/pipeline/sync_sources.py`), from the laptop folder `~/stanford-dining-data-exploration` |
| `collected/` | Menus fetched by this repository's own scripts: a GitHub Action's archive of 2026-11-10 and 11-11 (retired), and Stanfood days fetched by hand | `just collect-stanfood`; the Action's files are fixed (`tools/collector/README.md`) |
| `annotations/` | Human and model judgments the pipeline applies: the vegetarian and vegan labels, and the facts behind the `inferred_` columns of `all_dishes.csv` (each ingredient's normalized name, alcohol, root vegetables, gluten, allergens), with every prompt, batch, reply and reviewer's correction behind them | the annotation steps in `tools/pipeline/README.md` |
| `build/` | The built tables (Parquet). **Not tracked**: `just data-build` rebuilds them from the three folders above in about 20 seconds of processor time, byte for byte the same | `just data-build` |

The files the article itself loads are in `public/data/` (tracked), written by the same build.
The largest is `public/data/all_dishes.csv`, every dish listing in one file (`docs/all-dishes-csv.md`).

## What is in `sources/`

Each file is at the path it has in the laptop folder, which is why the paths are long. The exact
list is `COPIES` in `tools/pipeline/sync_sources.py`; credits and links are in
`tools/pipeline/reference/sources.csv`. Every mirror folder has its own README or text file saying
where the data came from and how it was retrieved.

| path under `sources/` | source | what |
|---|---|---|
| `data/menus/` | this project's laptop collector | the official R&DE menu site, one parsed file per menu date from 2026-11-01, with every capture of every hall and meal |
| `data/capture_times.csv` | written by `sync_sources.py` | when the raw page behind each slot's latest capture was saved (the pages themselves are not copied) |
| `external-datasets/NeilMin__better-stanford-dining-menu/` | NeilMin | a daily scrape of the official site, from 2026-09-15 |
| `external-datasets/FlammingFrost__Dining-Hall-Explorer/` | FlammingFrost | a scrape of the official site, 13 days in March 2025 |
| `external-datasets/kevintran-stanford_food/` | kevintran-git | a scrape of the official site, May 2025 |
| `external-datasets/Deanbarrow10__savor/` | Deanbarrow10 | one service scraped from the official site, 2026-02-15 |
| `external-datasets/entree.today/` | entree.today | an archive of Arrillaga's menus, 2022-05-11 to 2024-12-12 |
| `external-datasets/stanfood/` | Stanfood, by Alexander Yue, used with permission | the app's day responses, 2024-03-10 to 2026-11-01 |

## What is not here

The laptop folder holds 650 MB. Left out, because no part of the build reads them: the raw HTML
pages the collectors saved (71 MB on the laptop; the Action's are on the `collected-data` branch), the git histories and other files of the mirrored
repositories, the sources that were examined and not adopted (listed in
`agents/data-pipeline.md` §3.1), and the tables of the pipeline this one replaced.

## Other people's data

The scrapes and Stanfood's responses are other people's work, copied here unmodified so the
build can be checked. Stanfood's data is used with its maintainer's permission, and its photos
are never published: the build keeps photo links out of `public/data/` and fails if one appears.
Check each source's terms before making this repository public.
