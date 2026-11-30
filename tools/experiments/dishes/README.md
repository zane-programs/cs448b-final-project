# dishes: dish names, cuisine words, seasonality, churn

**An agent-driven experiment, not the article's analysis** (see `../README.md`). This angle looked
at the dish names themselves: how few names make up most of the menu, how many near-duplicate
spellings there are, which cuisines the names point to and whether halls differ, when trend and
marketing words came and went, whether produce words follow the seasons, which dates break the
routine (holidays), which proteins the names mention, how generic the names became, and how many
dishes are new each year. Everything is read from dish *names* (the one field every source has),
with word lists written for the purpose (`cuisine_lexicon.csv`, `common.proteins()`); none of it
is a reviewed annotation.

Run any script from the repository root, after `just data-build`:

```sh
uv run tools/experiments/dishes/01_frequency.py      # or: just experiment dishes/01_frequency.py
```

Output goes to `data/build/experiments/dishes/` (CSV files, and `chart_data/` for the tables meant
for charts); the numbers are printed. `02_cuisine.py` writes `_dishes_with_cuisine.parquet` there,
which `02b_cuisine_audit.py` and `09_chart_data.py` read, so run it first.

## Scripts

Helpers, importable from other folders as `experiments.dishes.<module>`:

| file | what it holds |
|---|---|
| `common.py` | `load()` (the `menu` view in the default scope, plus `month`, `ym`), `source_rows_in_scope()` (each source's own rows before one source is kept per service, with the default scope applied per source; replaces the old `load_raw()`), `count_services()`, `any_published_tag()`, the name spellings `norm_name()` / `norm_head()`, and the name-only protein tagger `proteins()` with `MEATS`, `PLANT_PROTEINS`, `ALL_PROTEINS` |
| `cuisine.py` | `classify(name)` → (cuisine, subcuisine, matched words), from `cuisine_lexicon.csv` |
| `cuisine_lexicon.csv` | the cuisine word list, copied unchanged from the old folder |

Each script was ported from the file of the same name in the old `analysis/dishes/`. Its
docstring lists every change of method.

| script | question | status |
|---|---|---|
| `test_proteins.py` | What does `proteins()` make of 25 tricky names? | ported |
| `01_frequency.py` | How concentrated is the dish universe (head, tail, listed once), which dishes lead each meal, which are always-on or rotating per hall, which belong to one hall, and how much do looser spellings merge? | ported with changes: per-hall staples are `is_always_on` instead of "≥50% / <25% of the hall's dinners"; `dish_base_key` added as a third spelling level |
| `02_cuisine.py` | What share of rotating lunch and dinner rows belongs to each cuisine, by hall, meal and year? | ported with changes: "staple" is `is_always_on` (the old rule was ≥30% of a hall, meal and academic year's services) |
| `02b_cuisine_audit.py` | Does the classifier hold up on a random sample, and do the hall cuisine shares survive counting each dish once and single-source windows? | ported with changes: as 02; the sample uses the old seed but draws other rows |
| `02c_identity.py` | Does each hall's branded signature cuisine show in its menu, per source and period, and how meat-named is Gerhard Casper's menu? | ported with changes: periods are `term` instead of calendar quarters; staple is the `dish_presence.is_always_on` of the dish, hall, term and meal; the output is `hall_signature_by_term.csv` |
| `03_trend_words.py` | When did ~90 trend words first and last appear, and is either date just a source boundary? | ported |
| `03b_tokens.py` | Which name words rose or fell inside Stanfood between ay 2024 and ay 2025, and when did "craveable grains" arrive at each hall? | ported |
| `04_seasonality.py` | Do produce and dish words follow the calendar month? | ported |
| `05_events.py` | Which dates have many rare dishes, in several halls at once, and what do holiday word lists find? | ported |
| `05b_pdf_specials_check.py` | Do the specials announced in R&DE's PDF calendars appear on the menus? | ported (needs a file outside the repository, below) |
| `05c_event_dates.py` | Which one-off dishes fall on candidate holiday dates? | ported |
| `06_protein.py` | Which proteins do names mention, by year and hall, inside one source and on services two sources share? | ported with changes: "any tag" is any of the four published diet tags (the old `diet_flags` is gone) |
| `06b_vegan_check.py` | Is Stanfood's lower vegan share in ay 2025 a menu change or a tagging change? | ported with changes: the official lookup has no `maleeka_sql` (not a v1 source); added a split by v1's `diet_tag_coverage` |
| `07_naming.py` | Has the share of template names grown, and how have name length and marketing adjectives moved, inside each source? | ported |
| `07b_template_ingredients.py` | What ingredient strings and recipe codes sit behind the template names on the official site? | ported |
| `08_churn_presence.py` | How many Stanfood services name each protein, and how many of each year's dishes are new? | ported |
| `09_chart_data.py` | Writes chart-ready tables: dish search (300 most-listed named rotating dishes), curated event menus, Stanfood tag coverage by month | ported with changes: rotating = not `is_always_on`; a column `examples_listed_in_v1` checks the curated events against v1 |

Common to all: rows are the v1 default scope (`shared.DEFAULT_SCOPE`), or, where a script needs each
source's own rows, `common.source_rows_in_scope()`, which applies the same scope per source. Neither
contains forecast menus. Academic years are numbers (`ay` 2025 = Aug 2025 to Jul 2026 = the old
"AY25-26"). The old source `own_collector` is `collector` in v1.

## What changed from the old table

Every script was run to completion on the tables built in `data/build/` on 2026-11-29 (the menu
runs to 2026-11-29). The old values are from the old folder's saved outputs (`out_*.txt`,
`chart_data/`) and from `research/10-explainer-angles.md` (section C and B6) in
`~/stanford-dining-data-exploration`. Causes were checked by comparing the old frozen table with v1
by source and year, not guessed.

**Why the base counts moved.** The old default (`service_validity == 'ok'`) kept 179,215 rows; the
v1 default scope keeps 190,128. By source and year (old → v1): entree.today 2022–2023 +7,139
(the old hours lookup had no hours for Arrillaga from Oct 2022 to Apr 2023 and dropped it; v1's
curated schedule keeps it); Stanfood 2025 +8,348 and official 2025 −3,871 (the November 2025 week
that the old table took from `maleeka_sql` now comes from Stanfood, and the schedule differs);
2026 −1,477 (the old "ok" rows included 4,292 forecast rows, which v1 leaves out; fragments of
3 dishes or fewer are set aside). Later data adds little (the old snapshot had forecasts to
2026-12-04; v1 stops at the last day captured on the day).

| finding (script) | old | v1 | cause of a material change |
|---|---|---|---|
| Dish names in the default scope (01) | 3,220 names, 179,215 rows | 3,303 names, 190,128 rows | scope and sources, above |
| Names that make up half of all rows (01) | 29 | 32 | same; the head is a little flatter |
| Names listed once (01) | 676 (21.0%) | 680 (20.6%) | none |
| Seasonal Steamed Vegetables, share of lunches / dinners (01) | 89.4% / 90.7% | 90.1% / 90.8% | none |
| Fewer names after merging spellings: L1 / L2 (01) | 2.9% / 5.8% | 3.1% / 6.2% (`dish_base_key`: 2.3%) | none |
| Official 2026 names also in Stanfood (01) | 0.671 | 0.686 | none |
| Staple (old) / always-on (v1) share of rows; rotating lunch + dinner rows (02) | 47.3%; 83,043 | 40.4%; 92,473 | the rule: `is_always_on` needs ≥50% of ≥20 services, the old rule ≥30% |
| Stern Mexican lift, all years pooled (02) | 2.12 | 2.13 | none |
| Florence Moore Indian lift, Wilbur Chinese lift, pooled (02) | 1.65, 1.54 | 1.64, 1.68 | not checked; the rotating set differs (rule above) |
| Stern Mexican lift per period, Stanfood (02c) | 1.88–3.41 per quarter (0.70 in 2025-Q3, 138 rows) | 1.97–3.35 per term (2.10 in 2025 Summer) | periods are terms, not quarters |
| Stern Mexican lift, official site, fall 2026 (02c) | 2.90 (2026-Q3), 1.39 (2026-Q4) | 1.65 (2026 Fall) | periods; **research/10's "≈3× every quarter, both sources" does not hold for the official site in fall 2026, in the old output or in v1** |
| Lakeside Southern/Cajun/BBQ lift, range (02c) | 1.18–2.13 | 1.38–2.13 | periods |
| Florence Moore Indian share vs other halls, official, fall 2026 (02c) | 12.3% vs 4.6% (2026-Q4) | 12.4% vs 4.2% (2026 Fall) | none |
| Gerhard Casper meat-named share vs other halls, official, fall 2026 (02c) | 17.7% vs 11.1% (2026-Q4); research/10 cites 14.7% vs 7.5–12.8% | 17.0% vs 11.1%; other halls 8.9–13.0% | research/10's 14.7% is not produced by any script or output in this folder, so it cannot be compared; on this folder's method Casper is still the highest |
| Template-name share of lunch + dinner rows, Stanfood ay 2024 / ay 2025; official fall 2026 (07) | 19.9% / 37.1%; 40.0% | 20.1% / 36.9%; 40.1% | none |
| Template-name share, Stanfood, Sep 2025 / Feb 2026 (07) | 34.2% / 37.9% | 34.2% / 37.9% | none |
| entree.today rows, ay 2022 (07) | 1,270 | 6,858 | the Oct 2022 – Apr 2023 Arrillaga rows the old filter dropped |
| "Craveable Grains" first listed (03b) | 2026-01-29 Arrillaga and Wilbur; Florence Moore last, 2026-02-16 | the same; Branner also, from 2026-09-15 | Stanfood's later days are in v1 |
| Official lunch + dinner services listing Craveable Grains (research/10: "82%") | 82% (script not in this folder) | 78.9% of 1,085 services from 2026-09-15 (checked with a query, not a script here) | the old figure's method is unknown; not reproduced |
| PDF specials: match / partial / absent (05b) | 21 / 29 / 14 | 21 / 29 / 14 | none |
| Stern Cinco de Mayo dinner, 2025-05-08 (05b) | from kevintran | from Stanfood, same dishes | kevintran's copy was captured before the day (a forecast), which v1 leaves out |
| Holidays (05, 09): St. Patrick's corned beef 2023–2026, matzo broth at 9 halls on 2024-04-22, Diwali dinner at Florence Moore 2026-11-05, Thanksgiving menus | as in research/10 C6 | all found; 6 of 6 Diwali and 5 of 5 Thanksgiving 2024 and 2025 example dishes listed under the same names | none |
| "Oktoberfest" dish every 35 days (05) | into late November 2026 | 2026-09-20, 10-25, 11-29 | none |
| Seasonality, peak/trough ratio: pumpkin, asparagus (04) | 16.0 (May), 2.0 | 13.7 (May), 1.9 | none; peak months of flat words (ratio under 2) move by a month or more |
| Stanfood beef-named share, ay 2024 → ay 2025 (06) | 1.91% → 1.41% | 1.96% → 1.44% | none |
| Same services, 2026-09-15 to 11-01: vegan tag, neilmin vs Stanfood (06) | 49.68% vs 25.65% | 49.68% vs 25.65% (710 services) | none (research/10 B6 cites 48.4% vs 30.1% on 908 services, which is not this folder's output) |
| Vegan share by fixed official label, Stanfood ay 2024 → ay 2025 (06b) | 57.1% → 51.3% | 57.5% → 51.3% | none |
| Stanfood any-tag coverage, Aug → Sep 2025 (06b) | 76.7% → 50.1% | 77.0% → 51.4% | none |
| Tag coverage of dishes Stanfood first lists from Aug 2025 (06b) | 0.2% | 0.4% | none |
| Dishes new to Stanfood: ay 2024 / ay 2025; Jaccard of the two years (08) | 63% / 44%; 0.40 | 64% / 43%; 0.42 | none |
| Dish search set: rows; dishes kept from the old 300 (09) | 39,387 | 49,045; 272 of 300 | the always-on rule: breakfast items listed at 30–50% of services (Tasty Tofu Scramble, Plant Powered "Eggs", Buttermilk Pancakes, Hash Brown Patty) now count as rotating and enter the top 300 |

Nothing in this folder depended on a dropped source or column in a way that stopped a port:
`maleeka_sql` only fed the official vegan lookup in 06b (one week), and `official_match` was not used.

## Files outside the repository

| script | file (relative to `~/stanford-dining-data-exploration`, or `DINING_EXPLORATION_DIR`) |
|---|---|
| `05b_pdf_specials_check.py` | `external-datasets/NeilMin__better-stanford-dining-menu/recovered/gap_specials_from_pdfs.csv` (NeilMin's transcription of R&DE's PDF specials calendars) |

Every other script reads only `data/build/`.
