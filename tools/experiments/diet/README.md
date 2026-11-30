# Diet experiments: vegetarian, vegan, allergen and halal options

**Exploratory, agent-written experiments, not the article's analysis** (see `../README.md`).

This angle asked what the menus offer a student with a dietary restriction. It sorts every dish
name into a role with a hand-written rule (entree, side, station, staple, condiment, ...), counts
per lunch and dinner how many *rotating* entrees each restriction or combination of restrictions
leaves (vegan, gluten-free + dairy-free, nut-free, halal, ...), and looks at whether meals with no
option recur on the menu cycle. It also checks how far the published tags and allergen codes can
be trusted (against ingredient lists and the pipeline's own labels), how Stanfood's tags compare
with the official site's, whether the apparent fall in vegan dishes in AY 2025-26 is an effect of
the source, and how the halal information changed during fall 2026.

## Running

```sh
uv run tools/experiments/diet/01_roles.py      # or: just experiment diet/01_roles.py
```

Every script reads the v1 tables through `experiments.shared` and writes only to
`data/build/experiments/diet/` (and its `chart_data/` folder). Helpers shared by the scripts are in
`common.py` (`from experiments.diet.common import role_of, official_2026_rows, ...`). The only order
that matters: run `07_label_trust.py` before `08_dish_level_export.py`, which reads its examples
table. No script needs a file outside the repository.

"Official fall 2026" is `common.OFFICIAL_2026`: a tier-1 source (`collector`, `neilmin`) in the
term `2026 Fall`. Per-meal counts leave out Thanksgiving week (`common.BREAK`, 2026-11-21 to 11-29),
because the curated calendar has no row for that break.

## Scripts

| script | question | status |
|---|---|---|
| `common.py` | Shared helpers: the entree rule (`RULES`, `role_of`, `add_roles`), restriction flags, standing staples, per-service counts, `is_true`, `tag_dictionary`, `label_without_tags` | ported with changes: allergen codes are lists; the standing threshold is an argument, not a global |
| `01_roles.py` | Which role does the entree rule give each official dish name? | ported |
| `02_choice.py` | How many rotating entrees, entrees and items does each restriction leave per meal, and how often is there one or none? | ported with changes: v1 default scope; halal era read from the data; "ingredient-checked" vegan uses `det_vegan`; adds `share_all_0` |
| `02b_robustness.py` | Do those counts hold with other standing thresholds, on weekdays, at weekend brunch and dinner, and in the March 2025 scrape? | partly ported: the November 2025 scrape (maleeka_sql) is not a v1 source |
| `02c_desert_cycle.py` | Is a meal with no rotating vegan (or GF + DF) entree followed by another one 7, 14, ..., 70 days later at the same hall and meal? | ported (rebuilds 02's counts instead of reading its files) |
| `03_allergen_vs_ingredients.py` | Which rows' ingredient lists name an allergen their codes do not declare? (candidates for reading by hand) | ported with changes: the old row filter's operator-precedence slip is fixed |
| `04_trace_by_hall.py` | Declared versus shared-equipment allergens by hall; Branner in detail | ported |
| `04b_stanfood_allergens.py` | How complete are Stanfood's allergen codes and vegan tags, against the official site's for the same dish names? | ported with changes: whole-code comparison (the old text search counted SHELLFISH as FISH); adds a split by `diet_tag_coverage` |
| `05_plant_trend.py` | Is the AY 2025-26 fall in the vegan share real, or Stanfood's tagging? | ported with changes: `label_without_tags` replaces `inferred_vegan`; Stanfood's rows for the overlap windows come from `source_rows`, not its raw JSON |
| `05b_trend_entrees.py` | The same, for lunch and dinner entrees only, by term | ported with changes: v1 terms; `label_without_tags` replaces `inferred_vegan` |
| `05c_trend_per_service.py` | Rotating vegan entrees per lunch and dinner, by source and term | partly ported: the November 2025 point (maleeka_sql) cannot be made; v1 terms; `label_without_tags` |
| `06_halal_kosher.py` | The halal tag versus "[HALAL]" and "non-halal" markers in ingredient lists, before and after the site stopped publishing the tag; kosher tags | partly ported: the kosher part cannot be made (`is_kosher` is not a v1 column); meat and pork are read from `det_contains` |
| `07_label_trust.py` | How often do the official diet tags and allergen codes disagree with the ingredient lists? Hand-checked examples, found again on v1 | ported with changes: `final_vegan` / `final_vegetarian` replace `label_conflict` and `inferred_*`; examples not on v1 are kept as `found = False` |
| `08_dish_level_export.py` | A dish-level table of fall 2026 entrees and sides with tags, allergens and label issues | ported (rebuilds 02's rows; reads 07's output) |

## Choices of v1 columns

- **Published tags** (`is_vegan`, ...) stay the "what a student filtering the menu sees" flags in
  02, 04 and 08, read through `common.is_true()`. The tag columns arrive as pandas nullable
  booleans: `tags == True` is `<NA>` on a missing tag, and `.mean()` then skips the row. Every
  share in this folder counts a missing tag as "not tagged". These scripts read only sources
  whose tags are `explicit` (`diet_tag_coverage`), except 04b, 05 and 06, which read Stanfood's
  tags on purpose and say so.
- **"Ingredient-checked" vegan** (02): tagged vegan and `det_vegan` is not `no`. `det_vegan` comes
  from ingredient lists and allergen codes only, as the old rule classifier did.
- **Label errors** (07): a row tagged vegan whose `final_vegan` is `no` (and the same for
  vegetarian). **Under-tagging**: `final_*` is `yes` with basis `own_list`, and the row is not tagged.
- **Trend label** (05, 05b, 05c): `common.label_without_tags()`, which is `final_vegan` with the rows
  whose label came from a published tag (basis `published_tag`) left out. Two other choices were
  tried and rejected. `final_vegan` as it stands falls back to any true tag, Stanfood's included,
  which is the effect being tested. `det_vegan` alone is `unknown` for 934 of the 1,892
  tagged-vegan fall 2026 lunch and dinner entrees, so its yes/no share leans towards "no" (0.227
  against 0.354 for the tag).
- **Meat and pork** (06): an offering whose `det_contains` includes beef, pork, other_red_meat,
  meat_unspecified or poultry; pork is the category `pork`. A "not halal" name is
  `name_marker = 'not_halal'`.
- **Kept as the experiment's own definitions**: the entree rule, and the standing-staple threshold
  (30% of a hall and meal's services, which 02b varies), instead of `is_always_on`. Thanksgiving
  2026 is a fixed date range, because `calendar_periods.csv` has no row for it.

## What changed from the old table

The lunch and dinner counts of 02 and 02c are the same service for service: all 997 fall 2026
lunches and dinners outside the break match the old table in every count compared (rotating
entrees, rotating and all vegan, GF + DF, ingredient-checked vegan, top-9-free). Where
numbers moved, the cause was checked against the old table (read-only), except where marked.

| figure (research/10 item, or old output) | old table | v1 tables | cause |
|---|---|---|---|
| L/D services, official fall 2026, outside the break (B2) | 997 | 997 | none |
| median rotating vegan entrees per L/D; share with none (B2) | 1; 17.9% | 1; 17.9% | none |
| zero rotating: GF + DF / vegan + GF / vegan + soy-free (B2) | 25.0% / 39.9% / 57.7% | 25.0% / 39.9% / 57.7% | none |
| L/D with no vegan entree at all, standing included (B2) | 4.1% (41) | 4.1% (41) | none |
| zero rotating, "ingredient-checked" vegan | 19.9% | 19.9% | none (different label, same result) |
| P(no rotating vegan again 35 days later); other lags (B2) | 58% (n = 83); 19-25% | 57.8% (n = 83); 19.0-24.6% | none |
| all fall 2026 services outside the break | 1,285 | 1,396 | v1 keeps 111 weekend breakfasts (`schedule_status = weekend_breakfast` is in the default scope; the old filter dropped them). Only breakfast counts differ |
| rows in the dish-level table (08) | 9,847 | 10,548 | the same weekend breakfasts |
| Branner rows with no top-9 allergen; other halls (B3) | 99.2%; 22.4-32.7% | 99.2%; 21.9-31.5% | other halls gain weekend-breakfast rows. Branner's three exceptions are the same rows |
| rotating vegan entrees per L/D, March 2025 scrape (B6) | 1.37 (149 services) | 1.32 (117 services, "2025 Winter") | v1's Spring term starts 2026-03-26, so the scrape (03-17 to 03-29) is split; the part after 03-25 has fewer than 40 services and is not shown. 02b's count over the whole scrape (published tag, its own standing rule) is 1.37 |
| the same, November 2025 (B6) | 1.09 | not reproduced | maleeka_sql is not a v1 source; its week is Stanfood's now |
| the same, fall 2026 (B6) | 1.10 | 1.10 | none |
| official fall 2026 vegan share of rows; vegetarian dictionary (B1) | 48.0%; 66.2% (20,976 rows) | 47.7%; 67.0% (22,172 rows) | later data (the collector to 11-29, day-of only) and the weekend breakfasts. Not split further |
| Stanfood fixed-dictionary vegan share, AY 2024-25 to 2025-26 (B6) | 57% to 51.7% | 57.2% to 51.6% | none |
| Stanfood published vegan share, AY 2025-26 | 34.7% | 35.7% | not checked |
| the "classifier" for Stanfood AY 2025-26 | 0.565 (`inferred_vegan`) | 0.575 (`label_without_tags`) | different label; it shows no fall either |
| overlap fall 2026: services; official vs Stanfood vegan share; Stanfood tag coverage (B6) | 908; 48.4% vs 30.1%; 46.6% | 995; 48.1% vs 27.7%; 44.3% | 87 more services: 82 weekend breakfasts and 5 `outside_published_hours` services that the old filter dropped. The Stanfood side also comes from `source_rows` with v1's placeholder rule and a narrower "tagged" definition. The gap between the two sources holds |
| overlap Arrillaga 2024: services; official vs Stanfood vegan share | 658; 54.8% vs 54.9% | 658; 54.8% vs 54.9% | none |
| entree_today rows, AY 2022-23 | 2,259 | 8,362 | the old filter dropped 6,124 rows as `unknown_no_hours_for_period`; v1's curated schedule keeps them |
| Stanfood allergen missing where the official dish declares it: EGG; SOY (E) | 27-29%; 18% | 27.8-28.8%; 18.0-18.4% | none |
| "[HALAL]" in the ingredients of meat entrees after the tag stopped (E) | 32% | 29.4% | the old figure included forecast menus for 11-30 to 12-04 (45.7% marked). Without them the old table gives 29.5%. The new meat definition is not the cause: an old-style definition on v1 gives 29.9%. From 2026-11-02, when the marker began, the share is 44.9% |
| kosher-tagged rows (I8) | 9 | not reproduced | `is_kosher` is not a v1 column |
| vegan-tagged fall 2026 rows the label contradicts (B4) | 31 of 10,715 (0.29%, 7 dishes) | 47 of 10,853 (0.43%, 10 dishes) | different label. All hand-checked vegan examples are still flagged. Added: Nuoc Cham (10 rows, lists and review disagree), Thai Red Curry Tempeh (9, it declares SHELLFISH), Romesco Sauce (4, review), Eggplant Parmesan (2, review) |
| entree/side rows vegan by their own list but untagged (B4) | 2.7% | 2.3% (100 of 4,314, 18 dishes) | different label (`final_vegan` with basis `own_list`) |
| hand-checked examples found again (07) | 36 | 34 | not on v1: Fish & Chips tagged gluten-free (the maleeka week) and Korean Mushroom Gangjeong (a forecast menu). Servings per example fall where the old count included forecasts (Crispy Korean-Style Tempeh 11 to 8; Chicken Tinga Tostada 13 to 12) |
| sesame oil declared as SESAME | 97% | 98% | not checked |

Pork dishes tagged halal (06): with pork read from `det_contains`, the only one in the tag era is
Beef Bourguignon (Arrillaga and Stern, 2026-09-27). No halal-tagged official fall 2026 row has
"pork" in its name. (research/10 I8 names others from a follow-up script, not from this folder.)

## Files outside the repository

None. The old `05_plant_trend.py` read Stanfood's raw JSON files (`external-datasets/stanfood/raw/`);
the port reads the same rows from the v1 table `source_rows` instead.
