# Seed database: Open Food Facts taxonomies

`off_terms.csv` is a flat table derived from two taxonomy files of Open Food Facts. The build
looks ingredient terms up in it by exact name (agents/data-pipeline.md §6.3). It is produced by
`uv run pipeline/annotate/seed_off.py <commit>`, the only script in this repository that uses
the network; the build never runs it. The raw taxonomy files are not committed.

| | |
|---|---|
| repository | <https://github.com/openfoodfacts/openfoodfacts-server> |
| commit | `0e703e0f4ee7633c5b5b8754fa938c99d31364f3` (2026-11-09, the latest commit touching the ingredients file on 2026-11-10) |
| downloaded from | `https://raw.githubusercontent.com/openfoodfacts/openfoodfacts-server/<commit>/<path>` |
| retrieved | 2026-11-10 |
| licence | Open Database License (ODbL) 1.0, <https://opendatacommons.org/licenses/odbl/1-0/> |

| file | path in the repository | SHA-256 |
|---|---|---|
| ingredients | `taxonomies/food/ingredients.txt` | `f4421d37be722b2cf03bcc4ed9476d5bf10252e99828abf83ee966710cc0c829` |
| additives | `taxonomies/additives.txt` | `049ba5e1bfe9bbaae9cef339b2cc71ea2cbf6c1df12e2ed8af6f4da831de4b18` |

`seed_off.py` refuses a downloaded file whose SHA-256 differs from this table. To move to a newer
commit, change the commit and both hashes here in the same change, re-run the script and commit
the new `off_terms.csv`.

**Attribution** (repeated in the data catalog): Ingredient taxonomy © Open Food Facts contributors, ODbL 1.0

`off_terms.csv` is a derived database and is therefore also under the ODbL 1.0. Columns:

| column | meaning |
|---|---|
| `name_norm` | an English name or synonym of the node, in matching form (accents stripped, lower case, `&` → `and`, every other non-alphanumeric run → one space) |
| `off_id` | the node: `en:` + its first English name with spaces as hyphens |
| `taxonomy` | `ingredients` or `additives` |
| `vegetarian`, `vegan` | the node's own `vegetarian:en` / `vegan:en` value, else the most restrictive value among its parents (`no` > `maybe` > `yes`); empty if no ancestor has one |
| `anchor` | the nearest ancestor (or the node itself) that is one of the 24 anchors in `seed_off.py`, e.g. `en:poultry`; empty if none |
| `contains` | the category that anchor stands for (`categories.csv`); empty if no anchor |
| `policy_class` | `cheese` for a node at or under `en:cheese`, `refined_sugar` for one at or under `en:sugar`; otherwise empty |

Which rows the build accepts as an answer (an anchor, sugar, or vegetarian and vegan both `yes`)
is decided in `pipeline/diet.py`, not here: this file records what the taxonomy says.
