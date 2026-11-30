# Follow-up experiments: vegetarian trend, protein mix, fish, halal, Jain, hard-coded ingredients

**Exploratory, agent-written experiments, not the article's analysis** (see `../README.md`).

This folder holds the second round of checks on claims from the first round of experiments. Most
of it reads dish *names*, because names are the one field every source has: the protein families
a name mentions (`common.families`, this folder's own word list, regrouped from the old pipeline's
meat and seafood lexicon), the meat-free share of lunch and dinner entrees over time, the protein
mix of rotating entrees, fish species and plant proteins. It also checks whether the name-based
measure agrees with the ingredient lists and across sources on the same services, and reads the
ingredient lists themselves: hard-coded or rule text in place of a recipe, mushroom blending in
ground-beef dishes, halal signals before and after the site stopped publishing the tag,
ingredients a student avoiding pork, beef or alcohol would not expect, and what a Jain diner can
verify. Two scripts are the coordinator's independent re-counts of numbers from other angles.

## Running

```sh
uv run tools/experiments/followup/trends.py     # or: just experiment followup/trends.py
```

On the shared laptop, prefix each run with `GENTLE=1 taskpolicy -b`. Scripts can run in any order:
each one computes the classification it needs (`common.classified_rows()`), so the old
intermediate file `out/classified.parquet` is gone. Output goes to
`data/build/experiments/followup/chart_data/` (tables) and to the terminal; nothing is written
anywhere else. No script needs a file outside the repository.

## Scripts

Each script was ported from the file of the same name in the old `analysis/followup/`, except the
two `verify_*` scripts, which come from the old `analysis/_verify/` (`v_diet.py`, `v_halls.py`).
Every docstring lists its changes of method.

| script | question | status |
|---|---|---|
| `common.py` | Shared helpers: `families()` and its word lists, `lunch_dinner_rows()`, `classified_rows()`, `service_table()` (standing entrees per term), `term_label()`, `tag_text()` | ported with changes: the helpers the old scripts imported from `protein.py` and `trends.py`, in one file; dish roles come from `experiments.diet.common` |
| `protein.py` | Which protein families do lunch and dinner dish names mention, and does the word list sort common names sensibly? | ported with changes: prints only; no longer saves `classified.parquet` for the other scripts |
| `trends.py` | How have the meat-free share and protein-family presence of lunch and dinner entrees moved by term, at Arrillaga and at all halls, over all and over rotating entrees? | ported with changes: v1 terms |
| `protein_rotating.py` | Which families do rotating entrees name per term, and which kinds of seafood? | ported with changes: v1 terms |
| `chicken_check.py` | Is the rise in chicken one daily item, Grilled Chicken, and when did it start at each hall? | ported with changes: v1 terms |
| `validate_names.py` | How well does "a meat word in the name" agree with the label from the dish's own ingredient list? | ported with changes: `det_vegetarian` with `det_basis = 'own_list'` replaces the old classifier's `inferred_vegetarian`; no maleeka_sql; prints the agreement share |
| `overlap.py` | On services two sources both list, do the name-based measures agree? | partly ported: the November 2025 window (maleeka_sql) cannot be made; source rows from `experiments.dishes.common.source_rows_in_scope()` |
| `hardcoded.py` | Where is the ingredients field not a recipe for the dish served (shared strings, rule text, template items, protein named but not listed, reused recipe codes, frozen cards)? | ported with changes: tags as `tag_text` instead of `diet_flags`; `recipe_code` |
| `fish.py` | Which fish species were served, and when did one replace another? | ported with changes: v1 terms |
| `beef_mushroom.py` | Are ground-beef dishes blended with mushrooms, and has that changed? | ported with changes: the "Nov 2025 – Feb 2026" period is empty on v1 (maleeka_sql) |
| `plant_protein.py` | Which plant proteins and meat replacements were served, and how did the mix change? | ported with changes: v1 terms |
| `halal.py` | How could a Muslim student tell whether a meat dish is halal, and how did that change? Which halal-tagged dishes contradict the tag? | ported with changes: v1 `source_rows`; the maleeka_sql week cannot appear; adds the three-phase split research/10 reports |
| `hidden.py` | Which official fall 2026 dishes list pork, beef stock or alcohol not suggested by the name? Where does "kosher" appear? | partly ported: the kosher-tag count cannot be made (`is_kosher` is not a v1 column); the text search remains |
| `jain.py` | What can a Jain diner find: the two template lines against dishes whose own list is Jain-compliant? | ported with changes: `OFFICIAL_2026`; no `description` column |
| `verify_diet.py` | Re-count: the share of each hall's official fall 2026 rows that declares no top-9 allergen | ported with changes (from `_verify/v_diet.py`): whole allergen codes; its unfinished second part had no code to port |
| `verify_halls.py` | Re-count: the Jaccard overlap of Arrillaga's and Branner's dinners, by period | ported with changes (from `_verify/v_halls.py`): v1 terms instead of calendar quarters |

## Choices of v1 columns

- **Rows.** `common.lunch_dinner_rows()` is the `menu` view in `shared.DEFAULT_SCOPE`, lunch and
  dinner, without Thanksgiving week 2026 (`experiments.diet.common.BREAK`). The old filter
  (`service_validity` ok or unknown hours, not a placeholder, not a forecast) is the nearest
  equivalent. Scripts that read ingredient lists keep their old scopes (every row for
  `hardcoded.py` and `hidden.py`; `in_default_scope` for `beef_mushroom.py` and `jain.py`).
- **Terms.** v1's `term` (Winter from Jan 1, Spring Mar 26, Summer Jun 16, Fall Sep 15) replaces
  the old month-based terms (Fall = Sep–Dec, Winter = Jan–Mar, Spring = Apr–Jun, Summer = Jul–Aug).
  Labels are printed as "Fall 2024".
- **Kept as the experiment's own definitions**: the protein families (`common.families`, not
  `experiments.dishes.common.proteins()`, whose groups differ), the standing-entree rule (on 30%
  of a hall, meal and term's services, not `is_always_on`), and every word list in the scripts
  (species, plant-protein categories, ground-beef and blend patterns, Jain word lists, pork and
  alcohol patterns).
- **Tags.** Read through `shared.is_true` (a missing tag is not tagged). `common.tag_text()`
  prints them in place of the old `diet_flags`.
- **Ingredient label** (`validate_names.py`): `det_vegetarian` (ingredient lists and allergen
  codes only, never a tag) with `det_basis = 'own_list'`.
- **Each source's own rows** (`overlap.py`, `halal.py`): `experiments.dishes.common.source_rows_in_scope()`
  for names; `halal.py` needs the ingredient lists too, so it queries `source_rows` with the same
  forecast and defect exclusion and no schedule filter, as the old script had none.

## What changed from the old table

Every script was run to completion on the tables in `data/build/` on 2026-11-29 (the menu runs to
2026-11-29). Old values are from the old folder's saved outputs (`followup/out/*.txt`,
`followup/chart_data/`) and from `research/10-explainer-angles.md` (sections B and I) in
`~/stanford-dining-data-exploration`. Causes were checked against the old frozen table
(read-only), except where marked "not checked".

**Base rows.** The lunch and dinner rows behind the name-based scripts went from 160,892 to
154,522. By source: Stanfood 2026 −6,602 (services v1's curated schedule calls unscheduled, and
fragments of 3 dishes or fewer), maleeka_sql −1,231 (not a v1 source; the same week is in
Stanfood's +1,947 for 2025), Stanfood 2024 −478; every official source is the same to within
3 rows. **Fall terms** start on Sep 15 instead of Sep 1, so the old Fall 2026 had 14 more days of
Stanfood (1,096 against 996 all-hall services). Re-counting Ricker on the old table from Sep 15
reproduces v1 exactly (chicken on 0.63 → 0.56 of services).

| figure (research/10 item, or old output) | old | v1 | cause of a material change |
|---|---|---|---|
| Arrillaga rotating meat-free share: AY24-25 peak; AY25-26; fall 2026 (I2) | ≈0.70; 0.56–0.66; 0.62 | 0.69–0.71; 0.55–0.65; 0.62 | none |
| Arrillaga meat-free rotating entrees per meal: Winter/Spring 2024; AY25-26 on (I2) | 2.9–3.1; 1.85–1.95 | 2.91–3.10; 1.85–1.91 | none |
| All halls rotating meat-free share: AY24-25; AY25-26 and fall 2026 (I2) | 0.65–0.66; 0.60–0.62 | 0.65–0.66; 0.60–0.62 | none |
| All halls rotating meat-free / meat entrees per meal, AY24-25 → later (I2) | 2.2 → 1.8–2.0; 1.14–1.20 → 1.20–1.33 | 2.10–2.24 → 1.83–1.99; 1.15–1.20 → 1.20–1.33 | none |
| By hall, fall 2026, all entrees: Stern meat-free; Lakeside meat-free, beef, pork (I2) | 0.705; 0.598, 29%, 35% | 0.700; 0.578, 30%, 34% | Fall from Sep 15 (Lakeside 140 → 134 services) |
| Rotating entrees, all halls, share of L/D with chicken, F24 / S25 / F25 / S26 / F26 (I3) | 0.57 / 0.59 / 0.55 / 0.59 / 0.59 | 0.57 / 0.60 / 0.56 / 0.59 / 0.57 | Fall from Sep 15 |
| The same, beef; pork; seafood (I3) | .16/.19/.20/.22/.19; .19/.19/.20/.21/.22; .18/.10/.18/.16/.15 | .16/.18/.19/.22/.20; .19/.19/.21/.22/.21; .18/.10/.18/.16/.14 | none |
| Arrillaga beef presence, fall 2024 → spring 2026 → fall 2026 (I3) | 0.12 → 0.31 → 0.21 | 0.12 → 0.33 → 0.21 | none |
| Chicken on all-hall L/D, AY25-26 on; Arrillaga, FloMo, Wilbur fall 2026; Stern, Ricker, Branner (I1) | 82–84%; 99–100%; 63% | 82–84%; 100%; 64%, 56%, 64% | Ricker: Fall from Sep 15 (checked, above) |
| Grilled Chicken first listed (I1) | 2025-09-20/22 | 2025-09-20 (Arrillaga, Ricker, Wilbur), 09-22 (others) | none |
| Name vs ingredient label agreement, official 2025-26; entree.today (I) | 838/866 (96.8%); 544/556 (97.8%) | 755/790 (95.6%); 519/541 (95.9%) | different label (`det_vegetarian`, own list) and no maleeka_sql. Not split further |
| Same services: Arrillaga 2024, entree.today vs Stanfood, chicken presence (overlap) | 0.517 vs 0.523 | 0.475 vs 0.481 | the old saved output (02:36) predates the last edit of `families()` in `protein.py` (02:38): the current word list on the old rows gives 0.475, as v1 |
| Same services: rotating meat-free share, official vs Stanfood, Mar 2025; May 2025; fall 2026 (I) | 0.637 vs 0.634 (155); 0.624 vs 0.608 (370); 0.597 vs 0.632 (709) | 0.652 vs 0.649 (155); 0.612 vs 0.615 (136); 0.614 vs 0.648 (709) | May: 234 fewer shared services, consistent with `source_coverage` (244 of kevintran's 387 lunches and dinners are forecasts, which v1 leaves out); all windows: the standing set follows v1 terms. The two sources still agree within 0.04 |
| Same, Nov 2025 (maleeka_sql vs Stanfood) (I2) | 0.596 vs 0.587; 1.72 per meal | not reproduced | maleeka_sql is not a v1 source |
| Fish on all-hall L/D: 2024 – Winter 2025; AY25-26; fall 2026 (I5) | 19–20%; 13–14%; 9.6% | 19.1–20.2%; 13.0–14.3%; 9.3% | none |
| Salmon on all-hall L/D, fall 2024 → fall 2025 (I3) | 3.0% → 6.8% (research: "3.3% → 6.8%") | 3.0% → 6.3% | Fall from Sep 15 (1,238 → 1,166 services). Not split further |
| Last basa; last tilapia before 2026 (I5) | 2025-04-04; 2025-04-09 | 2025-04-04; 2025-04-09 | none |
| Miso Black Cod first listed (I5) | 2026-09-02 | 2026-09-30 | not checked |
| Plant-protein servings; dishes (I6) | 8,317; 315 | 8,108; 314 | base rows (above) |
| Tofu share of plant-protein servings, Fall 2024 – Spring 2025 → from Fall 2025 (I6) | 59–65% → 45–48% | 59–64% → 45–48% | none |
| Jackfruit on L/D, fall 2025; tempeh first; Impossible first; seitan (I6) | 8%; 2025-10-29; 2024-12-05; none | 8.1%; 2025-10-29; 2024-12-05; none | none |
| Processed analogues on L/D, every term (I6) | 17–22% | 17–23% | none |
| Fall 2026 by hall: Casper any plant protein; Branner Beyond, tofu (I6) | 93%; 21%, 17% | 93%; 21%, 17% (table identical) | none |
| Ground beef, blend share: 2022-23, 2023-24, Fall 2024, Spring 2025, Fall 2026 (I7) | 21%, 33%, 75%, 54% (43), 34% | 21%, 33%, 75%, 53% (36), 34% | Spring 2025: kevintran's forecasts left out |
| Ground beef, Nov 2025 – Feb 2026 scrapes (I7) | 75% blend (8 servings) | no rows | maleeka_sql is not a v1 source; deanbarrow's one day lists no ground-beef dish |
| Halal: meat entrees with a signal; L/D with none; meals, three phases (I8) | 85% / 0% / 64%; 6.5% / 100% / 19%; 474 / 171 / 254 | 84.7% / 0% / 68.6%; 6.5% / 100% / 16.8%; 474 / 171 / 340 | the old script printed two phases (474 / 497 meals); research/10's third phase is not in its output. Phase 3 gains later data (to 11-29) |
| Halal, two phases: L/D with no halal meat entree (old output) | 6.5% / 45.5% (474 / 497 meals) | 6.5% / 44.6% (474 / 511) | later data |
| Grilled Chicken from 10-20: halal text; no signal (I8) | 61%; 39% | 63%; 37% | later data |
| Halal-tagged dishes whose ingredients contradict it (I8) | 13 dishes, 20 rows | 9 dishes, 15 rows | the 4 lost (Pork Vindaloo, Char Siu Pork, Pork Chile Verde, Chick'n Bulgogi) are maleeka_sql rows. Beef Bourguignon is still there |
| Pork/lard/gelatin, no pork word; beef stock; alcohol, fall 2026 (I8) | 29 dishes, 277 servings; 5, 34; 36, 143 | identical | none |
| Kosher-tagged rows (I8) | 9 | not reproduced | `is_kosher` is not a v1 column |
| Rows mentioning "kosher" in name or ingredients (old output) | 179 | 146 | the old count also searched `description` and forecast rows. Not split further |
| "Jain" in any name or ingredient list (I8) | none | none | none |
| Jain template first dates (I8) | 2026-01-29 Arrillaga, Wilbur → 02-16 FloMo; never at Branner or EVGR | same; plus Branner 2026-09-15 | Branner's is 2 Stanfood rows filed under Breakfast on a day whose meal labels v1 marks as rotated (`meal_label_suspect`); every template row at a breakfast is such a row. At Branner's lunches and dinners: still none |
| Templates at Casper L/D since 02-16 (I8) | 33–40% | 30–36% | not checked |
| Jain: compliant rows; unverifiable dish rows; strict per hall, Branner none, Ricker none (I8) | 37.6%; 49%; 96%, 35% | 37.6%; 49.3%; 96%, 35% (tables identical) | none |
| Rows with ingredients: 2025 scrapes; 2026 official (hardcoded) | 7,979; 25,611 | 3,809; 23,905 | 2025: kevintran's 2,608 forecast rows and maleeka's 1,562 rows; 2026: 2,028 forecast rows out, 322 rows of later collector days in |
| Protein in the name, not in the ingredients (hardcoded) | 49 dishes, 615 rows | 24 dishes, 221 rows | the old saved output (02:37) predates the last edit of `families()`; the dishes it loses are the false positives that edit fixed (chicken apple sausage as pork, short ribs as pork, steak-cut fries as beef). The examples research/10 cites "after fixing" (Pasta Bolognese 116 rows, Spaghetti and Meatballs 5, Clam Chowder & Bread Bowl, Korean BBQ Chicken, "CHICEKN") are all still found |
| Soup of the Day; Composed Salad; Grilled Vegan/Vegetarian rows (I4) | 897; 994; 528 | 780; 867; 496 | forecast rows and later data. Not split further. Soup of the Day is untagged on 100% (old 99%) |
| Dishes listed ≥ 10 times with one unchanging text: 2026 official; 2025 scrapes (hardcoded) | 0.442; 0.748 | 0.484; 0.947 | the 2025 era lost maleeka and most of kevintran; not split further |
| Branner rows with no top-9 allergen; other halls (B3, `verify_diet`) | 99.7%; 49–61% | 99.7%; 48.8–60.5% | none |
| Arrillaga–Branner dinner overlap: H1 2025; from fall 2025 (B3, `verify_halls`) | 0.84–0.86; 0.06–0.09 (quarters) | 0.83–0.87 (Winter, Spring 2025); 0.07–0.11 (terms) | periods are terms, not calendar quarters (the old per-quarter output was not saved, so the 2025 Fall value of 0.11 is not compared). Not split further |

Numbers research/10 cites for this folder that **no old script or saved output here produces**:
the breakdown "27% of lunch/dinner lines carry no recipe (18,776 lines): 11.2% / 9.0% / 3.7% /
3.3%" and "11.5% of Arrillaga entree cards listed a single item" (I4); "a Grilled Chicken Station
at 6/171 (Mar 2025) and 5/387 (May 2025) services" (I1); the three-phase halal table (I8, now
printed by `halal.py`). The pasted batch recipe for "Spicy Gochujang Korean Chicken Wings" (I4) is
a menu listed for 2026-12-02, a forecast, so it is not on the v1 `menu` view.

## Files outside the repository

None. Every script reads only `data/build/`.
