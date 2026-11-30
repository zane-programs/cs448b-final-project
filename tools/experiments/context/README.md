# Context experiments: outside claims checked against the menu

**Exploratory, agent-written experiments, not the article's analysis** (see `../README.md`).

This folder checks statements made outside the menu data against the menus: R&DE's own claims
(the vegan and vegetarian shares on its Eat Well page, Branner's allergen-free menu, "we do not
cook with alcohol", "all chicken is certified halal", "any dish with pork will say so"), a chef's
quote in the Stanford Daily about how often salmon is served, and whether the indulgent vegetable
labels of a published Stanford study (Turnwald, Boles and Crum, 2017) still appear on the menus.
It also keeps the undergraduate meal-plan prices the old run transcribed from R&DE's pages, and
a reader for a saved copy of the Eat Well page. The old run fetched those pages from the web; no
script here uses the network.

## Running

```sh
uv run tools/experiments/context/claim_checks.py     # or: just experiment context/claim_checks.py
```

On the shared laptop, prefix each run with `GENTLE=1 taskpolicy -b`. Scripts run in any order.
Output goes to `data/build/experiments/context/` and to the terminal; nothing is written anywhere
else. The old folder kept its scripts in `context/scripts/` and its tables beside them; here the
scripts are flat in this folder.

## Scripts

Each script was ported from the file of the same name in the old `analysis/context/scripts/`.
Every docstring lists its changes of method.

| script | question | status |
|---|---|---|
| `claim_checks.py` | Do five R&DE claims hold on the official fall 2026 menus (vegan and vegetarian shares; Branner allergen-free; no alcohol; all chicken halal; pork named)? | ported with changes: v1 default scope; `label_without_tags` replaces the old classifier's `inferred_vegan`; allergens as lists |
| `meal_plan_prices.py` | What did the 19 Meal Plan cost each year, and per swipe under an assumed 33 weeks? | ported (the prices are typed into the script; it reads no table and no page) |
| `salmon_and_specials.py` | Does the menu bear out "salmon once every two weeks last year, at least once a week now"? | ported with changes: v1 default scope; `collector` for `own_collector` |
| `turnwald_labels_in_menu.py` | Do the study's seven indulgent vegetable labels still appear in dish names? | ported with changes: `in_default_scope` |
| `wayback_text.py` | What does a saved copy of an R&DE page say (by default: the vegan claim on the Eat Well page of 2026-05-20)? | partly ported: the old script fetched any Wayback capture over the network; this one reads the one saved page only |

No script was left out for needing the network: `wayback_text.py`, whose substance was a fetch, keeps
the part that runs offline. The old run also wrote two tables by hand
from pages it fetched: `analysis/context/eatwell_claim_history.csv` (the Eat Well claim in eleven
Wayback captures, 2023-10 to 2026-10, and the live page: "over 50% vegan and 80% vegetarian" until 2026-05-20, "over 80% vegan
and 85% vegetarian" from 2026-09-22) and `analysis/context/sources.csv` (49 sources with dates and
key facts). No script made them, so there is nothing to port; they stay in the old folder. Only
the 2026-05-20 capture is saved as a page (`analysis/_verify/wayback/eatwell_20260520.html`), and
`wayback_text.py` shows its claim offline: "Our menus are typically about over 50% vegan and 80%
vegetarian", as the history table says.

## What changed from the old table

Every script was run to completion on the tables in `data/build/` on 2026-11-29. Old values are
from the old folder's saved tables (`analysis/context/*.csv`) and `research/10-explainer-angles.md`
(section B) in `~/stanford-dining-data-exploration`. Causes were checked against the old frozen
table (read-only), except where marked.

| figure (research/10 item, or old table) | old | v1 | cause of a material change |
|---|---|---|---|
| Official fall 2026 rows (claim_checks) | 20,976 | 22,172 (2026-09-15 to 11-29) | the default scope keeps weekend breakfasts, which the old filter dropped, and the collector has added days. Not split further (the diet angle's README explains the same move) |
| Vegan share by tag, rows; by dish name (B1) | 48.0%; 47.0% (1,329 names) | 47.7%; 46.8% (1,345 names) | none |
| Vegetarian share by tag, rows; by dish name (B1) | 66.1%; 65.5% | 67.0%; 65.4% | none |
| Vegan share by the label without tags, rows; by dish name | 48.7%; 47.6% (old classifier, `consistent_yes`) | 48.3%; 47.2% (`label_without_tags`) | different label, same result |
| Branner rows listing any allergen (B3) | 29.6% of 942 | 29.6% of 942 | none |
| Rows whose ingredients name an alcoholic drink | 147 | 147 | none |
| Chicken-named rows tagged halal | 39.0% of 1,402 | 38.4% of 1,431 | none (the tag stopped on 2026-10-20, so later rows are untagged in both) |
| Rows with a pork word in the ingredients but not the name | 287 of 713 | 290 of 849 | the 136 more rows are mostly weekend breakfasts (134 such rows now in scope), whose names nearly always say bacon or sausage (3 of them lack the word); 63 rows are after 2026-11-20 |
| Salmon, Arrillaga, fall 2025 (Stanfood): service days; salmon days per week | 74; 1.08 | 80; 1.25 | the 7 days 2025-11-08 to 11-14 came from maleeka_sql in the old table (checked) and are Stanfood's in v1, so they now count as Stanfood days |
| Salmon, all halls, fall 2025 (Stanfood): days per week; services with salmon | 1.50; 77 | 1.58; 76 | the same week |
| Salmon, all halls, fall 2024 (Stanfood) and fall 2026 (neilmin, collector) | 1.08; 1.12 and 0.50 per week | identical | none |
| Twisted Citrus Glazed Carrots: rows; days; first listed | 176; 61; 2023-04-22 | 183; 69; 2022-10-03 | v1's curated schedule keeps entree.today's Arrillaga services of Oct 2022 to Apr 2023, which the old filter dropped as "no hours for the period" |
| Green beans with crispy shallots: rows; days; last listed | 251; 62; 2026-11-30 | 244; 59; 2026-01-23 | the old last date was a forecast menu (the collector, Wilbur, checked), which v1 leaves out. The other rows are not split further |
| The other five study labels | none | none | none |
| Meal-plan prices and per-swipe figures | as `meal_plan_prices.csv` | identical | none (typed in) |

Numbers research/10 cites for this folder that **no old script or saved table produces**: "no hall
is above 57% vegan" (B1), and "26 dishes (102 rows) list mirin, shaoxing, sherry or wine, 11 of
them labeled halal" (B4). `claim_checks.py` counts 147 alcohol rows (no dish count, no halal
split); `followup/hidden.py` counts 36 dishes and 143 servings with its own pattern.

## Files outside the repository

| script | file (relative to `~/stanford-dining-data-exploration`, or `DINING_EXPLORATION_DIR`) |
|---|---|
| `wayback_text.py` | `analysis/_verify/wayback/eatwell_20260520.html` (the Wayback copy of the Eat Well page, saved by the old run), or any other saved page passed as its first argument |

Every other script reads only `data/build/` (and `meal_plan_prices.py` reads nothing).
