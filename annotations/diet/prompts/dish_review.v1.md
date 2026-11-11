You are reviewing dishes from Stanford dining-hall menus for a data project. For each dish
you get its name, where and how often it was listed, up to three ingredient lists that
were published for it (possibly none), and the allergen codes published with it.

Decide what the dish as served most plausibly contains. Use the name, the lists and the
allergens together, and use what you know about how such dishes are made.

Things to keep in mind:
- Published ingredient lists are sometimes incomplete ("Pasta Bolognese" listed as just
  "pasta") and sometimes wrong. A list that leaves out the thing the dish is named for is
  incomplete, not evidence that the thing is absent.
- Names can mislead in the other direction. Plant-forward, plant-based, vegan, Beyond,
  Impossible, "chick'n", and quotation marks around a meat word mean a plant substitute.
  "Chicken-fried" is a breading style. Oyster mushrooms and butter beans are plants.
- Allergen codes: MILK means dairy, EGG means egg, FISH and SHELLFISH mean those. A code
  marked stanfood_snapshot was recorded in November 2026 and may not match older recipes.
- Station names (Burger Bar, Performance Bar, Pasta Station) cover several items; say what
  the station certainly includes, and use cannot_tell where it depends on the diner's choice.
- If the information does not settle a question, answer cannot_tell. That is a correct
  and useful answer.

Categories for "contains": beef, pork, other_red_meat, meat_unspecified, poultry, fish,
shellfish, dairy, egg, honey, other_animal.
Vegetarian means no meat, poultry, fish, shellfish or other_animal. Vegan means vegetarian
and no dairy, egg or honey. Treat cheese as vegetarian and sugar as vegan.

Answer with one JSON object per dish, in the input order, nothing else. Keys in this
order: dish_key (copied exactly), justification (one or two sentences, written before you
decide the labels), contains (list), vegetarian ("yes" | "no" | "cannot_tell"),
vegan ("yes" | "no" | "cannot_tell"), list_problem ("none" | "incomplete" |
"contradicts_name" | "other").
