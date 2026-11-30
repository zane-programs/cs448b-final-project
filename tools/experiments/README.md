# Agent-driven experiments

**These scripts are not the article's analysis.** They are exploratory experiments that AI agents
ran overnight on 2026-11-29 to see what the dining data might support: six agents, one topic
("angle") each, plus a round of follow-up checks. Zane has not chosen an angle, a claim or a
chart from them. Treat every number here as a lead to verify, not a finding.

They were first written against the previous pipeline's table (a frozen snapshot of 226,610
rows). On 2026-11-29 they were ported, also by agents, to this repository's tables, so that they
read the same data as everything else here. The port changed numbers, because the two pipelines
differ (see "What moved"). Each folder's `README.md` lists its scripts, what each one asks, and
the figures that changed.

## Layout and running

```
tools/experiments/
  shared.py        the one loader every script uses (the v1 `menu` view as a pandas frame)
  cycle/           how menus repeat
  diet/            vegetarian, vegan, allergen and halal options
  dishes/          dish names: frequency, cuisine words, seasonality, churn
  halls_ops/       hall similarity, menu size, planned versus served menus, phantom services
  ingredients/     ingredient lists: prevalence, drift, marketing words, hidden animal products
  followup/        second-round checks on claims from the angles above
  context/         checks of outside claims against the menu
```

```sh
just data-build                              # once: the scripts read data/build/
just experiment cycle/lag_profile.py         # uv run tools/experiments/cycle/lag_profile.py
```

Output goes to `data/build/experiments/<angle>/` (not tracked) and to the terminal. Nothing is
written anywhere else. A few scripts need files that are not in the repository (noted in their
folder's README); they stop with a message saying which file.

## From the old table to the v1 tables

`shared.menu()` returns the pipeline's `menu` view: one row per dish listed at one date, hall
and meal, joined to the facts of its service and its dish. Column descriptions are in
`tools/pipeline/reference/schema.csv`. What the old scripts used, and what replaces it:

| old column or habit | on the v1 tables |
|---|---|
| `dish` | `dish_name` |
| `dish_order` | `position` |
| `recipe_id` | `recipe_code` |
| `date` as text | `date` is a date; `shared.menu()` adds `dt` (a Timestamp) and `ay` (academic year by its starting year) |
| `allergens`, `trace_allergens` as `EGG;MILK` text | lists (`['EGG', 'MILK']`); `[]` = none declared, missing = the source has no allergen field. `has_allergen_data` is `allergens.notna()` |
| `service_validity == 'ok'` | `in_default_scope` (the schedule does not rule the service out, and it lists more than 3 dishes). It keeps `weekend_breakfast` and `unknown` services, which the old filter dropped, so breakfast counts and early Arrillaga counts are higher. The raw answer is `schedule_status`: `scheduled`, `unscheduled`, `weekend_breakfast`, `unknown` |
| `placeholder_like` | `is_placeholder` |
| `provisional` (forecast menus) | Not in `menu` at all: a menu captured before its day is left out. Forecasts are in `source_rows` (`captured_on < date`) and `collector_slots` (`is_forecast`) |
| the script's own "staple" rule (in at least half of a block's services) | `is_always_on` (at least 20 services in the hall, term and meal, and listed in at least half); `dish_presence` has the share |
| academic quarter | `term` (for example `2025 Fall`) and `term_start`. The boundaries are the pipeline's fixed ones (Winter Jan 1, Spring Mar 26, Summer Jun 16, Fall Sep 15), not always the old scripts' |
| source names `own_collector`, `deanbarrow_savor` | `collector`, `deanbarrow` |
| "official" sources as a hand-written set | `source_tier`: 1 = scraped from the official site, 2 = entree.today, 3 = Stanfood. The old sets counted entree.today as official, so their equivalent is `source_tier <= 2` |
| `maleeka_sql`, `matmat202_*`, `entree_mayahg_*` | Not in v1 (left out as sources: `agents/data-pipeline.md` §3.1). An experiment that rested on one of them says so |
| `is_vegetarian`, `is_vegan`, `is_gluten_free`, `is_halal` | Same names, but they can be missing (the source cannot say), so pandas skips them in a sum or a mean unless the script decides what missing means (`shared.is_true` counts missing as not tagged). A value that is not true must be read with `diet_tag_coverage`: `explicit` (the source states false), `positive_only` or `none` (Stanfood: a missing tag is not a "no") |
| `is_kosher`, `diet_flags`, `description` | Dropped (empty or duplicate) |
| `inferred_vegetarian`, `inferred_vegan` (`consistent_yes` / `no` / `unknown`) | `final_vegetarian`, `final_vegan` (`yes` / `no` / `varies` / `unknown`), with `final_*_basis`. The label from ingredient lists and allergen codes alone is `det_vegetarian`, `det_vegan`, `det_basis` |
| `diet_evidence` (rule ids) | `det_contains` (animal-source categories); per ingredient list: the `diet_lists` table |
| `label_conflict`, `label_missed` | `diet_conflict` (a list of codes, for example `final_vs_published`) |
| `p_vegetarian`, `p_vegan` (a name model), `diet_drift*` | No equivalent. `diet_lists` has every ingredient list of a dish with its dates and parsed terms (it joins to `menu` on `dish_key` and `ingredients`); `data/build/diet_terms.csv` says what each term contains |
| `official_match` (where a Stanfood row appears in official data) | No per-row equivalent. `seen_in_official` says whether the dish name ever appears in an official source; `tools/pipeline/checks/stanfood_agreement.py` measures agreement |
| ingredients or allergens borrowed from another source | Never: a v1 row has only what its own source published |
| Stanfood days whose meal labels are rotated (its Breakfast lists lunch and dinner dishes) | `meal_label_suspect` on the service; the old table had only a note on some of them. It matters to any breakfast count from Stanfood |
| `food_id`, `photo_url`, `hall_raw`, `meal_raw` | In `source_rows` only (`stanfood_food_id`, `photo_url`, `hall_label_raw`, `meal_label_raw`). Photo links are never written to an output |

## What moved, and why

The v1 tables are not the old table with new column names. Differences that change results:

- **Forecasts are gone.** The old table kept menus captured before their day and flagged them;
  v1 leaves them out. The last date in `menu` is the last day captured on the day itself.
- **Seven sources, not twelve.** One week of November 2025 (maleeka) is supplied by Stanfood
  instead of an official scrape.
- **A different schedule rule.** Which services count as real is decided by a curated hall
  schedule, not by the old nearest-hours lookup, and menus of 3 dishes or fewer are set aside.
- **Different diet labels.** They come from a different method (ingredient terms looked up or
  classified, then a per-dish review), with a `varies` value the old labels did not have.
- **Later data.** The tables are rebuilt as menus arrive; the old snapshot was frozen.

## What held, and what did not

The agents that ported each folder re-ran every script and compared its output with the old
saved output and with the summary of the first run, `docs/research/exploration/10-explainer-angles.md`
("note 10"). Each folder's README has the full old-versus-new table with the cause of every
material change. In short:

- **Most numbers moved little.** The menu-cycle results (repeat lengths of 21, 28 and 35 days,
  the same cycle day across halls, the January 2024 switch), the fall 2026 diet counts, the
  ingredient prevalence figures, hall similarity and the planned-versus-served comparison are
  within a few points of the old run.
- **The usual causes of a change**, each confirmed by a check rather than assumed: weekend
  breakfasts and early Arrillaga services are now in scope; forecast menus are gone; one week
  of November 2025 comes from Stanfood instead of the maleeka scrape; the always-on rule uses a
  50% threshold where some old scripts used 30%; term boundaries differ from the old quarters.
- **Checks that can no longer be made**, because they rested on the maleeka scrape: the
  official-only confirmation of the 35-day cycle in autumn 2025 (one service is left), and
  several November 2025 overlap and halal comparisons.

**Statements in note 10 that the scripts do not support.** These are not effects of the port:
the old scripts' own saved outputs disagree with the note, or no script produces the number.

| statement in note 10 | what the scripts show |
|---|---|
| Arrillaga dinner overlap of 0.85 at 35 days (A1) | 0.85 is the lunch figure (Jaccard); dinner is 0.73, in both tables |
| Arrillaga dinner predictability "0.66 to 0.73 every year" | the old output already had 0.56 for 2025-26 |
| the best January match is 49 or 56 days back | 77 or 91 days is the most common; 49 or 56 comes second |
| "211 of 211" hall pairs at offset 0 (A2) | not in any saved output; 224 of 224 cells without EVGR peak at offset 0 or one cycle away |
| 6.6% of recipe codes changed their ingredients within fall 2026 | 4.2% (57 of 1,362); the old count included forecast menus and differences that were only allergen notes |
| claims in 22.8% of rows before the 2022-09-14 cut-over; dyes in 0.27% of rows | the old logs say 24.5% and 0.22% |
| Stern's Mexican share is about three times the other halls' "in both sources" | about 1.4 to 1.65 on official-site data; 2 to 3.4 on Stanfood |
| protein in the name but not in the ingredients: 49 dishes, 615 rows | 24 dishes, 221 rows; the saved output predates the final word list |
| the halal signal by phase (I8), 254 meals in the third phase | the script gives 84.7% / 0% / 68.6% of meat entrees, and 340 meals |
| SCOOPS "about 18% less meat"; Casper 14.7%; Craveable Grains "82%"; "48.4% vs 30.1% on 908 services" (B6); "no hall above 57% vegan" (B1); "26 dishes / 102 rows with alcohol, 11 tagged halal" (B4); the no-recipe and single-item-card shares (I4); "Grilled Chicken Station 6/171, 5/387" (I1) | no script or saved output in the old folders produces these numbers |
