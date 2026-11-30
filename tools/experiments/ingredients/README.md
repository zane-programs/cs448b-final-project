# Ingredient experiments: prevalence, drift, marketing words, hidden animal products

**Exploratory, agent-written experiments, not the article's analysis** (see `../README.md`).

This angle read the ingredient strings the menus publish. It asked what is in nearly everything
(salt, garlic, seed oils, sweeteners, soup bases) and how long the lists are by dish type and
hall; which plant-sounding dish names hide an animal product; which sourcing and marketing words
("ABF", "grass-fed", "halal") and brand names appear in the strings, and how they vanished from
Arrillaga on 2022-09-14; how the same dish's ingredient list changed between 2022-24 and 2026
and within fall 2026; how often synthetic dyes, HFCS and salt appear; how the halal marker inside
the strings relates to the published tag; and how three outside datasets (the SCOOPS and PLATES
studies, a 2024 nutrition snapshot) line up with the menus. Ingredient strings exist only for
entree.today (Arrillaga, 2022-05 to 2024-12), a few 2025 scrapes and the official site from
2026-09-15; Stanfood has none.

## Running

From the repository root, in this order (`build_tables.py` first; `salt_trend.py` after
`drift.py`; `chart_tables.py` last). The others can run in any order after `build_tables.py`.

```sh
uv run tools/experiments/ingredients/build_tables.py     # or: just experiment ingredients/build_tables.py
uv run tools/experiments/ingredients/prevalence.py
uv run tools/experiments/ingredients/hidden_animal.py
uv run tools/experiments/ingredients/marketing.py
uv run tools/experiments/ingredients/drift.py
uv run tools/experiments/ingredients/dyes.py
uv run tools/experiments/ingredients/claims_cutover.py
uv run tools/experiments/ingredients/halal_marker.py
uv run tools/experiments/ingredients/side_datasets.py   # needs files outside the repository (below)
uv run tools/experiments/ingredients/extras.py
uv run tools/experiments/ingredients/salt_trend.py      # reads drift.py's pairs
uv run tools/experiments/ingredients/chart_tables.py    # reads drift.py's and claims_cutover.py's pairs
```

On the shared laptop, prefix each with `GENTLE=1 taskpolicy -b`. Each script prints its results
and writes CSVs to `data/build/experiments/ingredients/` (`chart_data/` for the tables the old
scripts called chart-ready, `tables/` for the two intermediate tables of `build_tables.py`).
Nothing is written anywhere else.

## How a dish's ingredients are read

`build_tables.py` makes one row per **recipe version**: an (era, dish_key, recipe_code,
ingredient string) as listed on the v1 `menu` view, with its dates, halls and number of in-scope
rows (`in_default_scope`). Its ingredients are v1's **leaf terms** (`diet_lists.terms`, parsed by
`tools/pipeline/diet.py`), and each term is also **folded** by `common.fold` (singular words, a
few synonyms, allergen notes and halal markers removed), because the experiment's ingredient
families are regexes written for that form. The old folder's own parser (`ingparse.py`) is gone;
two things it did that v1's terms do not are in `common.py`: `fold` (the old `canon`) and
`sub_lists` (the bracket structure, for the oyster-sauce check). `drift.py` alone re-parses the
string with v1's `leaf_terms` after removing allergen notes, for the reason given in its
docstring; the oyster-sauce check also removes them first.

The **eras** are a property of the source (`common.ERA_OF_SOURCE`): `entree` = entree_today,
`scrape2025` = flammingfrost, kevintran, deanbarrow, `official26` = neilmin and collector.
Word lists that define a result (ingredient families, dish types, claim and brand words, dye
and HFCS patterns, the "sounds plant-based" name rule, the drift tags) are the old scripts' own
and are kept unchanged.

## Scripts

| script | question | status | why |
|---|---|---|---|
| `common.py` | helpers shared in the folder | ported with changes | Eras, output folders and loaders for the v1-based tables; families and dish types unchanged; `fold` and `sub_lists` take over from `ingparse.py` |
| `ingparse.py` | parse a string into a tree | not ported | Replaced by v1's parser (`diet_lists.terms`, `pipeline.diet`). Its `canon` lives on as `common.fold`; its tree is replaced by `common.sub_lists` where nesting matters |
| `run_all.sh` | run everything | not ported | Replaced by the order above |
| `build_tables.py` | recipe versions and their terms | ported with changes | Rows from `menu` (no forecasts, no borrowing); terms from `diet_lists`; versions keyed by the string as published; placeholder = `is_placeholder` or the old placeholder-text rule (kept: v1 has no text rule and "chef's choice soup of the day" is not a placeholder name) |
| `prevalence.py` | what is in everything; list length by dish type and hall | ported with changes | Leaf terms instead of every tree node, so heads of expanded sub-lists ("soup base (...)") no longer count; `n_dishes_top_level` dropped (v1 keeps no depth); list lengths count leaves only |
| `hidden_animal.py` | plant-sounding names hiding animal products; oyster sauce; sides | ported with changes | Detection from v1's per-term classification (`data/build/diet_terms.csv`) instead of 15 regexes, with "contains" and "may contain" kept apart; name rule kept; `p_vegetarian`/`p_vegan` (old name model) replaced by `final_vegetarian`/`final_vegan`; the "inside" column dropped |
| `marketing.py` | sourcing claims and brands in the strings | ported | Same word lists. The US Foods check uses recipe codes starting "USF" (v1 has no `item_id_kind`) |
| `drift.py` | the same dish with a different list over time | ported with changes | Sets of leaf terms; allergen notes removed before parsing; comparison C by `recipe_code` |
| `dyes.py` | synthetic dyes and HFCS by week | ported | Same patterns; in-scope rows |
| `claims_cutover.py` | did the claims vanish on 2022-09-14? | ported | Same patterns; weekly shares over in-scope rows |
| `halal_marker.py` | halal tag against "[ HALAL ]" in the strings | ported with changes | "Meat" is `final_vegetarian = 'no'` instead of the old classifier's `inferred_vegetarian = 'no'` |
| `side_datasets.py` | SCOOPS, PLATES, StanfordNutrition against the menus | partly ported | PLATES (`.xlsx`) is not read: openpyxl is not in this project's environment, and adding it is outside this folder. Everything else is ported; nutrition dishes join by v1's `dish_key` |
| `extras.py` | families by dish type; meat words in vegan-tagged dishes | ported with changes | Leaf terms, so meat words in an expanded head ("chicken seasoning (garlic, ...)") are no longer seen |
| `salt_trend.py` | is salt being added? | ported | The maleeka row (2025-H2) is gone: not a v1 source |
| `chart_tables.py` | ingredient -> dishes index; hand-picked drift pairs | ported with changes | `top_level`/`inside` dropped; the old one-line notes kept as `old_note`, not checked against v1 |

## What changed from the old table

Old values are from the old scripts' saved logs and CSVs (`analysis/ingredients/out/`, `chart_data/`)
and from `research/10-explainer-angles.md`; new values are from running the ported scripts on the
v1 tables built in `data/build/` on 2026-11-29. "Dishes" are distinct `dish_key`s.

| result | old | new | cause of a material change (checked) |
|---|---|---|---|
| official26 dishes with a non-placeholder list (denominator) | 1,366 | 1,322 | The 45 dishes only in the old table are all collector forecasts first listed after 2026-11-29 |
| scrape2025 dishes | 860 | 509 | maleeka is not a v1 source (107 dishes, plus 14 shared with kevintran) and kevintran's forecast rows are left out (230 dishes) |
| entree in-scope rows ("served") | 14,292 (`ok`) | 21,585 | The curated schedule keeps the 7,375 rows the old rule marked `unknown_no_hours_for_period` (Arrillaga, mostly 2023-01 to 2023-08) and 292 weekend-breakfast rows |
| Fall 2026: salt / garlic / a seed oil | 81.0% / 63.9% / 63.7% | 80.9% / 63.7% / 63.6% | - |
| Fall 2026: butter / extra-virgin olive oil | 10.2% / 0.7% | 10.0% / 0.6% (8 dishes) | - |
| Fall 2026: any added sweetener; salads with one | 34.6%; 63.3% of 79 | 34.0%; 62.2% of 74 | - |
| Fall 2026: "soup base / bouillon"; vegetable soup base | 13.5%; 9.4% | 11.7%; 7.6% | v1 drops the head of an expanded item, so "vegetable soup base (salt, ...)" counts as its parts. Same for "generic vegetable oil" (8.6% -> 7.0%) |
| Citrus Herb Yellow Rice: chicken soup base | 17 rows, 7 halls | 12 in-scope rows, 7 halls | Old rows ran to 2026-12-04 with forecasts; v1's last listing is 2026-10-26 |
| Hearty Minestrone beef stock + gelatin; Braised Bok Choy chicken soup base; Creole Corn Maque Choux bacon | found | found | - |
| Plant-sounding names with a hidden meat category, official26 | 13 dish-category hits over 5 regex categories | 41 dish-category hits (35 dishes) over 7 categories ("contains") | Not comparable: v1 flags any meat term, including the main protein of names the name rule misses (Carne Asada Tacos, Gyudon); the old regexes looked only for stocks, bases, fats and sauces |
| "oyster sauce" followed by its contents, official26 | 3 dishes: 1 oyster, 1 mushroom, 1 neither | 2 dishes: 1 oyster (Filipino Lumpia), 1 mushroom (Thai Red Curry Beef) | The old "neither" (Vietnamese Bun Cha) is an allergen note, `oyster sauce [ soy , wheat ]`, not contents; the port removes such notes first |
| Sides without animal words with a meat category / any animal category (grain; vegetable) | 1 of 91, 6 of 244; 15, 39 | 2 of 90, 6 of 239; 15, 37 | v1 categories instead of the old columns |
| Drift A: identical lists among dishes in both eras | 13 of 359 | 12 of 349 | - |
| Drift B: changed dishes within entree | 155 | 153 | - |
| Drift C: recipe codes whose first and last list differ | 93 of 1,410 (6.6%) | 57 of 1,362 (4.2%) | **The 6.6% does not hold.** All 57 are among the old 93. Of the 36 others, 7 compare with a forecast menu, 23 differ only by allergen words from the collector's notes, which the old parser did not always remove, and 6 by sub-list heads or halal-marker text. With v1's `diet_lists.terms` as they are (notes not removed), 92 (6.8%) |
| Black Bean Burger: vegan in 2023, egg + milk protein in 2026; Fall Harvest Salad: HFCS and Yellow 5/6 | found | found (drift A) | - |
| Claims cut-over 2022-09-14: in-scope rows with a claim before / after | 717 of 2,931 (24.5%) / 8 of 10,966 (research/10 cites 22.8% / 0.1%) | 717 of 2,906 (24.7%) / 18 of 18,130 (0.10%) | "After" has more rows: the schedule rule (row 3 above). The share barely moves |
| Cut-over pairs: dishes with a claim before / listed again / claim kept / identical but for the claim words | 101 / 74 / 3 / 54 | 101 / 74 / 3 / 54 | - |
| "halal" in strings, official26 dishes (all halls; Arrillaga) | 38; 13 | 62; 36 | The old versions were keyed by the string with halal markers removed, and the script read each version's first raw string, often the earlier neilmin one without the marker. 70 old raw strings say halal |
| "non-halal / not halal", official26 dishes | 26 | 51 | Same cause |
| Synthetic dyes, fall 2026 rows | 50 of 22,224 (0.22%; research/10 says 0.27%) | 48 of 21,634 (0.22%) | - |
| "[HALAL]" in strings as a share of not-vegetarian rows, weekly from 2026-11-02 | 0.21-0.28 | 0.15-0.19 | Larger denominator: v1's `final_vegetarian` is `no` (from the published tag) for "chef's choice composed salad" and "chef's choice soup of the day" (about 140 rows a week), which the old classifier left unknown |
| Halal tag absent from official rows | from 2026-10-20 | from 2026-10-20 (321 tagged rows that week, then 0) | - |
| Chicken dishes marked halal in strings from 2026-11-06 | 44 of 108 | 40 of 90 | No forecasts after 2026-11-29 |
| Vegan-tagged official26 dishes with a meat word in a term | 54 of 647 | 38 of 631 | v1 drops expanded heads such as "chicken seasoning (...)" (9 vegan-tagged dishes have it in their string) |
| Drift A pairs that add salt / where salt is the only change | 90 / 47 | 89 / 46 | - |
| Salt in distinct dishes, official26 (other halls; Arrillaga) | 80.4%; 87.1% | 80.4%; 87.0% | - |
| Protein mix: chicken share of meat-dish rows, Stern fall 2026; all halls | 54.7%; 66.3% | 54.9%; 66.3% | - |
| Arrillaga 2022-05 to 2023-05 meat-dish rows | 507 | 1,262 | The schedule rule (row 3) |
| SCOOPS weighed chicken, Fall 2022 / Spring 2023 | 55.4% / 60.2% | 55.4% / 60.2% | Same files |
| Fall 2026 lunch/dinner services with chicken | 84.0% of 1,165 | 84.1% of 1,085 | - |
| Nutrition dishes with an ingredient list; Spearman kcal vs list length | 45 of 49; 0.53 | 44 of 49; 0.53 | - |
| Ingredient -> dish index | 27,324 rows, 1,247 ingredients | 25,760 rows, 1,096 ingredients | Leaf terms and fewer dishes |
| Hand-picked drift pairs found | 22 rows | 22 rows, none missing | - |

Not from this folder: the SCOOPS "about 18% less meat served" in research/10 is not computed by
any script here (it is not in the old log), so it was not checked. The ingredient items of
research/10 section B other than B5 (labels contradicted by ingredients, alcohol words) and the
"hard-coded ingredients" follow-up (I4) come from `analysis/diet/`, `analysis/followup/` and
`analysis/context/`, and are ported with those folders.

### A v1 parsing effect worth knowing

From 2026-11-06 the collector appends allergen notes to its strings. A one-part note,
`tofu ( soy )`, stays inside the term as a qualifier (and `common.fold` removes it). A two-part
note, `puff pastry dough ( soy , wheat )`, is read by v1's parser as a sub-list: the head
`puff pastry dough` is dropped and `soy` and `wheat` become terms. 42 of the 3,779 versions here
(all official26) have such a note (`versions.has_allergen_sub_list`). It moves the prevalence
figures very little, but it would have dominated drift C, which is why `drift.py` removes the
notes before parsing.

## Files outside the repository

Only `side_datasets.py` needs any, read with `experiments.shared.extra_input` from
`~/stanford-dining-data-exploration/` (or `$DINING_EXPLORATION_DIR`). Data files only; nothing
under `external-datasets/` is executed.

- `external-datasets/osf-scoops-portion-nudge/weights/weights_summary_2022-12-13.csv`
- `external-datasets/osf-scoops-portion-nudge/weights/day_weights_2022-12-13.csv`
- `external-datasets/osf-scoops-portion-nudge/weights/wt_prep_combined_v2.csv`
- `external-datasets/osf-plates-planetary-plate/PLATES__data.xlsx` (located, but not read without openpyxl)
- `external-datasets/davidmaemoto__StanfordNutrition/food_data.json`
