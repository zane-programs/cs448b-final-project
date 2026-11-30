# Where `all_dishes.csv` disagrees with itself and with the published labels (Claude Opus 5.5, 2026-11-30)

This is a check of `public/data/all_dishes.csv` (223,838 rows) that uses its contradictions as a
way to find wrong inferred values: places where an `inferred_` cell disagrees with the published
`labeled_` cell, with the published allergen codes, with another inferred cell of the same row, or
with the row's own `ingredients`. Disagreements were weighted by how many rows they touch. A random
sample of 200 rows was audited before this (`opus_sample_audit.md`); that audit is not repeated.

Every count below comes from my own queries over the file as it stood at the start of this check
(before any correction here is applied), and over the build tables (`common.connect()`).

Nothing in the tables or the file was changed. The corrections are in four files in this folder
(next section); each was checked with `apply_review.py ... --check` and every line is accepted. They
take effect once applied and the file is rebuilt.

## Corrections written

| file | lines | what they change |
|---|---:|---|
| `term_facts.v1.opus_2.jsonl` | 103 | 7 pesto terms lose TREENUTS; 2 tortellini terms gain EGG; 94 terms get a corrected `canonical` (one ingredient under two spellings) |
| `dish_facts.v1.opus_2.jsonl` | 38 | 17 pesto dishes lose TREENUTS; 4 tortellini dishes gain EGG; 7 root values; 10 other allergen, pork or gluten values |
| `dish_review.v1.opus_2.jsonl` | 2 | Nuoc Cham (recipe varies: not "contains fish"), Spaghetti and Meatballs (pork only in some lists) |
| `ingredient.v1.opus_2.jsonl` | none | no `ingredient_terms` row was found wrong |

The dishes corrected in `dish_facts` and `dish_review` have 2,792 and 165 rows in the file. The
corrected terms occur in the lists of 2,675 `own_ingredients` rows (683 of them through the pesto
and tortellini allergen changes; the rest through the name changes, which alter only the
`ingredients` cell).

## A. Published labels against inferred values

The file's own report (`data/build/checks/all_dishes.md`, section 3) gives the disagreements. I took
every dish behind them, ranked by disagreeing rows, and read the dish's lists, its rows of
`dish_review` and `dish_facts`, and its published codes.

| label | label true, inferred false | label false, inferred true | dishes examined |
|---|---|---|---|
| vegetarian | 555 rows, 9 dishes | 1,564 rows, 54 dishes | all 9; the top 45 of 54 (every dish with 1 row or more down to rank 45) |
| vegan | 104 rows, 16 dishes | 198 rows, 34 dishes | all 16; all 34 |
| gluten-free | 827 rows, 35 dishes | 4,027 rows, 161 dishes | all 35; the top 45 by rows, plus a text search of every `own_ingredients` row (part C) |
| halal | 325 rows, 19 dishes | 218 rows, 64 dishes | all 19; the top 45 |

### What the disagreements turned out to be

**Vegetarian, label true, inferred false (555 rows).** In every dish the inferred value has a
reason in the ingredients:

- Breakfast Taco Bar (362 rows): every list names pork chorizo. The published vegetarian tag is
  questionable (a diner can skip the chorizo, but the station is not vegetarian as listed).
- Matzo Ball Soup (113): 9 of 11 broth list rows name chicken soup base. The Stanfood tag
  (November 2026) says vegetarian; the recipe may have changed. The 15 list rows that are only the
  matzo balls are made "not vegetarian" by the reviewer's recorded poultry (rule problem P4).
- Garlic Noodle (38): lists name "oyster sauce". The kitchen elsewhere writes "vegetarian oyster
  sauce", and publishes no SHELLFISH code here, so it may be the vegetarian one; the list does not
  say. Left as is.
- Chicken Tinga Tostada (12), California Cobb Salad (8): chicken, bacon. **Published tag wrong.**
- Thai Red Curry Tempeh (9): the list is plant-only, but the published codes include SHELLFISH,
  and the published codes can only make a row "not vegetarian" (documented rule). The published
  data contradicts itself (vegan tag and SHELLFISH code).
- Creamy Tofu Tarragon (2), Plant-Forward Gardein "Beef" Stew (1): the lists name chicken base and
  beef soup base. Published vegan tag questionable, or the list is.
- Nuoc Cham (10): **inferred wrong, corrected.** The rows' own lists say "vegan fish sauce (soy,
  wheat)"; the reviewer had recorded fish because 40 other rows carry FISH and SHELLFISH codes. The
  recipe varies; `dish_review` now says cannot_tell with no certain animal product, so these 10 rows
  become vegetarian and vegan from their own lists, and the 40 fish rows stay not vegetarian from
  their codes.

**Vegetarian, label false, inferred true (1,564 rows).** None of the top 45 dishes is an inferred
error. Two groups:

- The two biggest are placeholders whose `false` reads as "not tagged": Chef's Choice Overnight
  Oats (503 rows, inferred from the name by the reviewer) and **Grilled Vegan/Vegetarian (496 rows,
  a dish named vegetarian that the site tags not vegetarian)**.
- The rest contain cheese, egg, ghee or cream and no meat: Pesto Tortellini Verdura (108), Tomato &
  Basil Tortellini (76), Tri Color Cheese Tortellini (62), Sundried Tomato Tortellini (16), Lemon
  Parmesan Orzo (11), Quebec-Style Cheese Curds (9), Garlic Parmesan Fries (9), Truffle Butter
  Gnocchi (6), Four-Cheese Pizza (3), Korean Potato Salad (8), Japanese Potato Salad (7), Saag Kumbh
  (7), Jeera Rice (13, ghee only), Chocolate Chip Pancakes (12), Butter Coconut Rice (1). This is a
  difference of meaning: the file counts cheese as vegetarian (owner's decision of 2026-11-10); the
  halls' tag evidently does not, and sometimes leaves out egg and ghee dishes too.
- Plant-only lists tagged not vegetarian: Smoky Grilled Portobello Steaks (10), BBQ Jackfruit (16),
  Roasted Asparagus & Baby Carrots (3), Harvest Bean Stew (1). **Published tag questionable.**
- Stations whose meat is a separate item: Burrito Bar (111), Salsa Bar (15), Bagel Bar (7).

**Vegan, label true, inferred false (104 rows).**

- Honey in the list or name: Char Siu Jackfruit Bowl (6), Crispy Korean-Style Tempeh (8) and Tofu
  (1), Smoked Mushrooms & Tofu (2), Cantaloupe Honey Mint Agua Fresca (4). **Published vegan tag
  wrong** by the file's convention (honey is not vegan).
- Dairy or egg in the list: Roti (13; "milk solids"), Plant-Forward Picadillo Burrito (10; its
  "beef" crumbles "contains egg"), Romesco Sauce (4; the focaccia has whey), Frijoles Negros Refritos
  (2; queso). **Published tag questionable.**
- Fresh Homemade Pasta (29): the list is only "semolina flour"; the reviewer guessed egg and said
  vegan cannot_tell, and its guessed egg makes the rows `false` (rule problem P4). Not corrected:
  egg is plausible in fresh pasta; the honest value would be `__ZMD`, which needs the rule change.
- Nuoc Cham (10): corrected, above.

**Vegan, label false, inferred true (198 rows).** No inferred errors found among the 34 dishes.
Chef's Choice Smoothie (43; "fruit, fruit juice, dairy alternative, sugar") and Plant-Forward Loco
Moco & Gravy (15; vegan eggs, Beyond patty) and the rest have plant-only lists. Some published
"not vegan" may reflect the shaoxing wine (Char Siu Tofu, 12) or the halls' caution about bases
(Mexican Rice 13, Louisiana Red Beans and Rice 10). **Published tag questionable** for Grilled
Peppers & Onions (10; peppers, onion, oil, salt, pepper) and Black Beans (7).

**Gluten-free, label true, inferred false (827 rows).** Almost all are the published tag that is
questionable:

- Assorted Allergy-Friendly Items (630): rule problem P1 (the rows whose text lacks the "Free from
  the top food allergens" sentence still read "sliced bread" as wheat).
- The list names wheat, often in the kitchen's own words, and the dish is tagged gluten-free:
  Thai Basil Chicken (62; hoisin and soy sauce), Thai Coconut Curry Tofu (9; "vegetarian oyster
  sauce (soy, wheat)"), Yukon Potatoes with Au Jus (8; flour), Crispy Gochujang Tofu (6; "gochujang
  (wheat)"), Korean Gochujang Shrimp (6), Roasted Thai Eggplant (6), Plant-Forward "Beef" Ropa Vieja
  (6; "gardein beef (soy, wheat)"), Furikake-Crusted Tofu (6; "furikake (sesame, tree nuts,
  wheat)"), Vegan "Meatballs" in Red Sauce (5; "canola oil [wheat]"), Scallion-Ginger Fried Rice (5;
  "Soy Sauce (soy, wheat)"), Crimson Fire Sauce (4), Crispy Korean-Style Tempeh (4), French Herb
  Rice Pilaf (3; "vegetable soup base (wheat)"), German Chicken Schnitzel (3; flour, panko),
  Eggplant Schnitzel (3; panko), Hot Dog (3; whole wheat bun). **Published gluten-free tag wrong** on
  these rows by their own lists.
- From the name only, plausible either way: Vegan Gingerbread Cookie (7), Teriyaki Meatless
  "Chicken" (3), Japanese Curry (3), Sweet Potato Garlic Flatbread (3).
- Matzo Broth (22): **inferred wrong, corrected.** `dish_facts` said wheat "named for matzo", but
  the list is water, vegetable soup base and vegetables; the matzo balls are a separate dish. Gluten
  is now cannot_tell (the soup base) and no allergen is certain.

**Gluten-free, label false, inferred true (4,027 rows).** As documented, the halls withhold the tag
from many dishes whose ingredients have no gluten: Scrambled Eggs (1,256; "eggs, canola/olive oil
blend"), Grilled Chicken (585), Tasty Tofu Scramble (436), Tater Tots (274), Breakfast Fried Rice
(179) and so on. In the top 45 I found no list that names a gluten source. Panini Station (Branner)
(97 rows) is gluten-free by its own text ("Gluten Free Bread ..."), but its `ingredients` cell is
broken (rule problem P2).

**Halal, label true, inferred false (325 rows).** All follow the documented rule (pork or alcohol
makes a row not halal); they are a difference of meaning, not inferred errors, with one exception:

- Alcohol inside a sub-ingredient: Sweet Citrus Salad (71), Strawberry Fields Salad (30), Sunny
  California Salad (18), Heirloom Tomato Caprese Salad (15), NorKale Salad (12) — one list of each
  names white wine inside the Dijon mustard of the vinaigrette; Tteokbokki (51), Gochujang-Glazed
  Tofu (4), Beef Nikujaga (1) — mirin; Japanese Potato Salad (4) — "Dijon mustard (alcohol)". R&DE's
  FAQ says it does not cook with alcohol; the kitchen's own lists say otherwise for these items.
- Pork: California Cobb Salad (8; "(non-halal) bacon"; **published halal tag wrong**), Beef
  Bourguignon (2; bacon, red wine).
- Cheesy Chicken Sausage Scramble (4): the list says "chicken apple sausage (not halal)".
  **Published halal tag contradicts the kitchen's own mark.**
- Spaghetti and Meatballs (97): **inferred wrong, corrected.** Pork appears in 2 of the 4 distinct
  lists (9 of 18 list rows); another meatball recipe is beef with mushroom and egg. `dish_facts`
  (pork yes "from one meatball version") and `dish_review` (contains pork) made all 96 Stanfood rows
  pork `true` and halal `false`. Both rows now leave pork unsettled, so these rows get `__ZMD`, as
  the documented rule for a dish whose lists differ on pork says.

**Halal, label false, inferred true (218 rows).** All are plant-only dishes the hall tags not
halal: Grilled Cheese & Tomato Basil Soup (15; Daiya cheese, plant butter), Vegetable Fried Rice
(13), Sauteed Garlic Broccolini (12), Sauteed Swiss Chard (11), Fried Plantain (10), and so on. The
halls' `false` seems to mean "not certified" rather than "contains something not halal". A
difference of meaning; nothing corrected.

## B. Published allergens against inferred allergens

For each code I listed the rows where the published list has it and the inferred does not, and the
reverse (only rows where both cells have a value: 105,281), grouped by dish and, on
`own_ingredients` rows, by the terms or names behind them.

| code | inferred, not published | published, not inferred |
|---|---:|---:|
| TREENUTS | 579 | 61 |
| PEANUTS | (4) | 58 |
| SESAME | (126) | 1,721 |
| SOY | 14,699 | 9,320 |
| EGG | 14,722 | 2,313 |
| MILK | 10,919 | 1,168 |
| WHEAT | (7,123) | 2,023 |
| FISH | 292 | 321 |
| SHELLFISH | 101 | 158 |
| COCONUT | 99 | 531 |

(Numbers in brackets are from the file's report, not examined dish by dish.)

**TREENUTS inferred, not published (579 rows).** Almost all come from pesto. `term_facts` gave
`pesto`, `pesto sauce`, `sundried tomato pesto sauce` and four similar terms MILK and TREENUTS
("pesto ordinarily includes pine nuts"), and `dish_facts` gave 17 pesto dishes TREENUTS on the same
reasoning. But every pesto recipe the kitchen writes out in its lists is nut-free (basil, canola
oil, parmesan, olive oil, garlic, lemon juice; one is called "Nut-Free Pesto Sauce"), none of those
dishes' lists names a nut, and no pesto dish is published with TREENUTS. By the instructions ("leave
out what merely might be there"), **corrected**: TREENUTS removed from the 7 pesto terms (Panini
Station's 265 rows of "sundried tomato pesto sauce" are the largest share) and the 17 pesto dishes
(Spinach Pesto Pasta, Caprese Pizza, Pesto Glazed Salmon, Tuscan White Bean Pasta and 13 smaller).
Kept where a list names the nut (Pesto Orecchiette, Orecchiette Pasta, Romesco, Paneer Butter
Masala, etc.). The remaining inferred-not-published TREENUTS come from the kitchen's own notes:
"mushroom seasoning [sesame, tree nuts, wheat]" (Vegetable Yakisoba, 8 rows) and "furikake (sesame,
tree nuts, wheat)" (Plant-Forward Loco Moco & Gravy, Furikake-Crusted Tofu). There the kitchen's
list and the kitchen's codes disagree (published findings, below).

**TREENUTS and PEANUTS published, not inferred (61 and 58 rows).** Stations where it depends on the
diner (Crepe Station, Extreme Sundae Bar, Bruschetta Bar), a few items probably marked for
cross-contact (Shamrock Shake, Pork Sausage Power Scramble with PEANUTS), Coconut Sweet Potato Mash
(coconut counted as a tree nut by the hall), and PEANUTS on Paneer Butter Masala (16 rows; its
lists name cashews, not peanuts). Nothing corrected: nothing in the lists makes these codes certain.

**SESAME published, not inferred (1,721 rows; 1,676 on rows judged from the dish).** The dish
reviewer left SESAME out where lists differ or no list exists: Char Siu Pork (220; 1 of 5 lists
names sesame seed oil inside hoisin), Assorted Bread (220; no list), Black Bean Burger (113),
Jackfruit Eggplant Mushroom Char Siu (98; no list), and many Asian-style dishes with no list.
Defensible under "almost certainly": nothing corrected. One pattern worth a decision: the kitchen's
hoisin. Its recipe as listed has wheat flour and sesame seed oil, and its notes say "(soy, wheat)"
14 times and "(sesame, soy, wheat)" 16 times, while `term_facts` has hoisin as gluten `maybe` and
SOY only, as the instructions require ("hoisin" is named under "maybe").

**SOY, EGG and MILK inferred, not published (14,699, 14,722 and 10,919 rows).** Almost all are
stations, for which the halls publish `[]`: Performance Bar (8,786 rows; it lists tofu and hard
boiled eggs), Panini Station (4,826 on Stanfood plus 685 own-list rows; cheeses, aioli), Burger
Bar (2,639), Yogurt Bar (666), Bagel Bar (578), Chef's Choice Egg Special (687), Omelet Station,
Assorted Pastries. The inferred list says what the station offers; the published `[]` means the hall
made no statement. A difference of meaning, not corrected. Others are the documented oil rule
(soybean oil in a dressing is SOY: Greek Salad 99, Mediterranean Salad 71, Sweet Citrus Salad 71).
**Corrected** where the reviewer's code rested on one version of a varying recipe or on an
assumption the kitchen's lists contradict: Turkey Burger (SOY: soy oil in one of two lists),
Creamy Tomato Soup (SOY: soy lecithin in one of two lists), Creamy Tomato Basil Soup (MILK assumed
from "creamy"; the kitchen's own tomato basil soup recipe uses coconut milk), Hawaiian Macaroni
Salad and Dill Potato Salad (see part C), Bibimbap Tofu (EGG: "a fried egg is usual"),
Plant-Forward Fennel Pizza (MILK on a plant-forward pizza), Tomato & Garlic Butter Beans (MILK:
the reviewer read "butter beans" as butter).

**SOY, EGG, MILK, WHEAT published, not inferred (9,320, 2,313, 1,168, 2,023 rows).**

- EGG on tortellini: Pesto Tortellini Verdura (584), Tomato & Basil Tortellini (174). The term
  `cheese tortellini` (263 occurrences) had MILK and WHEAT but not EGG, "the egg often in fresh pasta
  is not named". Tortellini is an egg pasta, the one cheese tortellini whose recipe the kitchen lists
  names eggs, and the table already gave EGG to Tri Color Cheese Tortellini, Sundried Tomato
  Tortellini and Cheese Tortellini. **Corrected**: EGG added to `cheese tortellini`, `tortellini` and
  four tortellini dishes.
- SOY on breads, pizza, pasta and eggs (Marinara Cheese Ravioli 949, Chilaquiles 371, Breakfast
  Burrito 351, Cheese Pizza 249, French Toast 353): the halls' codes add SOY that no listed item
  carries by its ordinary meaning (probably soybean oil or pan spray; the kitchen notes "marinara
  sauce (soy)" in some lists). Not corrected: the instructions judge a term by its ordinary meaning.
- WHEAT on Asian-style dishes (Char Siu Pork 220, Vegetable Pancit 156, Pad Thai Noodles 105,
  Mongolian Tofu 78, Mapo Tofu 72...): their lists name tamari or hoisin, which the instructions put
  under gluten `maybe`; the halls count them as WHEAT. A difference made by the instructions.
- WHEAT on Barley, Arugula & Goat Cheese Salad (32): barley is gluten but not wheat. **Published code
  questionable** (the file is right: gluten yes, no WHEAT).
- MILK on French Toast (353): the list is "chala bread, eggs, oil, powdered sugar, cinnamon"; milk
  is likely but not listed. Left as is.

**FISH (292 inferred not published, 321 published not inferred).** Inferred FISH that the halls
did not publish is almost always real fish: **Cilantro Lime Salmon (47 rows), Pesto Glazed Salmon
(45), Fish & Chips (64 of 74 rows published `[]`), Southern Fried Catfish Nuggets (3), Salt & Pepper
Jalapeno Fish (3)** have no FISH code; Thai Basil Chicken (57) lists fish sauce. Published FISH not
inferred: Udon Broth (48), Japanese Tare Sauce (39), Chicken Katsu (48), Lemongrass Pork (18) and
others judged from the name or with lists that do not name fish (dashi, katsu sauce, fish sauce
are plausible but not listed). Not corrected.

**SHELLFISH (101 / 158).** Inferred, not published: Eggplant with Black Bean Sauce (39 rows),
whose own list says "black bean garlic sauce (shellfish, wheat)", and Garlic Noodle (38; oyster
sauce). Published, not inferred: Nuoc Cham (40), California Roll in a Bowl (29; imitation crab is
fish), Dim Sum (28), Thai Red Curry Tempeh (9; plant-only list). Not corrected.

**COCONUT (99 / 531).** Inferred, not published: Caribbean Vegetable Curry (71 rows; its list has
coconut milk, published `[]`). Published, not inferred: Malai Tofu Curry (104), Panini Station
(Branner) (97; Daiya cheese), Creamy Tomato Basil Soup (80) — consistent with coconut milk in their
sauces, but no list says it. Not corrected.

**Where the instructions themselves make inferred and published differ** (not "fixed"):

- Oils count as their source (soybean oil is SOY); the halls often do not count them.
- Hoisin, tamari, teriyaki, gochujang are gluten `maybe` by instruction; the kitchen's own notes
  say wheat for hoisin and gochujang every time they appear.
- Station allergens: the inferred list names what the station offers; the hall publishes `[]`.

## C. Internal consistency

**Row checks on `own_ingredients` rows (44,484 rows).** I searched each row's `ingredients` for the
names in the brief and the obvious relatives, and compared with the row's inferred cells:

| check | rows that contradict | what they were |
|---|---:|---|
| `inferred_alcohol` false with wine, mirin, sake, sherry, beer, rum, bourbon, vodka, marsala... (not vinegar, not alcohol-free) | 0 | |
| `inferred_root` false with garlic, onion, scallion, shallot, leek, chive, ginger, potato, carrot, beet, radish, turnip and the rest | 0 | |
| `inferred_glf` true with flour, wheat, pasta, bread, barley, soy sauce, seitan, couscous, noodle, tortilla... | 51 | all fine: mustard flour (18), sweet potato noodle (13), "tortilla" (gluten `maybe` by instruction, ruled out by the dish reviewer for corn tortilla dishes), konjac root flour (7), tortilla chip (5) |
| `inferred_pork` false with bacon, ham, pork, pancetta, prosciutto, lard, chorizo, salami, pepperoni | 0 | |
| `inferred_veg` true with chicken, beef, fish, shrimp, gelatin, anchovy, tuna and the rest (not plant substitutes) | 0 | |
| `inferred_allergens` without MILK and with butter, cheese, cream, milk, whey, ghee... | 262 | all plant products: rice milk (220), mozzarella "cheese" (24), sub "butter" (7), "ghee or oil" (7, an either-or) |
| without EGG and with egg, mayonnaise, aioli | 0 | |
| without FISH and with fish sauce, anchovy, Worcestershire, tuna, salmon | 0 | |

**Cells that contradict each other on the same row**, all rows: `inferred_veg` true with FISH or
SHELLFISH in `inferred_allergens`, `inferred_vgn` true with MILK or EGG, `inferred_glf` true with
WHEAT. 43 rows, 8 dishes, all caused by `dish_facts` stating as certain what only some versions of
the dish have. **Corrected**: Hawaiian Macaroni Salad (18 rows vegetarian with FISH: three lists
have tuna and whole milk, a later one is semolina pasta, mayonnaise and green onion; the diet stage
matched Stanfood's codes to the tuna-free version, while `dish_facts` claimed FISH and MILK as
certain), Dill Potato Salad (9; one list has no mayonnaise), Plant-Forward Fennel Pizza (6), Bibimbap
Tofu (5), Tomato & Garlic Butter Beans (1). Left: Mushroom & Just Egg Gyudon (2; the Just Egg is
plant-based, so the row is right, and EGG comes from the reviewer reading "Just Egg"), Caccio e Pepe
(1; the list omits the cheese the name promises; no `dish_review` row exists to correct), Kale
Laing (1; the kitchen's own note on "black bean garlic sauce" says shellfish, and the hall tags the
dish vegan; left for the owner).

**`dish_facts` says "no" while the dish's own usable lists say "yes"** (Stanfood rows and rows
without their own list take the dish's value). Gluten: 0 dishes. Alcohol: 1 (Mushroom & Just Egg
Gyudon, no rows judged from the dish). Root: 9 dishes, 797 rows judged from the dish. **Corrected**
7 with such rows: Tandoori Naan (68 of 70 list rows name carrot fiber; 277 rows), Gluten Free Dinner
Rolls (tapioca starch and syrup; 157), Udon Noodles (tapioca starch; 142), Cranberry Relish and
Cranberry Orange Relish (beet sugar; 11) to `yes`; Fried Plantain (ginger in 1 of 67 list rows; 209)
and Apple Pie (tapioca syrup in 1 of 2 lists; 1) to `cannot_tell`. These follow the instructions
("products made from a root count"). Whether refined beet sugar and tapioca starch should count for
a Jain reader is a question for the owner: as the instructions stand, they do, and the term table
already says so for every list.

## D. The ingredient names

The `ingredients` column holds 2,203 distinct names. I read all of them with their row counts.

**One ingredient under two spellings: corrected** (94 terms, through `canonical`). Groups:

- A generic word dropped or added: parmesan / parmesan cheese (91 rows of the short form), swiss,
  provolone, cheddar, feta, mozzarella, fontina, pepper jack, white cheddar, monterey (from a mac and
  cheese list of cheeses) to "... cheese"; queso fresco cheese, paneer cheese; mayo, vegan mayo to
  mayonnaise; cod fish, tilapia fish, pollock fish; spaghetti pasta, macaroni pasta, orzo pasta;
  hoisin / hoisin sauce, tamari sauce / tamari (480 rows), marinara / marinara sauce, sriracha
  sauce, sambal sauce, tabasco / tabasco sauce, chimichurri, miso paste, white miso paste, gochujang
  paste, tahini paste; natural flavoring / natural flavor (240 rows), artificial flavoring;
  jalapeno pepper, jalapeno chili (and two more) to jalapeno; habanero chili, habanero pepper;
  guajillo, pasilla, cajun (to cajun seasoning).
- chile / chili: serrano chile, thai chile, thai red chile, green chile, chile pepper, red chile
  flake, chipotle chile, dried guajillo chile, pasilla chile, chili serrano.
- Word order: garlic chili sauce / chili garlic sauce, gum acacia, bleached enriched flour,
  oleoresin paprika, italian blend seasoning, seasonal roasted vegetable, spice seasoning, coleslaw
  cabbage, green and red bell pepper, sugar cane / cane sugar, sugar beet / beet sugar.
- Label and spelling variants: yellow 5, yellow 6, blue #1 to the "fd and c ..." forms; a1 sauce;
  crabmeat; aniseed; yucca (to yuca); glycerine; shaoxing rice wine; kaffir leaf; annatto color;
  liquid smoking flavoring.
- A description kept in the name: "romano cheese made from sheep's milk" to romano cheese, "olive
  stuffed with minced pimiento chili pepper" to stuffed olive.
- Oils named by their source inside a sub-list of oils ("vegetable oil [canola, palm, soybean,
  sunflower]"): canola (98 rows), sunflower (27), cottonseed (12) to "... oil".

**Left as they are**, and why:

- Two ingredients in one name, which a canonical name cannot split: joined by "and" (mozzarella and
  parmesan cheese 159 rows, salt and pepper 20, garlic powder and citric acid 12, cream and butter 6,
  heavy cream and cheddar cheese 5, gruyere and parmesan cheese 5, butter and cotija cheese 6,
  breadcrumbs and batter 5, and 15 more) or by a missing comma in the published text (guar gum rice
  bran extract 32, corn starch maltodextrin 31, dextrose garlic powder 7, basil kale 4, carrot
  mushroom 2, onion tomatillo 2, mushroom seasoning black pepper 2, chicken canola oil 1, panko frying
  oil soy sauce 1, "brown sugar. oyster sauce" 1). See rule problem P3.
- Either-or names (canola or soybean oil 432, ghee or oil 12, yellow or red onion 8, yukon gold or
  russet potato 8): the item is one of two; the name says so honestly.
- Dish names inside station lists (chick'n shawarma wrap, thai basil chicken, hawaiian macaroni
  salad, shrimp and grits): the station lists dishes, not ingredients.
- Station items (seasonal assortment of fresh vegetable 2,651, salad 2,651, whole grain 2,651): the
  Performance Bar's components, not single ingredients, but they are what was published.
- Synonyms that the instructions say must not be merged (garbanzo bean / chickpea, kaffir / makrut
  lime leaf, dried garlic / dehydrated garlic, ground cumin / cumin powder).
- Unclear fragments I could not resolve from the text: "white powder" (7 rows; listed after nutmeg
  in a white sauce, perhaps white pepper), "kashmiri" (1), "masala" (78), "potassium" (1),
  "disodium" (7; split from "disodium dihydrogen pyrophosphate" by a comma in the source).
- "canola oil blend" (7) and "canola/oil blend" (8) may be the canola/olive oil blend; not merged,
  as that is a guess.

## Published labels that look wrong or mean something different

These are the sources' own cells; nothing in the file changes them. Row counts are rows of the file.

**The published label looks wrong (by the dish's own published list or name):**

| dish | rows | label | why |
|---|---:|---|---|
| Breakfast Taco Bar | 362 | vegetarian | every list names pork chorizo |
| Chicken Tinga Tostada | 12 | vegetarian | chicken |
| California Cobb Salad | 8 | vegetarian, halal | chicken, "(non-halal) bacon" |
| Grilled Vegan/Vegetarian | 496 | not vegetarian | the dish is named vegetarian |
| Cheesy Chicken Sausage Scramble | 4 | halal | the list says "(not halal)" |
| Char Siu Jackfruit Bowl, Crispy Korean-Style Tempeh and Tofu, Smoked Mushrooms & Tofu, Cantaloupe Honey Mint Agua Fresca | 6, 9, 2, 4 | vegan | honey in the list or the name |
| Roti, Plant-Forward Picadillo Burrito | 13, 10 | vegan | "milk solids"; crumbles "contains egg" |
| Thai Basil Chicken | 62 | gluten-free; no FISH | hoisin, soy sauce, fish sauce |
| 15 dishes listed in part A under "gluten-free, label true" | 77 | gluten-free | the list names wheat, often "(wheat)" in the kitchen's own note |
| Cilantro Lime Salmon, Pesto Glazed Salmon | 47, 45 | no FISH | salmon |
| Fish & Chips | 64 | allergens `[]` | battered cod (wheat, whey) |
| Southern Fried Catfish Nuggets, Salt & Pepper Jalapeno Fish | 3, 3 | no FISH | fish |
| Caribbean Vegetable Curry | 71 | allergens `[]` | coconut milk |
| Creole Chicken | 18 | allergens `[]` | butter, Worcestershire, flour |
| Eggplant with Black Bean Sauce | 39 | no SHELLFISH | "black bean garlic sauce (shellfish, wheat)" in its own list |
| Vegetable Yakisoba, Plant-Forward Loco Moco & Gravy, Furikake-Crusted Tofu | 33, 61, 16 | no TREENUTS | the kitchen's own notes say "tree nuts" |
| Panini Station (own lists) | 685 | no MILK | provolone, cheddar, "cheeses" |
| Thai Red Curry Tempeh | 9 | vegan, and SHELLFISH | the two published cells contradict each other; the list is plant-only |
| Smoky Grilled Portobello Steaks, BBQ Jackfruit, Grilled Peppers & Onions, Black Beans | 10, 16, 10, 7 | not vegetarian or not vegan | plant-only lists |

**The label means something different from the inferred value:**

- Vegetarian: the halls' tag leaves out many dishes with cheese, egg or ghee (tortellini, orzo,
  cheese curds, potato salads, jeera rice: 348 rows in 15 dishes in part A). The file counts cheese as
  vegetarian by the owner's decision.
- Gluten-free: the halls withhold the tag from plain dishes (4,027 rows, documented).
- Halal: the halls' `false` on plant-only dishes (218 rows) reads as "not certified". The file's
  alcohol rule counts wine inside Dijon mustard and mirin (206 halal-tagged rows in the nine dishes named in part A).
- Allergens: stations get `[]` from the halls (Performance Bar alone has 8,786 such rows; Panini
  Station, Burger Bar, Yogurt Bar, Bagel Bar and others add several thousand more); the halls add SOY to many breads and pastas and WHEAT to tamari and hoisin
  dishes; they code barley as WHEAT (32 rows) and coconut as a tree nut (6 rows).

## Rule problems

None changed; each is described with the rows that show it.

**P1. The allergy-friendly station's plain lists still read as wheat (630 rows).** The notice fix
catches the texts with "Free from the top food allergens", but 630 Arrillaga rows of Assorted
Allergy-Friendly Items (entree-today) have only the item list ("sliced bread, alternative milk,
vegan yogurt, chia seed puddings, overnight oats, seed bars, granola", and three shorter variants).
There `sliced bread`, `bread` and `burger bun` are WHEAT and gluten `yes` by their ordinary meaning,
and "yes wins", so the rows say `inferred_glf = false`, `["WHEAT"]`, against the station's purpose
and its `labeled_glf = true`. Change: treat every list of this dish as the notice already treats the
others (for example a per-dish exception list beside `NOTICE`), or record an owner decision for it.

**P2. A list without commas loses its head items (97 rows).** Panini Station (Branner)'s text is
"Gluten Free Bread Sliced Turkey Sliced Ham Roasted Vegetables (Eggplant, Squash, Bell Pepper)
Sliced Daiya Cheese Guacamole Spread". `leaf_terms` reads the whole run before the bracket as the
head of a sub-list and drops it, so the `ingredients` cell is `["eggplant","squash","bell pepper"]`:
the bread, turkey, ham, cheese and guacamole are gone. Its vegetarian and pork values are still
right only because the dish reviewer recorded pork and poultry. Change: in `read_list`, mark a list
unusable (a new problem such as `no_separators`) when its head before a sub-list bracket is longer
than a few words, or when a long text has no top-level comma.

**P3. Two ingredients in one term cannot be named.** A term joined by "and" or by a missing comma
(part D: about 25 names, 300 rows) can have only one canonical name, so one of the two ingredients
is hidden behind a combined name. Change: either split top-level " and " joins in `leaf_terms` where
both halves are known terms, or let `canonical` hold a `;`-separated list. The facts of such terms
are already judged on the whole phrase, so values are not affected.

**P4. A dish reviewer's "contains" overrides its own "cannot_tell".** In `csv_row`, `veg is True and
contains & MEAT` makes a row not vegetarian whenever the reviewer recorded a meat, even when the
reviewer's verdict was `cannot_tell`; the same holds for vegan. That is intended for stations whose
lists did not parse (Panini Station (Branner), 441 rows), but it also turns definite list-based
labels into `false` where the recipe only varies or the reviewer guessed: Matzo Ball Soup (107 rows
where the lists said vegetarian), Fresh Homemade Pasta (29 rows vegan from the list "semolina
flour"), Crispy Corn Tostada (3). In all, 551 vegetarian and 481 vegan labels are turned by a
reviewer who said `cannot_tell`. Change: when the reviewer's verdict is `cannot_tell`, make the
value `__ZMD` instead of `false`, unless the lists failed to parse.

**P5. The vegetarian labels and the allergen column choose lists differently.** On a row without
its own list, the diet stage drops the dish's lists that contradict the row's published codes
(Hawaiian Macaroni Salad on Stanfood keeps only the tuna-free version), while
`inferred_allergens` comes from `dish_facts`, which judged every list. One row can then say
vegetarian and FISH. The table correction removes five of the eight cases found (39 of 43 rows), but the rule can
produce more as tables change. Change: add the row-level checks of part C ("vegetarian row with FISH
or SHELLFISH", "vegan row with MILK or EGG", "gluten-free row with WHEAT") to
`all_dishes_report.py`'s "checks that must hold".

**P6. Oils named by their source inside a sub-list.** In "vegetable oil [corn, canola, sunflower
oil]" the term `corn` is the oil but is looked up as the vegetable corn (its name in `ingredients`
is "corn"). I corrected the names of `canola`, `sunflower` and `cottonseed`, which appear only as
oils, but `corn` and `soybean` are used both ways and one term has one row. I did not count the
rows. Change: in `leaf_terms`, when a bracket follows an oil ("vegetable oil", "oil"), append
" oil" to its parts that lack it.

The fixes R1 to R7 of the sample audit behave as described: no `own_ingredients` row misses an
allergen code noted in its own text (R1); no row where the dish reviewer said `cannot_tell` says
gluten-free, root-free or alcohol-free (R2); no `own_ingredients` row misses a code of its dish's
`dish_facts` (R3); no row without its own list has `[]` (R4); the allergy-friendly texts with the
"Free from" sentence are `__ZMD` (R5; see P1 for the rest); "corned beef brisket" and "vegetable soup
base" are kept as names (R6); Flavor Forward Legumes and Craveable Grains, whose only text is the
"No Alliums" notice, now have `__ZMD` for vegetarian and vegan (R7).

## What a reader of the file should and should not rely on

- **`inferred_veg`, `inferred_vgn`, `inferred_meat`, `inferred_animal_products`, `inferred_pork`**:
  where the label disagrees, the inferred value was right in every dish I read except Nuoc Cham and
  Spaghetti and Meatballs (corrected). Most disagreements are the published tag (pork in a taco bar,
  honey in a "vegan" dish) or a different meaning (cheese). Rule P4 makes some rows `false` where
  `__ZMD` would be honest (110 vegetarian and 32 vegan cells outside Panini Station (Branner) and
  Plant-Forward Picadillo Burrito).
- **`inferred_glf`**: reliable in the direction "contains gluten" except for the 630
  allergy-friendly rows (P1). Where it says gluten-free and the hall does not, that is usually the
  hall's caution, not a hidden gluten. Still say "ingredients only".
- **`inferred_hal`**: narrow by design; its `false` comes from pork or from alcohol the kitchen's
  own lists name, including wine inside Dijon mustard. Say so when it is used.
- **`inferred_root`**: counts products of roots (tapioca starch, beet sugar, carrot fiber), by the
  instructions; a reader may want to know that.
- **`inferred_allergens`**: "at least these". On stations it lists what the station offers. It
  differs from the halls' codes by design for oils, hoisin and tamari. After these corrections pesto
  no longer counts as tree nuts and tortellini counts as egg.
- **`labeled_allergens`**: do not read `[]` as "free of allergens": the halls publish `[]` for
  stations and for some single dishes that plainly contain fish, coconut or wheat (table above).
- **`ingredients`**: about 25 names still hold two ingredients (P3), and one Branner station's 97
  rows lose most of their items (P2). Counts of common ingredients are otherwise sound; after these
  corrections the main spelling splits are merged.

## What I did not get to

- The gluten-free "label false, inferred true" direction beyond its top 45 dishes was checked only
  through the text search of part C, not dish by dish.
- In part B, published-but-not-inferred SESAME, SOY and WHEAT on rows judged from the dish name
  were read for the top 40 dishes only; codes on many no-list dishes (teriyaki, naan, katsu) were
  judged plausible but not certain and left alone.
- I did not count the rows affected by P6, and I did not check whether the vegetarian and vegan
  labels of the 7,580 Performance Bar station rows match the station's meaning.
- The corrections have not been applied and the file not rebuilt, so the counts above are before
  correction.
