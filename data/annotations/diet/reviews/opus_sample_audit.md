# Audit of `all_dishes.csv` by sample (Claude Opus 5.5, 2026-11-30)

This is the final check of `public/data/all_dishes.csv` described in `docs/all-dishes-csv.md`
("Who made the judgements", step 3). It is a check of 200 rows. It is not a check of the
whole file, and its numbers describe only those 200 rows.

## What was sampled, and how it was judged

`data/build/review/qa/sample_200.jsonl` holds 200 rows drawn at random from the rows of the
file with `service_trusted = true`: 70 whose `inference_basis` is `own_ingredients`, 90
`dish_ingredients` and 40 `dish_name`. For each row it gives the row as it is in the CSV, the
ingredient text published with that row (or none), and up to three lists published for the
same dish on any day.

For every row I judged eleven cells against that evidence and ordinary knowledge of food:
`ingredients`, `inferred_veg`, `inferred_vgn`, `inferred_glf`, `inferred_hal`,
`inferred_allergens`, `inferred_meat`, `inferred_animal_products`, `inferred_pork`,
`inferred_root` and `inferred_alcohol`. The `labeled_*` cells were not judged (they are the
sources' own). For each cell that did not look right I read the rows behind it in the four
annotation tables (`term_facts.v1.csv`, `dish_facts.v1.csv`, `ingredient_terms.v1.csv`,
`dish_review.v1.csv`), the build's `diet_terms.csv`, and the code in
`tools/pipeline/all_dishes.py` (and the parser it uses in `tools/pipeline/diet.py`).

Verdicts:

- **right**: the cell is correct. A `__ZMD` that is fair (the evidence does not settle it) is
  counted as right.
- **defensible**: the cell follows the documented rules and a careful person could accept it,
  though another reading is possible (examples below).
- **wrong**: the cell asserts something false. The most serious kind says a dish is free of
  something it contains.
- **too cautious**: a `__ZMD` where the evidence plainly settles the value.

The `ingredients` cell was judged as: a faithful, flattened, singular, normalized version of
the published text, with nothing invented, no real ingredient lost other than a compound's
own name (which the documented rule drops), and notes removed. On rows with no list of their
own (all Stanfood rows), a `__ZMD` or `[]` that follows the documented rule is right.

Two judgement calls apply to many cells, so they are stated here:

- **`inferred_allergens` shorter than it could be.** On an `own_ingredients` row the documented
  rule is "what the listed ingredients certainly contain". I counted a missing code as wrong
  only where the row's own published text states it (sample #2); where it is only likely, or
  shown on another day's list, I counted it defensible.
- **`inferred_allergens = []` on a row judged from the dish.** The documentation says `[]`
  means "known, and none". The `dish_facts` table, by its instructions, records only what a dish
  "certainly or almost certainly contains", so its empty list means "nothing certain". I
  counted `[]` as wrong where the dish's own reviewer wrote that the dish usually or often
  contains an allergen (overnight oats "usually oats with milk or yogurt"), and as defensible
  where the contents are simply unknown (Soup of the Day, Chef's Choice Breakfast Special).

## Counts

Each row of the table adds up to 200.

| cell | right | defensible | wrong | too cautious |
|---|---:|---:|---:|---:|
| `ingredients` | 190 | 1 | 9 | 0 |
| `inferred_veg` | 197 | 3 | 0 | 0 |
| `inferred_vgn` | 195 | 5 | 0 | 0 |
| `inferred_glf` | 191 | 6 | 3 | 0 |
| `inferred_hal` | 195 | 5 | 0 | 0 |
| `inferred_allergens` | 158 | 27 | 15 | 0 |
| `inferred_meat` | 197 | 3 | 0 | 0 |
| `inferred_animal_products` | 195 | 5 | 0 | 0 |
| `inferred_pork` | 196 | 4 | 0 | 0 |
| `inferred_root` | 194 | 5 | 1 | 0 |
| `inferred_alcohol` | 199 | 1 | 0 | 0 |

28 cells were wrong, in 26 of the 200 rows: 16 cells in 14 of the 70 `own_ingredients` rows,
1 cell in 1 of the 90 `dish_ingredients` rows, and 11 cells in 11 of the 40 `dish_name` rows.
No vegetarian, vegan, meat, animal-product, pork, halal or alcohol cell in the sample was
wrong.

## Every wrong cell

"Sample #" is the `n` of the row in `sample_200.jsonl`.

| sample # | date, meal, hall, dish | cell | the file says | what is true | cause |
|---|---|---|---|---|---|
| 2 | 2026-11-06 lunch, Stern, Thai Stir-Fried Garlic Green Beans | `inferred_allergens` | `["SOY"]` | the row's own list says `vegetarian oyster sauce ( soy , wheat )`: WHEAT is missing | table: `term_facts` row `vegetarian oyster sauce` has gluten `maybe` and no allergens; and rule R1 (the kitchen's note is thrown away) |
| 5 | 2025-03-24 breakfast, Lakeside, Triangle Hash Browns | `ingredients` | no canola oil | the list ends `fried in canola oil`; canola oil is an ingredient | table: `fried in canola oil` is not an ingredient in `ingredient_terms` and has an empty canonical name in `term_facts` |
| 7 | 2023-02-04 dinner, Arrillaga, Mushroom Gravy | `ingredients` | no celery | `vegetarian soup base (contains celery, carrots)`: celery is lost | table: `contains celery` is not an ingredient and has an empty canonical name |
| 23 | 2026-10-19 dinner, Arrillaga, Roasted Garlic Herb Potatoes | `ingredients` | no pepper | the list ends `salt, and pepper` | table: `and pepper` is not an ingredient in `ingredient_terms` (its `term_facts` canonical, `pepper`, is right) |
| 27 | 2022-11-28 lunch, Arrillaga, Pumpkin Soup With Leeks & Beans | `ingredients` | no carrot | `vegetable soup base (contains carrots, celery)`: carrot is lost | table: `contains carrots`, as for #7 |
| 35 | 2023-11-17 breakfast, Arrillaga, Assorted Allergy-Friendly Items | `inferred_glf` | `false` | the dish's lists say "Free from the top food allergens"; the bread at this station is wheat-free | rule R5: the generic term `sliced bread` is wheat, and "yes wins" |
| 35 | same row | `inferred_allergens` | `["WHEAT"]` | as above, no WHEAT | rule R5 |
| 40 | 2024-10-20 dinner, Arrillaga, Caramelized Herb Roasted Turkey | `inferred_glf` | `true` | the dish is served with a caramelized onion gravy thickened with flour (its other list); the source tags this row not gluten-free | rule R2: this row's list, which leaves out the gravy, says "no gluten", and that beats the dish reviewer's `cannot_tell` |
| 41 | 2024-06-22 brunch, Arrillaga, Fried Okra with Remoulade | `inferred_root` | `false` | the dish is named for its remoulade, which the list (`breaded okra fried in canola oil`) leaves out; remoulade is commonly made with garlic, scallion or shallot, and the dish reviewer said `cannot_tell` | rule R2 |
| 47 | 2026-10-01 dinner, Florence Moore, Mushroom Gravy | `ingredients` | no celery | as #7 | table: `contains celery` |
| 48 | 2026-10-25 dinner, Florence Moore, Panini Station | `ingredients` | no onion | the list ends `tomatoes, and onions` | table: `and onions` is not an ingredient |
| 51 | 2024-07-17 breakfast, Arrillaga, Assorted Allergy-Friendly Items | `inferred_glf` | `false` | as #35 | rule R5 |
| 51 | same row | `inferred_allergens` | `["WHEAT"]` | as #35 | rule R5 |
| 55 | 2026-10-28 lunch, Wilbur, Plant-Forward Jerk Chick'n | `ingredients` | no pepper | the list ends `salt, and pepper` | table: `and pepper` |
| 59 | 2026-09-23 breakfast, Ricker, Chef's Choice Smoothie | `ingredients` | `["fruit","fruit juice"]` | the list is `fruit, fruit juice, dairy alternative, and sugar`: two of four ingredients lost | table: `dairy alternative` and `and sugar` are not ingredients in `ingredient_terms` |
| 70 | 2026-10-09 breakfast, Stern, Chef's Choice Smoothie | `ingredients` | `["fruit","fruit juice"]` | as #59 | table: as #59 |
| 136 | 2025-10-23 dinner, Stern, Baked Potato Bar | `inferred_allergens` | `[]` (= none) | toppings unknown; the dish reviewer wrote that they "usually include items like cheese, sour cream or bacon" | rule R4 |
| 184 | 2026-02-26 breakfast, Stern, Vanilla Cinnamon Chia Pudding | `inferred_allergens` | `[]` | the dish reviewer wrote that chia pudding "is often made with milk" | rule R4 |
| 162, 164, 165, 166, 168, 174, 175, 178, 183, 200 | Chef's Choice Overnight Oats: 2025-11-03 breakfast Lakeside; 2026-03-17 breakfast Stern; 2025-10-21 breakfast Florence Moore; 2026-06-14 brunch Florence Moore; 2026-09-17 breakfast Arrillaga; 2026-06-07 brunch Lakeside; 2026-01-08 breakfast Florence Moore; 2026-11-18 breakfast Stern; 2026-01-12 breakfast Ricker; 2026-02-23 breakfast Wilbur | `inferred_allergens` (10 cells) | `[]` | the dish reviewer wrote that overnight oats are "usually oats with milk or yogurt"; MILK is likely, not "none" | rule R4 |

Of the 28 wrong cells, 10 are caused by table rows and are fixed by the corrections below (the
9 `ingredients` cells and #2's allergens). The other 18 come from rules R2, R4 and R5 and need
a code change; no table edit fixes them.

### Defensible cells, in groups

The 65 defensible cells fall into these groups. None is wrong; each is a place where a reader
should know the rule behind the value.

- **Allergen list shorter than likely** (own list or dish-level): #33 (garlic breadstick, no
  whey on this day's list), #41 (remoulade egg), #55 (plant chick'n soy/wheat), #57 (marinara
  soy), #64 and #154 (tortellini egg), #82 (gnocchi egg), #93, #105, #120, #143 (Burger Bar:
  only MILK, no bun WHEAT), #127 (oil options include soybean), #130 (pancake mix egg, milk),
  #161, #167, #187 (plant meats), #172 (sopes crema), #177 (Thai Basil Rice: soy sauce is
  likely, but Stanford also cooks this with coconut aminos), #191 (Sausage Bar buns), and the
  smoothie rows #59 and #70 (the dairy alternative may be soy).
- **`[]` on a dish whose contents are unknown** (see rule R4): #79 and #115 (Soup of the Day),
  #123 (Allergen Friendly Pizza Station), #139 (Chef's Choice Breakfast Special), #155
  (Composed Salad), #160 (Craveable Grains).
- **Values resting on a notice instead of an ingredient list** (rule R7): #97 Flavor Forward
  Legumes and #160 Craveable Grains, whose only "list" is the kitchen's "No Alliums ... No Root
  vegetables ..." notice. Their vegetarian, vegan, meat, animal-product, pork and halal values
  (and #97's gluten-free) agree with the kitchen's own tags, so they are not wrong, but they rest
  on nothing that names an ingredient.
- **A row's short list believed over the dish reviewer** (rule R2), where the result is
  plausible: #7, #27, #47, #63 `inferred_glf = true` with a vegetable soup base whose own name
  is dropped (rule R6); #38 alcohol `false` and halal `true` for Smoked Tofu & BBQ Eggplant on a
  day its list leaves out the BBQ sauce (which has dijon mustard).
- **Root `true` from "practically always" or from options**: #84 (marinara on half the lists),
  #101, #121, #148 (Seasonal Vegetable Board), #102 (creole spice listed without alliums).
- **Station or source label disagrees with the list**: #6 Burrito Bar (vegetarian from its
  list; the source tags it not vegetarian, presumably for meat options), #61 Mushroom Tinga
  Chilaquiles (vegan and gluten-free from its list; the source tags it neither).
- **Chef's Choice Smoothie (#59, #70)**: vegan, animal products `false` and halal `true` rest
  on a list whose "dairy alternative" the file drops (see the wrong `ingredients` cells); a
  dairy alternative is plant-based, so the values are plausible, but the source tags the dish
  not vegan.
- **Pork `false` because the dish is vegetarian, though `dish_facts` said `cannot_tell`**: #6,
  #176 (possible lard). The two reviewers disagree; the rule takes the vegetarian verdict.
- **`ingredients`**: #60, where `vegetable soup base (contains mushrooms)` becomes `vegetable
  soup base` and the mushrooms named in the note are dropped.

## Corrections written

Both files were checked with
`uv run tools/pipeline/annotate/apply_review.py <pass> v1 <file> --model claude-opus-5-5 --check`
and every line is accepted. They have not been applied; nothing in the tables was changed.

**`ingredient.v1.opus_1.jsonl`, 24 rows** (all: `is_ingredient` true; other fields kept unless
named):

- Items joined by a leading "and" (the `term_facts` table already drops the "and"; the
  ingredient table called them sentence fragments): `and onions`, `and pepper`, `and sugar`
  (also policy class `refined_sugar`, as for `sugar`), `and salt`, `and green peppers`,
  `and barbecue sauce` (also may contain fish, as the `barbecue sauce` row), `and olive oils`,
  `and red pepper`, `and sour cream` (also contains dairy: the row had none), `and olive oil`,
  `and paprika`.
- Items of a "(contains ...)" bracket: `contains celery`, `contains carrots`, `contains carrot`,
  `contains mushrooms`, `contains mushroom`, `contains onions`, `contains chickpeas`,
  `contains red dye`, and `contains egg` (also contains egg: the row had none, so the dish
  Plant-Forward Picadillo Burrito, whose list says `plant-forward "beef" crumbles (pea protein,
  contains egg)`, has its list labelled vegan; this is outside the sample).
- Frying media: `fried in canola oil`, `fried in soybean oil`, `fried in canola oil shortening`.
- `dairy alternative`.

**`term_facts.v1.opus_1.jsonl`, 13 rows**:

- Canonical names for the "(contains ...)" items, which were empty: `contains celery` ->
  celery, `contains carrots` and `contains carrot` -> carrot, `contains mushrooms` and
  `contains mushroom` -> mushroom, `contains onions` -> onion, `contains chickpeas` -> chickpea,
  `contains red dye` -> red dye, `contains egg` -> egg.
- Canonical names for the frying media: canola oil, soybean oil, canola oil shortening.
- `vegetarian oyster sauce`: gluten `yes`, allergens SOY and WHEAT (it is made with ordinary
  soy sauce, and the kitchen marks it "(soy, wheat)").

No `dish_facts` or `dish_review` row was found wrong in the sample, so no file was written for
those passes.

Not corrected, and worth a decision: items joined by a leading "or" (`or sunflower oil`,
`or corn oil`, `or soybean oil`, `or thyme`, `or tomatoes`, `or sunflower`) are also marked not
ingredients, so they are missing from `ingredients`. They are alternatives ("canola, or
soybean oil"), so they should probably be listed as ingredients without their allergen counting
as certain; that needs a rule, not only a table row.

## Rule problems

None of these was changed. Each names the rule, a row that shows it and what I would change.

**R1. The kitchen's own allergen notes are thrown away.** `diet.without_notes` removes notes
such as `(soy, wheat)` before a term is looked up (right, for the name), and
`all_dishes.read_list` then takes allergens and gluten only from each term's row in
`term_facts`. The note is the kitchen's own statement and the strongest evidence there is.
Sample #2: `vegetarian oyster sauce ( soy , wheat )` gives `inferred_allergens = ["SOY"]`.
Across the build, 103 usable lists have a note code that is missing from their inferred
allergens (780 offerings in the `menu` view; missing codes include SOY, EGG, MILK, WHEAT,
SESAME, TREENUTS and SHELLFISH). Change: in `read_list`, add the codes each note names to the
list's allergens, and treat a `wheat` or `gluten` note as gluten `yes`. This does not use
`labeled_allergens`; the notes are part of the ingredient text.

**R2. `settle()` believes a row's list that says "no" over a dish reviewer who said
`cannot_tell`.** A list that leaves out the very thing the dish is named for is incomplete,
not evidence of absence (the dish prompt says so), but the rule cannot tell. Sample #40
(turkey without its flour gravy: `inferred_glf = true`) and #41 (okra without its remoulade:
`inferred_root = false`). Among trusted offerings with a usable list, this rule turned a
reviewer's `cannot_tell` into "free of it" 1,285 times for gluten, 460 for root and 1,636 for
alcohol; many of those are fine (complete lists), some are not. Change: return the
missing-data marker when the own list says "no" and the dish reviewer says `cannot_tell`
(only a "no" from both sides, or a list with no reviewer, gives `false`). This trades some
`false` for `__ZMD`, which is the documented preference ("saying a dish is free of something
when it is not is the worse error").

**R3. Own-list allergens ignore the dish's allergens, unlike every other fact.** For alcohol,
root and gluten a "yes" from the dish reviewer wins; for allergens an `own_ingredients` row
uses only its own list (`allergens = own["allergens"]`). Sample #2: `dish_facts` for the dish
has SOY and WHEAT; the row shows only SOY. Change: either take the union of the row's list and
the dish's allergens (consistent with "yes wins"), or keep the rule and say in
`docs/all-dishes-csv.md` that on `own_ingredients` rows the column is a lower bound. Note
that rule R5 shows the cost of the union.

**R4. A dish-level empty allergen list is published as "known: none".** `dish_facts` records
what a dish "certainly or almost certainly contains", so its empty list means "nothing
certain"; `all_dishes.py` publishes it as `[]`, which the documentation defines as "known, and
none". Sample #162 and nine more rows of Chef's Choice Overnight Oats (MILK likely), #184,
#136. Change: on `dish_ingredients` and `dish_name` rows, write `__ZMD` instead of `[]`, and
document a non-empty list there as "at least these". (A later table version could add a field
saying whether the reviewer's list is complete.)

**R5. A generic term's "yes" cannot be overruled by the dish's own statement.** Sample #35 and
#51: `sliced bread` is WHEAT by its ordinary meaning, and "yes wins", but the station's lists
say its items are free of the top allergens. Change: the simplest honest fix is an owner
decision for this one dish (`owner_decisions.csv` covers vegetarian and vegan only, so it would
need a gluten/allergen variable), or let a dish reviewer's explicit "no" with a stated reason
from the lists override a term-level "yes". This is a narrow case; I found it in one dish.

**R6. A bracket of notes is read as a recipe, and the item it describes is dropped.**
`diet.leaf_terms` treats any bracket with two or more parts as the item's sub-ingredient list
and drops the item's own name. `vegetable soup base (contains celery, carrots)` loses the soup
base and, with it, its gluten `maybe` (samples #7, #27, #47, #63 then get `inferred_glf = true`;
the source's tag agrees, so I counted them defensible). Outside the sample it is worse:
`corned beef brisket (contains red dye, NOT HALAL), potatoes, carrots, ...` loses the corned
beef, so the 2023-03-17 and 2024-03-17 Arrillaga rows of Braised Corned Beef have an
`ingredients` cell with no beef in it (their vegetarian value is still `false`, from the dish
reviewer). Change: when a bracket begins with "contains", keep the item's own name as a term
and add the bracket's parts as further items.

**R7. A notice still drives the vegetarian and vegan values.** `all_dishes.read_list` marks a
notice ("** No Alliums: this includes ...", "Please refer to packaging") unusable, but
`inferred_veg` and `inferred_vgn` come from the diet stage, which reads the same text as a
list of plant ingredients and labels it vegetarian and vegan. Sample #97 and #160. In the
build, 2,214 offerings whose text is a notice have a vegetarian label with basis `own_list`
(Flavor Forward Legumes 869, Craveable Grains 861, Assorted Allergy-Friendly Items 484).
Their values agree with the kitchen's tags, but they are not inferred from anything. Change:
apply the same notice test in `diet.py`, so that such text counts as no list.

**R8. The documentation of `inferred_hal` does not match the code.** The documentation says
`true` "if the row has no meat and no alcohol"; `csv_row` requires the row to be vegan
(`vgn is True`) with alcohol ruled out. Sample #1 (Broccoli Cheddar Soup: no meat, no alcohol,
`inferred_hal = __ZMD`). The code's narrower rule is the safer one (some cheeses are marked not
halal, as the code's comment says). Change: the documentation, not the code.

## What a reader of the file can and cannot rely on

From these 200 rows, and only these:

- **Vegetarian, vegan, meat, animal products, pork, halal and alcohol**: no cell of these seven
  was wrong in the sample. Where they are `true` or `false` they matched the evidence. They are
  still model judgements, and the defensible cases above show where they rest on a reviewer's
  reading or on a notice.
- **`inferred_glf`**: 3 of 200 wrong. Two say "contains gluten" where the station says its
  items are free of the top allergens (#35, #51); one says "gluten-free" for a turkey served
  with flour gravy (#40), the serious direction. Do not tell a reader with coeliac disease that
  a dish is gluten-free on this column alone.
- **`inferred_root`**: 1 of 200 wrong (#41, "no alliums" for a dish named for its remoulade).
  The same rule (R2) can do this wherever a day's list is shorter than the dish.
- **`inferred_allergens`**: the weakest column: 15 of 200 wrong and 27 defensible. Read it as
  "at least these codes", never as a complete list, and never read `[]` as "free of all
  allergens", especially on `dish_ingredients` and `dish_name` rows.
- **`ingredients`**: 9 of 200 wrong, each by dropping a real ingredient (pepper, onion, celery,
  carrot, canola oil, dairy alternative, sugar); none invented anything. The corrections above
  fix all 9 once applied and the file is rebuilt. A count of how often an ingredient appears
  will be slightly low until then.
- **`__ZMD`**: in this sample no `__ZMD` was too cautious.
