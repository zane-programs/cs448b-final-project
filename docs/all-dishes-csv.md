# `all_dishes.csv`

`public/data/all_dishes.csv` is the one flat file of everything the dining halls listed: one row
per dish, at one hall, at one meal, on one date. It is made by the last stage of the data
pipeline (`tools/pipeline/all_dishes.py`) and tracked in git.

Never edit it by hand. `just data-build` rewrites it, and `just data-check` fails if the file
in the repository is not what the build produces.

**Two copies, same content.** The build also writes `public/data/all_dishes.csv.gz`, the same
bytes compressed. The article must load the `.gz` copy: the host (Cloudflare) refuses any single
file over 25 MiB, so `public/.assetsignore` keeps the plain file out of the deployed site. The
plain file is the one to open, search and diff. "Reading it in the article" below has the code.

As built on 2026-11-30: **223,838 rows**, 2022-05-11 to 2026-11-29, nine halls, 3,329 dish
names; 48 MB (2.8 MB compressed). `just data-dishes-report` prints the current figures.

| `source` | rows | dates | halls |
|---|---|---|---|
| `stanfood` | 172,962 | 2024-03-27 to 2026-11-11 | all nine |
| `rde` | 28,917 | 13 days in March 2025, 8 in May 2025, one meal in February 2026, then daily from 2026-09-15 | all nine |
| `entree-today` | 21,959 | 2022-05-11 to 2024-12-12 | Arrillaga only |

A meal at a hall on a day comes from one source only, the best one that has it (official site
first, then entree.today, then Stanfood).

## The missing-data marker: `__ZMD`

**A cell that reads `__ZMD` has no value. It does not mean false, zero, "no" or an empty list.**
It means the value is not available for that row: the source did not publish it, or nothing we
have can settle it. (The marker is short because the file holds several hundred thousand of
them. It stands for "Zane's missing data".)

Rules for any code that reads the file:

- Test for the marker first, and keep such rows out of any count of "yes" **and** of "no".
  "32% of dishes are labelled vegetarian" must be 32% of the rows that have a label.
- When a chart leaves rows out for this reason, say so next to the chart.
- Never convert the marker to `false`, `0`, `null` meaning no, or `[]`.

Three different cell values must not be confused:

| cell | meaning |
|---|---|
| `__ZMD` | no value is available for this row |
| `[]` (in a list column) | the value is known, and it is "none": the source declared no allergens, it publishes ingredient lists and gave none for this dish, or the row's own ingredient list shows no allergen |
| empty (only in `data_via`) | does not apply: the row did not come from a scrape of the official site |

## Reading it in the article

The loader is written: `content/article/data.ts` exports `dishes`, a dataset that fetches the
compressed copy, unpacks it in the browser (`DecompressionStream` is in every current browser)
and parses it into typed rows (`Dish`). **In those rows `__ZMD` has become `undefined`**: a
yes/no column is `true`, `false` or `undefined`, and a list column is an array or `undefined`.

```mdx
import { dishes, vegetarian } from "./data"

<D3 alt="…" height={400}>
{async (d3, { signal }) => {
  const rows = (await dishes.load(signal)).filter((d) => d.service_trusted)
  // Leave out rows with no value before counting either "yes" or "no".
  const known = rows.filter((d) => d.inferred_pork !== undefined)
  // …
}}
</D3>
```

`vegetarian(dish)` in the same file is the hall's published label where there is one and the
inferred value otherwise. Mixing the two has a cost: a source that publishes "not vegetarian"
for station items (the official site) and one that publishes nothing for them (Stanfood) then
give different shares for the same menu. The test figure in `content/article/index.mdx` shows
that step in September 2026.

## The columns, in order

There are three kinds of column, and the prefix says which:

- **no prefix**: what was served, where and when, and where the row comes from.
- **`labeled_`**: what the source published about the dish. Nothing else: if the source did not
  publish it, the cell is `__ZMD`.
- **`inferred_`**: what this project worked out about the dish from its ingredient lists and
  its name. It never uses the corresponding label, so a label and its inferred value can be
  compared. Use an inferred value as a fallback where the label is missing, and say that it is
  inferred.

| column | values | what it is |
|---|---|---|
| `date` | `2026-11-03` | The day the dish was listed (ISO 8601, no time). |
| `meal` | `breakfast` `brunch` `lunch` `dinner` | Weekdays have breakfast, lunch and dinner; Saturdays and Sundays have brunch and dinner. See "Brunch" below. |
| `dining_hall` | `Arrillaga`, `Wilbur`, ... | The hall, under one name whatever the source called it (the nine names in `tools/pipeline/reference/halls.csv`). |
| `dish_name` | text | The name as published, with spaces cleaned up and one spelling per dish. A name published all in capitals or all in lower case is put in title case. |
| `ingredients` | JSON array, or `__ZMD` | The ingredients of this row's own published list, flattened and normalized. See "Ingredients" below. |
| `labeled_veg` | `true` `false` `__ZMD` | The source's vegetarian tag. |
| `labeled_vgn` | `true` `false` `__ZMD` | The source's vegan tag. |
| `labeled_glf` | `true` `false` `__ZMD` | The source's gluten-free tag. |
| `labeled_hal` | `true` `false` `__ZMD` | The source's halal tag. Also `false` when the dish's published name says `*NOT HALAL*`. |
| `source` | `rde` `entree-today` `stanfood` | Where the menu was published: the official R&DE menu site, entree.today (an archive of Arrillaga's official menus, 2022 to 2024), or Stanfood (a student app, used with permission). |
| `data_via` | `collector` `neilmin` `flammingfrost` `kevintran` `deanbarrow`, or empty | For `rde` rows, whose scrape of the official site the row was read from (`collector` is this project's own). Empty for the other two sources. |
| `recipe_code` | text, or `__ZMD` | R&DE's own code for the recipe. The official site has published it since 2026-09-15 only. |
| `service_trusted` | `true` `false` | `false` when the pipeline doubts the meal was served: the hall's schedule says it was closed for that meal (mostly Stanfood listing halls that were shut), or the menu has 3 dishes or fewer. Leave these rows out unless you are studying them. |
| `labeled_allergens` | JSON array, or `__ZMD` | The allergen codes the source published, sorted. `[]` = it declared none. |
| `inferred_veg` | `true` `false` `__ZMD` | Vegetarian: no meat, poultry, fish, shellfish, or other animal-derived ingredient such as gelatin. |
| `inferred_vgn` | `true` `false` `__ZMD` | Vegan: vegetarian, and no dairy, egg or honey. |
| `inferred_glf` | `true` `false` `__ZMD` | Free of gluten: no wheat, barley, rye or food made from them. |
| `inferred_hal` | `true` `false` `__ZMD` | Halal, as far as ingredients can say. Deliberately narrow; see "Halal" below. |
| `inferred_allergens` | JSON array, or `__ZMD` | The allergen codes the dish certainly contains, judged from its ingredients, sorted. A missing code is not a promise (see below). |
| `inferred_meat` | `true` `false` `__ZMD` | Contains meat, poultry, fish, shellfish or another animal-derived ingredient such as gelatin. Always the opposite of `inferred_veg`. |
| `inferred_animal_products` | `true` `false` `__ZMD` | Contains any of the above, or dairy, egg or honey. Always the opposite of `inferred_vgn`. |
| `inferred_pork` | `true` `false` `__ZMD` | Contains pork or a pork product (ham, bacon, lard). `__ZMD` when the dish has meat whose species is not stated ("sausage"). |
| `inferred_root` | `true` `false` `__ZMD` | Contains an allium or a root vegetable (relevant to Jain diets). See "Root vegetables" below. |
| `inferred_alcohol` | `true` `false` `__ZMD` | An ingredient is an alcoholic drink or cooking alcohol (wine, mirin, sake, beer...). |
| `inference_basis` | `own_ingredients` `dish_ingredients` `dish_name` `none` | What this row's `inferred_` values rest on. See "How the inferred values are made". |

The allergen codes are `COCONUT`, `EGG`, `FISH`, `MILK`, `PEANUTS`, `SESAME`, `SHELLFISH`,
`SOY`, `TREENUTS`, `WHEAT`.

The rows are sorted by `date`, then `meal` in the order of the day (breakfast, brunch, lunch,
dinner), then `dining_hall`, then `dish_name`.

## Where values are missing, source by source

This is why a column is `__ZMD` on a given row. "All" means every row of that source.

| column | `rde` | `entree-today` | `stanfood` |
|---|---|---|---|
| `ingredients` | 18%: the published text failed a check | 3%: failed a check | all: Stanfood has no ingredient lists |
| `labeled_veg`, `labeled_vgn` | 5%: the May 2025 scrape (`kevintran`) did not record these two tags | none | 41% and 56%: the tag is not set |
| `labeled_glf` | none | none | 60%: the tag is not set |
| `labeled_hal` | 51%: the site did not show the tag (every `collector` and `kevintran` row, 28% of `neilmin` rows) | all but 56 rows: the archive has no halal field | 45%: the tag is not set |
| `labeled_allergens` | none | all: the archive has no allergen field | none |
| `recipe_code` | 15%: scrapes before 2026-09-15 | all | all |
| `inferred_veg`, `inferred_meat` | 15% | 0.2% | 8% |
| `inferred_vgn`, `inferred_animal_products` | 20% | 4% | 13% |
| `inferred_pork` | 22% | 8% | 16% |
| `inferred_glf` | 31% | 28% | 31% |
| `inferred_root` | 21% | 18% | 23% |
| `inferred_alcohol` | 11% | 4% | 12% |
| `inferred_hal` | 58% | 48% | 50% |
| `inferred_allergens` | 19% | 3% | 53% |

An inferred value is missing when nothing settles it: the dish is a station or a placeholder
("Burger Bar", "Soup of the Day", "Chef's Choice..."), its lists disagree, an ingredient leaves
a doubt ("seasoning", "vegetable broth") that the dish's reviewer could not resolve, or, for
allergens on a row without its own list, the reviewer was sure of none.

Other things to know about the sources:

- **Stanfood publishes a tag only when it is true.** It never says "not vegetarian". So a
  Stanfood row's label is `true` or `__ZMD`, never `false`. Do not read its `__ZMD` as "no":
  use `inferred_veg` there.
- **Stanfood's tags and allergens were all captured in November 2026**, whatever the date of the
  row. An older row shows what Stanfood said about that dish in November 2026.
- **The official site published a halal tag only on some days**, and not at all in the scrape by
  this project's collector. A day without the tag is `__ZMD`, not "nothing was halal".
- **Menus captured before their day are not in the file.** The last date is the last day whose
  menu was captured on the day itself.

## Brunch

On Saturdays and Sundays the halls serve brunch and dinner. No source uses the word: they file
the brunch menu under Breakfast, under Lunch, or split between the two. So every weekend
Breakfast or Lunch row is `brunch` here. A dish that a source listed under both appears once
(the Lunch row is kept). The underlying tables keep the sources' own meal labels
(`tools/pipeline/reference/schema.csv`).

## Ingredients

`ingredients` is a JSON array of the ingredients in **this row's own published list**. It is
never borrowed from another day or another source.

- **Flattened.** A compound item is replaced by its parts: `white sauce (cream, butter, flour)`
  gives `cream`, `butter`, `flour`, and "white sauce" itself is not listed.
- **Normalized.** Each name is lower case and singular (`onions` becomes `onion`, `tomatoes`
  becomes `tomato`), with plain misspellings fixed (`xantham gum` becomes `xanthan gum`), so
  that one ingredient has one spelling. A name that appears twice in a list is listed once.
  Different ingredients are never merged: `red onion` and `onion` stay two names, and
  `scallion` is not renamed `green onion`. The mapping from each published term to its name is
  the `canonical` column of `data/annotations/diet/term_facts.v1.csv`: a table, made by a model
  and reviewed (see below), not a rule in code.
- **Notes are removed.** Since autumn 2026 the official site writes allergen notes and halal
  marks inside its lists: `cheese (milk)`, `soy sauce (soy, wheat)`, `[halal] beef`. These are
  not ingredients; the names become `cheese`, `soy sauce`, `beef`. A fragment that is not a food
  at all ("served with", "see packaging") is left out.
- **One exception to flattening.** A bracket that begins "contains" names only some of what is
  in the item, so the item keeps its name: `soup base (contains celery, mushroom)` gives
  `soup base`, `celery`, `mushroom`.

The cell is `[]` when the source publishes ingredient lists and gave none for this dish (for
example "Burger Bar"), and `__ZMD` when:

- the source publishes no ingredient lists at all (every Stanfood row), or
- the published list failed a check:

| check | what fails it | distinct lists | rows |
|---|---|---|---|
| notice | The text is a notice, not a list: "Please refer to dining hall chef or manager...", "** No Alliums: this includes garlic, onion...", the allergy-friendly station's description of its assortment | 10 | 3,236 |
| no_items | No term in it is a food ingredient: "chef's choice composed salad", "Not listed" | 8 | 2,234 |
| brackets | Its brackets do not balance, so sub-lists cannot be told from items | 44 | 278 |
| run_on | Its commas are missing, so most of its items would be lost (one list, "Panini Station (Branner)") | 1 | 97 |

The other 3,251 distinct lists (43,757 rows) are used. A row whose list failed a check takes its
inferred values from its dish, like a row with no list.

## `ingredients.csv`: what each ingredient is

`public/data/ingredients.csv` is a small companion file, written by the same stage: one row for
every name that can appear in the `ingredients` column (2,226 on 2026-11-30). It lets the article
say which ingredient of a list is the meat, the gluten or the alcohol.

| column | values | what it is |
|---|---|---|
| `ingredient` | text | The normalized name, as in the `ingredients` column. |
| `contains` | JSON array | The animal-source categories the ingredient contains: `beef`, `pork`, `other_red_meat`, `meat_unspecified`, `poultry`, `fish`, `shellfish`, `other_animal` (all of these are meat for a vegetarian), `dairy`, `egg`, `honey`. `[]` = none. |
| `gluten`, `alcohol`, `root` | `true` `false` `__ZMD` | From `term_facts.v1.csv`. `__ZMD` where the labeller answered "maybe". |

Several published terms can share one name (`dijon mustard` and `dijon mustard (alcohol)`). The row
joins them: categories are united and a "yes" from any term wins. So a `true` here means "some
listing of this ingredient has it", and the row's own `inferred_` columns remain the authority on
a given dish. These are the same model judgements as the `inferred_` columns.

## How the inferred values are made

Nothing is inferred while the file is built: the build only looks things up in tables that are
in the repository, under `data/annotations/diet/`. The judgements in those tables were made
once, by language models, and each row of each table names the model that decided it and gives a
one-sentence reason.

| table | one row per | what it holds |
|---|---|---|
| `ingredient_terms.v1.csv` and the Open Food Facts lookup | ingredient term | which kinds of animal product the term contains (beef, pork, poultry, fish, dairy, egg...) |
| `dish_review.v1.csv` | dish | a reviewer's vegetarian and vegan verdict from the dish's name, its lists and its allergen codes |
| `term_facts.v1.csv` | ingredient term | its normalized name; whether it is alcohol, an allium or root, contains gluten; its allergens |
| `dish_facts.v1.csv` | dish | pork, alcohol, alliums or roots, gluten and allergens, judged from the dish's name and its lists |

A term is always judged as a whole phrase, never by the words in it. `impossible "beef"
crumbles`, `vegan butter`, `no chicken base` and `beef-style vegetable base` are plant foods and
are labelled so; `peanut butter` has no dairy and `oyster mushrooms` no shellfish.

**Who made the judgements** (`tools/pipeline/README.md`, "Dish facts", has the steps and counts):

1. **Claude Haiku 5.5** labelled every term and every dish, in batches, each batch a separate
   run with no memory of the others.
2. **Claude Sonnet 5.5** then read all of Haiku's labels looking for mistakes and wrote
   corrections (`data/annotations/diet/reviews/`).
3. **Claude Opus 5.5** did a final check of the built file: one reviewer judged a random sample
   of 200 rows cell by cell, a second went through every place where the file contradicts
   itself or the published labels. Both wrote corrections and a report.

No person has checked these labels row by row. Treat every `inferred_` value as a model's
judgement.

**What a row's values rest on** is in `inference_basis`:

| `inference_basis` | the row's inferred values come from |
|---|---|
| `own_ingredients` | The ingredient list published with this row. Each term's facts are looked up and combined: the row contains something if any of its ingredients does. |
| `dish_ingredients` | The row has no usable list of its own (every Stanfood row), but lists were published for the same dish name on other days. A reviewer model read the dish's name with those lists. The recipe on this row's day may have differed. |
| `dish_name` | No list was ever published for this dish. A reviewer model judged it from its name alone. |
| `none` | Nothing: the dish has not been reviewed. |

Rules that apply to every inferred column:

- **"Yes, it contains it" wins.** If the row's own list says no garlic but the reviewer of the
  dish says it contains garlic, the value is `true`. Telling someone a dish is free of
  something when it is not is the worse error.
- **"No, it is free of it" needs both.** The row's list must not raise a doubt, and the
  dish's reviewer must not either. "Vegetable broth" may or may not contain onion: the value is
  `false` only if the reviewer, who read the lists with the dish's name, ruled onion out. And
  where a list shows no gluten but the reviewer could not tell (roast turkey whose list leaves
  out its flour gravy), the value is `__ZMD`, not `true` for gluten-free.
- **Vegetarian and vegan** come from the pipeline's diet stage (`tools/pipeline/README.md`,
  "Diet labels"). These two also use the published allergen codes, which can only ever turn a
  value to "not vegan" or "not vegetarian". Where the diet stage had nothing but the published
  tag to go on, the inferred value is `__ZMD`, so that an inferred value is never the label
  repeated. Its conventions, confirmed by Zane on 2026-11-10: cheese counts as vegetarian
  (some is made with animal rennet); cane sugar and "natural flavors" count as vegan; honey
  does not.
- **Pork** on a row without its own list: pork in every list published for the dish counts as
  `true`; pork in only some of them means the recipe changes, and the value is `__ZMD` unless
  the dish's reviewer settled it. A dish with meat whose species is not stated (sausage,
  meatballs) is `__ZMD`.
- **A reviewer can name what a list hides.** If the reviewer of a dish recorded an animal
  product that the lists do not show (the list of "Panini Station" did not parse into its ham
  and turkey), the row is not vegetarian, whatever the lists say.
- **`inferred_glf` is about ingredients only.** It says no ingredient contains gluten. It says
  nothing about shared fryers or surfaces. The halls withhold their gluten-free tag from many
  dishes whose ingredients have no gluten (plain scrambled eggs, grilled chicken), so
  `labeled_glf = false` with `inferred_glf = true` is common and is not an error in either.
- **`inferred_allergens`** never uses `labeled_allergens`. It holds the codes that are certainly
  there: what the row's listed ingredients contain by their ordinary meaning, the allergen notes
  the kitchen writes inside its lists (`soy sauce (soy, wheat)`), and what the dish's reviewer
  was sure of. **A code that is absent is not a promise that the allergen is absent**: lists are
  often incomplete, and "might contain" is never recorded. On an `own_ingredients` row `[]`
  means the list shows none of the ten. On a row without its own list, a reviewer who was sure
  of nothing gives `__ZMD`, not `[]`. Oils count as their source (soybean oil is `SOY`), which
  the halls' own codes do not always do.

### Root vegetables

`inferred_root` uses the dining halls' own definition, published in the ingredient text of two
of their dishes: "No Alliums: this includes garlic, onion, shallots, leeks, chives, scallions /
green onions, and any similar wild varieties, such as ramps. No Root vegetables / Tubers: this
includes potatoes of any variety, beets, carrots, radishes, turnips, ginger, and fresh turmeric
root." The labellers were also told to count sweet potato, yam, parsnip, rutabaga, celeriac,
daikon, horseradish, jicama, taro, cassava and lotus root, and products made from any of these
(garlic powder, potato starch). Ground dry turmeric, peanuts and mushrooms do not count.

### Halal

Whether meat is halal depends on how it was sourced, which no ingredient list says. So
`inferred_hal` is:

- `false` if the row contains pork or alcohol, or its own list marks an ingredient
  `[non-halal]`;
- `true` if the row has no animal product at all and no alcohol (not even a doubtful
  ingredient such as an extract), or its own list marks its meat `[halal]` and it has no pork
  and no alcohol;
- `__ZMD` otherwise. That includes every ordinary meat dish, and every dish with dairy or egg:
  the halls label some cheese and egg dishes not halal (their lists name a "non-halal parmesan
  cheese blend", for example), so "vegetarian" is not enough to infer halal.

R&DE's dining FAQ says "All chicken served in the dining halls is certified halal and halal beef
is also available on a rotating basis" (read 2026-11-30). The file does not use that statement:
menus from 2024 and 2025 carry chicken dishes whose names say `*NOT HALAL*`.

### Alcohol

R&DE's dining FAQ says "We do not cook with alcohol in any of our recipes" (read 2026-11-30).
`inferred_alcohol` is `true` when an
ingredient is an alcoholic drink or cooking alcohol by name (wine, sherry, marsala, mirin, sake,
shaoxing wine, beer, spirits) or is marked `(alcohol)` in the list. Vinegar and soy sauce do not
count, and neither does anything called alcohol-free. Vanilla extract and similar doubtful
ingredients do not make a row `true`.

## Checks and known limits

`just data-dishes-report` writes `data/build/checks/all_dishes.md`: missing values by source,
each label against its inferred value with the dishes that disagree most, published against
inferred allergens code by code, and fourteen checks that must hold in every row (for example:
a vegan row is vegetarian; a vegetarian row has no fish among its inferred allergens; a row
inferred gluten-free has no wheat). The build's tests are in
`tools/pipeline/tests/test_all_dishes.py`.

**What the three tiers found** (`data/annotations/diet/reviews/README.md` has the detail, and
the two Opus reports in that folder are worth reading in full):

- Haiku wrote 6,117 labels (2,788 terms, 3,329 dishes) for the two new tables, and 172 for the
  two diet tables. Sonnet's reviewers wrote 250 corrections and Opus's 180: about 11% of the term
  rows ended up decided by a reviewer (most often a name's spelling) and 3% of the dish rows.
- **A sample of 200 rows**, drawn at random and judged cell by cell by Opus before the last
  corrections: 28 of 2,200 cells were wrong, in 26 rows. None was a vegetarian, vegan, meat,
  animal-product, pork, halal or alcohol value. 15 were allergens, 9 an `ingredients` array, 3
  gluten-free, 1 root. Ten came from table rows (corrected) and eighteen from rules in the code,
  which were then changed; the sample has not been judged again since. A sample of 200 says
  little about rare errors.
- **Where a label and an inferred value disagree**, Opus read the dishes behind most of the
  disagreeing rows. The inferred value was the wrong one in three dishes (corrected). Mostly
  the published label was the odd one: pork chorizo in a "vegetarian" Breakfast Taco Bar (362
  rows), honey in dishes tagged vegan, wheat in 15 dishes tagged gluten-free, salmon dishes
  without the FISH code. Or the two mean different things, as with gluten above. These are
  leads to check, not established facts.

**Known limits.**

- No person has checked the inferred values row by row. They are model judgements, reviewed by
  other models.
- `labeled_allergens` being `[]` does not mean the dish has no allergens: the halls publish `[]`
  for stations ("Performance Bar", 8,786 rows) and for some dishes that plainly contain fish,
  coconut or wheat.
- `inferred_root` counts products of roots (potato starch, tapioca starch, beet sugar), as the
  labellers were told to. Whether refined products should count for a Jain reader is an open
  question for Zane.
- About 25 ingredient names still hold two ingredients ("mozzarella and parmesan cheese"),
  because one published term gets one name. In "vegetable oil (corn, canola)" the parts are
  listed as `corn` and `canola`, like the vegetables.
- A row judged from its dish (`dish_ingredients`, `dish_name`) gets the same values on every
  day the dish was served. Recipes change; only `own_ingredients` rows follow the day's list.
- Stanfood's labels and allergens are a November 2026 snapshot (see above).
- The vegetarian and vegan check set of the diet stage (`data/annotations/diet/gold/`) was not
  used here and does not cover the columns that are new in this file.
