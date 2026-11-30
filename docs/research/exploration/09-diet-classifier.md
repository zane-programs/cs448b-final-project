# 09 — Ingredient-based diet classifier, label audit, name model, recipe drift

_2026-11-01 · data-engineering pass. Code: `pipeline/diet_classifier.py` (rules + pandas wrapper),
`pipeline/diet_lexicon.csv` (132 rules, each with a reason), `pipeline/diet_eval.py`, `pipeline/diet_gold.csv`
(267 hand-labelled dishes), `pipeline/diet_conflict_review.csv`, `pipeline/train_name_model.py` +
`pipeline/models/name_model.json`, `pipeline/diet_drift.py`, tests `pipeline/test_diet_classifier.py` (192).
All of it runs inside `build_unified.py` as post-processing (idempotent: re-running the classifier or drift step
on the built table reproduces it bit-for-bit)._

**Question:** are the published vegetarian/vegan labels (R&DE's own tags as scraped by NeilMin, FlammingFrost,
maleeka, entree.today; Stanfood's frozen per-foodId tags) sometimes false? **Answer:** yes, but rarely. Of
131,976 rows tagged vegetarian and 97,884 tagged vegan, the ingredient lists contradict the tag on 45 + 45 rows
(0.03–0.05%). On manual review **17 vegetarian and 23 vegan rows are confirmed label errors** (10 distinct
dishes), 8 + 5 are probable, the rest ambiguous. The commonest patterns are **honey in a "vegan" glaze** and
**chicken in a dish tagged vegetarian**. Stanfood showed no confirmed error: its apparent conflicts were recipe
variants (see §4.1).

## 1. Method

**Parsing.** Ingredient strings are split on top-level commas/semicolons; `(…)`, `[…]`, `{…}` become nested
children (unbalanced brackets tolerated); labels such as `contains 2% or less of:` / `filling:` are dropped.
Each item is normalised (NFKD accents stripped, lower-case, apostrophes removed so *cow's milk* = *cow milk*,
punctuation → space, every word singularised by one deterministic function that is also applied to patterns).
Scare-quoted words (`meatless "beef" crumbles`, `mozzarella “cheese”`) are tagged as analogues.

**Lexicon** (`diet_lexicon.csv`, one row per rule: `rule_id, pattern, effect, category, scope,
defer_to_children, ignore_context, resolve_allergens, suppresses, reason`):

| effect | rules | examples |
|---|---|---|
| `not_vegetarian` | 30 (incl. 1 weak dish-type rule: bolognese, paella, pho, ramen, French onion soup, …) | meat/poultry words, cuts, cured meats, fish & shellfish species, fish/oyster sauce, shrimp paste, dashi/bonito, Worcestershire, Caesar, lard/tallow/fats, gelatin/marshmallow, carmine, demi-glace/au jus, bones/casings, animal rennet |
| `not_vegan` | 10 | milk derivatives (buttermilk *is* dairy), caseinate/whey/lactose (not neutralised by "non-dairy"), butter, ~60 cheeses, yogurt/crema/ranch/alfredo, egg, mayo/aioli, honey/beeswax, shellac |
| `ambiguous_*` → unknown | 16 | broth/stock/base/gravy without a species, bare "sauce"/"dressing", placeholders ("please refer to packaging", "Not listed"), seasonal vegetables, kimchi, Thai curry paste, furikake, chocolate, margarine/butter flavour, non-dairy creamer, pesto, egg substitute, egg pastas/breads/pizza dough |
| `additive_*` | 7 | natural flavours, mono/diglycerides, L-cysteine, lactic acid, vitamin D3, sugar (bone char), sprinkles: **unknown only with `strict_additives`** (default off; recorded in `diet_evidence`) |
| `rennet*` | 3 | parmesan/pecorino/grana/gorgonzola/… → not vegetarian, unspecified enzymes/rennet inside a cheese → unknown, **only with `strict_rennet`** (default off) |
| `plant_override` | 45 | peanut/nut/seed/cocoa/shea butter, butter beans, butternut, eggplant, cream of tartar, plant milks/creams, oyster mushrooms, chicken-of-the-woods, goat/sheep cheese (dairy, not meat), duck sauce, buffalo sauce, steak sauce/seasoning, tofu/cauliflower steak, "chicken seasoning" (a spice blend in every expanded R&DE recipe), "beef style … base", "No Chicken" base, hamburger bun, chickpea, sugar snap, honeydew, Swiss chard, romano beans, bean curd, chicken-fried tofu, "al pastor marinade" / "butter chicken sauce" (sauces named after meat dishes), dairy "substitute"s |
| `context` | 21 | `vegan`, `plant-based/forward/powered`, Beyond, Impossible, Gardein, Mindful, Just Egg, `meatless`, `vegetarian`, `veggie/veg`, `dairy-free`, `egg-free`, `allergen free` (= no milk/egg/fish), dairy-free brands, aquafaba, quoted analogues; `may contain` (no → unknown); shared-equipment/facility statements (ignored) |

Matching rules: a context marker neutralises only animal words *after* it in the same item ("assorted meat and
vegetarian pizza" is still meat); an override neutralises only inside its own span and only the listed
categories (goat cheese stays dairy); the longest match wins ("ranch dressing mix" (ambiguous) beats "ranch");
an item whose head is a named preparation (`… sauce`, `marinade`, `seasoning`, `base`, `paste`, …) and that has a
sub-ingredient list defers to its children (`chicken seasoning (garlic, salt, onion, …)` is spices; `caesar
dressing (…, anchovies, …)` is still caught by its child); `X or Y` with a plant alternative turns a "no"
into "unknown" ("ghee or oil").

**Allergen evidence.** Declared allergens only (never `trace_allergens` / shared equipment): MILK/EGG →
not vegan, FISH/SHELLFISH → not vegetarian. Works for Stanfood (100% allergen coverage). An allergen code that
contradicts an explicit analogue in the recipe or name (EGG on *Plant Powered "Eggs"* made of mung-bean protein)
is discounted to "unknown". Allergen data also *resolves* ambiguities: unexpanded "chocolate chips" with no MILK
code is consistent with vegan; unexpanded kimchi with no FISH/SHELLFISH code is consistent with vegetarian.

**Dish names** (only "no", low confidence 0.5): the same lexicon at name scope, scare quotes and plant markers
respected (*Cajun Chick'n*, *Vegan 'Meatballs'*, *Beyond Burger*, *Barbacoa Tofu*, *Mushroom Bolognese* all
pass). Strong words (chicken, bacon, BLT, …) and weak dish-type words (paella, jambalaya, …; dropped entirely if
the name has any plant marker) both make a `consistent_yes` from an ingredient list `unknown` (the list is
probably incomplete — *Pasta Bolognese* listed as just "pasta"), and give a "no" only when the row has no
ingredients at all.

**Borrowed ingredients** (rows without ingredients: 94% of Stanfood rows get a donor). The dish name is
normalised (`borrow_key`: all words kept, so *Vegan Mac & Cheese* ≠ *Mac & Cheese*) and matched to every
ingredient-bearing adapter row (incl. fully overlapped matmat202/mayahg rows). Donor choice: **a donor whose
MILK/EGG/FISH/SHELLFISH codes contradict the row's own allergens ranks last**, then nearest date, same hall,
source priority. Borrowed dairy/egg/seafood evidence that the row's own allergen data contradicts is
discounted (the donor is another recipe variant). Donor source/date/gap are recorded; confidence 0.8 ("no") /
0.6 ("yes") minus up to 0.25 for staleness (median gap for Stanfood 38 days).

**Combination per diet:** own-ingredient "no" > allergen "no" > borrowed "no" > (no ingredients at all) name
"no"; otherwise the ingredient status, made "unknown" by a contradicting name. `consistent_yes` only ever comes
from an ingredient list (own or borrowed) or, in the fallback, from the name model (§5).

**Columns added to `dishes`:** `inferred_vegetarian`, `inferred_vegan` ∈ {no, consistent_yes, unknown};
`vegetarian_basis`, `vegan_basis`, `diet_evidence_basis` ∈ {ingredients, borrowed_ingredients, allergens,
dish_name, name_model, none}; `diet_confidence` (min of the two), `vegetarian_confidence`, `vegan_confidence`;
`diet_evidence` (rule ids + matched text, e.g. `NVG:H_HONEY='honey'`, `additive:Z_SUGAR='sugar'`,
`discounted_by_row_allergens:…`); `diet_donor_source/_date/_gap_days`; **`label_conflict`** (label True, rules
say no: `vegetarian`, `vegan` or both); **`label_missed`** (label False — not NA — and rules say consistent_yes;
weaker); `p_vegetarian`, `p_vegan`, `name_model_version`, `name_model_conflict`; `diet_drift`,
`diet_drift_pattern`. kevintran's all-False flags and Stanfood's absent tags are NA, so they never count as
"label False".

## 2. Gold set and metrics

`pipeline/diet_gold.csv`: 267 distinct dishes, labelled by reading the ingredient list (Stanfood: name +
allergens + the donor recipe shown), stratified: random 55 NeilMin, 55 entree.today, 25 FlammingFrost,
25 kevintran, 20 maleeka, 2 deanbarrow (all it has), 45 trap-word dishes (peanut butter, oyster, Worcestershire,
plant-forward, honey, broth, pesto, kimchi, chocolate, "or oil", …), 40 Stanfood. Gold uses the default
conventions (rennet cheeses vegetarian, sugar/natural flavours vegan; unexpanded curry paste, "ghee or oil", no
recipe = unknown). Gold: vegetarian 140 yes / 105 no / 22 unknown; vegan 102 / 144 / 21.

| | precision of "no" | recall of "no" | classifier unknown | gold unknown | exact agreement |
|---|---|---|---|---|---|
| vegetarian — first run (before any gold-driven change) | 1.000 (104/104) | 0.990 (104/105) | 7.9% | 8.2% | 97.4% |
| vegan — first run | 1.000 (143/143) | 0.993 (143/144) | 7.1% | 7.9% | 96.3% |
| **vegetarian — final** | **1.000** (105/105) | **1.000** | 8.2% | 8.2% | 99.3% |
| **vegan — final** | **1.000** (144/144) | **1.000** | 7.1% | 7.9% | 98.5% |
| vegetarian, `strict_rennet` | 0.929 (8 rennet cheeses become "no"; gold uses the default convention) | 1.000 | 8.6% | | |
| vegan, `strict_additives` | 1.000 | 1.000 | 16.1% | | |

The only first-run miss was *Porchetta* (Stanfood, no recipe; word not in the lexicon); four lexicon edits came
from the gold disagreements (porchetta; "Not listed"/"build your own" are placeholders; schnitzel and malai
dropped as meat/dairy words, because eggplant schnitzel and coconut malai exist), so the final row is partly
in-sample. The independent check is the conflict review (§3). The 4 remaining disagreements are all
yes-vs-unknown: *Kimchi Tofu* listed as "tofu" only, *Kalua Pork Station Condiments* (vegan condiments but a pork
name → unknown), *Fresh Homemade Pasta* / *Dal Makhani* whose lists omit the probable egg / butter.

**Unknown share on the full table** (218,162 rows): vegetarian 11.5%, vegan 13.3%; 8.3% / 10.3% excluding
placeholder rows. Almost all are placeholders and stations ("Composed Salad", "Soup of the Day", "Grilled
Vegan/Vegetarian", "Assorted Allergy-Friendly Items", "Burger Bar" …) and Stanfood names with no donor. With
`strict_additives`: 19.2% / 20.4%.

| source | vegetarian yes / no / unknown | vegan yes / no / unknown |
|---|---|---|
| entree_today | 75.0 / 23.9 / 1.1% | 48.7 / 42.3 / 9.0% |
| neilmin | 65.3 / 18.4 / 16.3% | 45.9 / 37.6 / 16.5% |
| flammingfrost | 72.6 / 23.2 / 4.1% | 52.9 / 43.0 / 4.2% |
| kevintran | 72.5 / 25.2 / 2.3% | 57.9 / 39.8 / 2.3% |
| maleeka_sql | 64.7 / 18.8 / 16.5% | 48.2 / 35.0 / 16.8% |
| stanfood | 68.2 / 19.6 / 12.2% | 49.0 / 37.3 / 13.6% |

## 3. Conflict review and lexicon iteration

Every conflict class was reviewed by hand, row by row (`pipeline/diet_conflict_review.csv`: the 76 final rows
individually + 11 earlier classes). Three rounds:

| round | conflict rows | classifier errors found → fix |
|---|---|---|
| 1 | 391 | **315 rows / 11 classes.** Borrowing picked the wrong recipe variant (Roasted Corn on the Cob butter vs oil 90, Gluten-Free Waffles eggs+milk vs vegan 80, Garlic Noodles oyster sauce vs butter+tamari 71, Roti 12, Dill Potato Salad 4, Egg Rolls 1) → allergen-compatible donors + discount. Curly/straight scare quotes (Plant-Based Shepherd's Pie 24, Shepherd's Pie 7), "mozzarella cheese substitute" (19), EGG code on Plant Powered "Eggs" (4), "Hamburger Bun" (3). |
| 2 | 334 → 76 | (the fixes above) |
| 3 (final) | **76** | **0 classifier errors**: 38 rows confirmed label error, 12 probable, 26 ambiguous |

Conflict rates (rows; denominator = rows whose published tag is True):

| source | vegetarian conflicts / tagged | of which confirmed (probable) | vegan conflicts / tagged | of which confirmed (probable) |
|---|---|---|---|---|
| neilmin (official, 2026) | 27 / 12,607 (0.21%) | 9 (7) | 28 / 8,941 (0.31%) | 16 (1) |
| maleeka_sql (official, Nov 2025) | 3 / 1,152 | 2 (1) | 7 / 861 | 1 (0) |
| flammingfrost (official, Mar 2025) | 0 / 1,738 | 0 | 6 / 1,295 (0.46%) | 6 |
| entree_today (official, 2022–24) | 6 / 16,206 (0.04%) | 6 | 0 / 12,191 | 0 |
| stanfood (third-party) | 9 / 100,262 (0.01%) | 0 (0) | 4 / 74,587 | 0 (4) |
| kevintran | — (no labels) | | — | |
| **all** | **45 / 131,976 (0.034%)** | **17 (8) = 0.013%** | **45 / 97,884 (0.046%)** | **23 (5) = 0.023%** |

By year (vegetarian / vegan conflict rows): 2022 0/0, 2023 6/0, 2024 6/4, 2025 4/13, 2026 29/28 — 2026 dominates
because it is the only period with full-detail daily scrapes of every hall (NeilMin). By hall: Stern 11/13
(7 confirmed vegan), Arrillaga 10/9, Lakeside 9/3 (Garlic Noodle), Florence Moore 5/4, Casper 4/5, Wilbur 3/5,
Ricker 2/3, Branner 1/2, EVGR 0/1. Errors are dish-level, not hall-level: a mistagged recipe is mistagged
everywhere it is served.

### Confirmed label errors (published ingredient list for the same row contains the item)

| dish | source | dates (rows) | halls | published tag | offending ingredient |
|---|---|---|---|---|---|
| Chicken Tinga Tostada | NeilMin | 2026-09-18 → 11-03 (8) | Arrillaga, FloMo, Casper, Ricker, Stern, Wilbur | vegetarian (+halal) | chicken tinga (chicken, tinga sauce …) |
| Crispy Korean-Style Tempeh | NeilMin | 2026-09-23, 10-28 (8) | Casper, Lakeside, Ricker, Stern, Wilbur | vegan | honey (in the gochujang glaze) |
| Char Siu Jackfruit Bowl | FlammingFrost | 2025-03-25 (6) | Arrillaga, Branner, EVGR, FloMo, Casper, Wilbur | vegan | honey |
| Matzo Ball Soup | entree.today | 2023-04-05 → 04-10 (6) | Arrillaga | vegetarian | chicken soup base |
| Plant-Forward Picadillo Burrito | NeilMin | 2026-10-14 → 11-04 (5) | Stern | vegan (+halal) | plant-forward "beef" crumbles (pea protein, **contains egg**) + EGG allergen |
| Creamy Tofu Tarragon | NeilMin | 2026-10-07 (1) | Branner | vegan | chicken base |
| Crispy Korean-Style Tofu | NeilMin | 2026-09-23 (1) | Arrillaga | vegan | honey |
| Smoked Mushrooms & Tofu | NeilMin | 2026-10-17 (1) | Ricker | vegan | honey |
| Roasted Chicken with Bravas Sauce | maleeka | 2025-11-12 (1) | Arrillaga | gluten_free; **vegan** | chicken |
| Fish & Chips | maleeka | 2025-11-09 (1) | Florence Moore | vegetarian (+halal) | battered cod; tartar sauce |

**Probable:** *Garlic Noodle* (Lakeside, NeilMin 2026-09-18 → 11-07 ×6, maleeka 2025-11-13): tagged vegetarian,
lists plain "oyster sauce" (R&DE writes "vegetarian oyster sauce" in 39 other recipes), but its allergens omit
SHELLFISH, so the list may be shorthand. *Plant-Forward Gardein "Beef" Stew* (Lakeside 2026-10-04): vegan,
lists "beef soup base" (other plant-forward recipes write "beef style vegetable soup base"). *Cantaloupe Honey
Mint Agua Fresca* (Stanfood, Stern 2024-04 ×4): vegan tag, honey in the name, no recipe.
**Ambiguous:** *Thai Red Curry Tempeh* (NeilMin ×11: vegan tag and a shrimp-free ingredient list, but allergen
SHELLFISH — one of the two R&DE fields is wrong); *Pasta Marinara* (maleeka ×6: vegan tag, EGG allergen, list
"pasta, marinara, oil"); *California Cobb Salad* (Stanfood ×8, vegetarian tag; the only recipe is NeilMin's
2026-11-06 version with chicken and bacon, 63–939 days later); *Cardamom Panna Cotta* (name → gelatin).

**Error patterns:** (1) honey in sweet glazes on tofu/tempeh/jackfruit tagged vegan: 4 dishes, 16 rows;
(2) poultry or fish in dishes tagged vegetarian/vegan, including chicken bases in soups and sauces (Chicken
Tinga, Matzo Ball, Creamy Tofu Tarragon, Bravas chicken, Fish & Chips); (3) a plant-forward component that
itself contains egg (Picadillo crumbles); (4) R&DE's own allergen field disagreeing with its ingredient list
(Thai Red Curry Tempeh, Pasta Marinara, Garlic Noodle). Stanfood's tags held up: once recipe variants were
handled, none of its conflicts is confirmed.

### Reverse direction (`label_missed`, weaker)
878 rows (official sources only; kevintran/Stanfood have no "False"): 607 of 12,796 rows tagged not-vegetarian
and 396 of 21,213 tagged not-vegan have an ingredient list consistent with the diet. A 40-dish sample is mostly
**under-tagging** (Four-Cheese Pizza, Quebec-Style Cheese Curds, Jeera Rice with ghee, Breakfast Fried Rice
untagged vegetarian; Black Beans, Grilled Peppers & Onions, Herb Roasted Potatoes untagged vegan) plus
incomplete ingredient lists (*Creamy Mac & Cheese* = "macaroni"; these are now mostly `unknown` via the
name-contradiction rule). Treat `label_missed` as "label probably too conservative", not as an error.

## 4. Caveats
- "No" means an animal ingredient is *listed*; "consistent_yes" means nothing listed contradicts — R&DE lists
  can be partial (entree.today skips some items; some recipes omit the sauce). Stations/placeholders are unknown.
- Default conventions: rennet cheeses vegetarian, sugar/natural flavours/mono-diglycerides vegan
  (`strict_rennet`, `strict_additives` switch them; with strict rennet 8,179 more rows conflict with
  "vegetarian", i.e. R&DE follows the default convention).
- Borrowed recipes are another day's recipe (R&DE rotates variants under one name, §6). Borrowed dairy/egg/
  seafood evidence is checked against the row's allergens, but meat cannot be checked, so treat
  borrowed-basis conflicts (Cobb Salad) as leads.
- Allergen codes are themselves sometimes wrong (§3, ambiguous class) and can't prove a dish vegetarian.
- The gold set was written by one annotator (me) and partly used for tuning (§2).

## 5. Phase 2(A) — dish-name model (fallback only)

`pipeline/train_name_model.py` (sklearn at training time only; seed 20261101). **Weak labels, never the
published tags:** the rules' confident outputs on every ingredient-bearing adapter row (placeholders excluded),
aggregated per normalised name (≥80% of variants compatible → 1, ≤20% → 0, else dropped), plus allergen-only
negatives for names never seen with ingredients. 2,505 names: vegetarian 2,195 (2,117 rule + 78 allergen;
64% positive), vegan 2,469 (2,091 + 378; 42% positive). Features: TF-IDF char_wb 2–5-grams (min_df 2) + word 1–2-grams
on the normalised name → logistic regression (liblinear, balanced, C = 3 chosen by grouped CV) → isotonic
calibration on out-of-fold scores. Exported as plain JSON (1.3 MB, `name-lr-2026-11-01-8717fa8c`) and scored by
`diet_classifier.NameModel` in pure Python (max |Δ| vs sklearn < 1e-9, checked at training).

Evaluation: nested 5-fold **GroupKFold** (groups = bag of words of the name; calibration fitted inside each
outer fold). Full report: `data/unified/validation/name_model_report.json`.

| target | CV AUC | Brier | "no" threshold → precision / coverage | "yes" threshold → precision / coverage |
|---|---|---|---|---|
| vegetarian | 0.972 | 0.049 | p ≤ 0.19 → 0.978 / 29.6% | p ≥ 0.92 → 0.974 / 51.7% |
| vegan | 0.925 | 0.108 | p ≤ 0.14 → 0.973 / 40.0% | none reaches 97% → never says vegan "yes" |

Reliability (vegetarian, outer CV): bin 0–0.1 mean p 0.005 → 0.8% positive; 0.1–0.2 0.14 → 0.21; 0.7–0.8 0.77 →
0.75; 0.8–0.9 0.84 → 0.87; 0.9–1.0 0.97 → 0.97 (vegan similar, slightly under-confident at 0.5–0.6).
Gold set: AUC 0.995 / 0.978, but nearly all gold names were in the training set (only 6 unseen: AUC 0.67 / 0.50,
n too small), so the CV numbers are the honest estimate.

Trap names (p_vegetarian / p_vegan): Cajun Chick'n 0.90/0.85, Vegan "Meatballs" 0.99/0.96, Plant Powered "Eggs"
1.00/0.95, Beyond Burger 0.97/0.85, Buffalo Cauliflower 0.99/0.85, Refried Beans 0.99/0.85, Mushroom Risotto
0.99/0.57, Eggplant Parmesan 0.99/0.09, Caesar Salad 0.04/0.01, Ramen 0.33/0.05, Pho 0.56/0.36, Tamales 0.86/0.09,
Pad Thai 0.90/0.36, **Chicken-Fried Tofu 0.00/0.05** and **French Onion Soup 0.96/0.53** (both wrong — the
model cannot know "chicken-fried" is a breading style or that onion soup is made with beef broth). Hence the rules
stay primary: a `chicken-fried <plant>` override and weak name rules for pho / ramen / French onion soup were
added, and the model **only decides a diet whose rule basis is `none`**, never on placeholders or stations, never on
names whose words are < 50% in its vocabulary, never "no" when the name rules found a plant override, and never
vegan "no" when the row's own allergens show neither MILK nor EGG. Basis `name_model`, confidence 0.3–0.5; its
disagreements with tags go to `name_model_conflict` (1 row), not `label_conflict`. Applied: vegetarian 3,908
rows (3,863 yes, 45 no), vegan 45 rows (no).

## 6. Phase 2(B) — recipe drift

`pipeline/diet_drift.py`: for each NeilMin `recipe_id` and each normalised dish name, every dated
ingredient-bearing observation gets a level (vegan > vegetarian > not vegetarian; unknown skipped); a date with
two levels is a *concurrent variant* (8 names), and a change between consecutive single-level dates is a drift
event with the added/removed offending items (incl. allergen codes) and the published tags on both sides.
5 recipe_ids shared by different names (e.g. placeholder `12341234` = Tofu Bulgogi *and* Beef Bourguignon) are
skipped. Output: `data/unified/diet_drift_events.csv`; `dishes.diet_drift` marks the first row after a change,
`diet_drift_pattern` every row of a drifting name.

**70 events: 25 of 2,107 names, 1 of 1,195 usable recipe_ids.** 53 events are *alternating* (R&DE rotates two
recipes under one name: Roasted Corn on the Cob oil ↔ butter 24 events 2023–26; Pasta Station with/without diced
chicken 10; Hawaiian Macaroni Salad ± tuna; Nuoc Cham ± fish sauce; Garlic Noodle oyster sauce ↔ butter+tamari;
Dill Potato Salad mayo ↔ vinaigrette; Tomato Basil Soup ± cream; Vegetable Fried Rice ± egg). 14 + 1 are
one-time *switches*, 12 of them less permissive: Refried Beans **+lard** 2026-11-05 (vegan → not vegetarian),
Plant-Forward Picadillo Burrito +egg in the crumbles 2026-10-14, Apple Pie +egg/milk 2023-11, Mushroom Risotto
+cheese/milk 2023-03, Garlic Breadstick +whey 2023-09, Spiced Jackfruit Hummus Bowl +nonfat dry milk 2023-10, Pasta
Pesto +parmesan, Yakisoba +mayonnaise, Black Bean Burger +caseinate/egg, Extreme Sundae Bar +marshmallows/gummy
bears. 15 events straddle two different scrapes (`cross_source`, weaker). Matzo Ball Soup is multi-step.

**Label not updated** (tag still True for a diet the new recipe fails): 4 events — *Plant-Forward Picadillo
Burrito* (vegan tag kept after egg appeared; same in its recipe_id 15646863), *Garlic Noodle* (vegetarian kept on
the oyster-sauce version, 2026-10-29), *Matzo Ball Soup* (vegetarian kept with chicken soup base, 2023-04-10).
Counter-examples where the tag *was* updated: Refried Beans (vegetarian/vegan True → False with the lard),
Spiced Jackfruit Hummus Bowl (vegan True → False), Vegetable Chow Mein Noodles (vegan True → False with EGG).
So R&DE mostly re-tags when a recipe changes; the misses coincide with the confirmed label errors above.
