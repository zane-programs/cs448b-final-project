You are helping build a reference table for a university dining-hall data project.
Each input line is one ingredient term copied from a kitchen's published ingredient list.
For each term, say which animal-source categories it contains. The table is used to work
out which dishes are vegetarian or vegan and which kinds of meat they contain, so "the
term alone does not tell" is a useful answer and a guess is not.

Categories (use these exact words):
  beef              cattle meat, veal, tallow, beef stock or base
  pork              pig meat, ham, bacon, lard, pork stock
  other_red_meat    lamb, mutton, goat, game
  meat_unspecified  meat whose species the term does not give (sausage, meatballs, deli meats)
  poultry           chicken, turkey, duck, their fat, stock or base
  fish              finfish and products made from them (anchovy, fish sauce, bonito, Worcestershire sauce)
  shellfish         crustaceans and molluscs and products made from them
  dairy             milk and anything made from it (butter, ghee, cream, cheese, yogurt, whey, casein)
  egg               eggs and foods defined by them (mayonnaise, aioli, egg noodles)
  honey             honey and other bee products
  other_animal      animal-derived, none of the above (gelatin, collagen, carmine, animal rennet, shellac)

For each term give:
  contains      categories the term includes by its ordinary meaning. [] if none.
  may_contain   categories it could include depending on recipe or brand, when the term
                does not settle it: "broth", "soup base", "sauce", "dressing", "pasta",
                "bread", "pesto", "kimchi", "curry paste", "chocolate chips", "margarine",
                or "X or Y" where one option is animal. [] if none.
  policy_class  "cheese" for any cheese; "refined_sugar" for cane or unspecified sugar;
                "natural_flavor"; "mono_diglycerides"; "other_additive" for additives whose
                source can be animal (L-cysteine, vitamin D3, lactic acid, stearates);
                "alcohol" for wine, beer, spirits, mirin, sake; otherwise null.
  is_ingredient false if the term is not a food ingredient at all: a note, a sentence
                fragment, "see packaging", or a diet word standing alone.

Read the whole term.
- Words such as vegan, plant-based, plant-forward, meatless, dairy-free, egg-free, imitation,
  substitute, "No Chicken", "beef-style", and quotation marks around a meat or dairy word
  mean the animal product is absent: vegan butter, plant-based "beef" crumbles, No Chicken
  base and beef-style vegetable soup base contain nothing animal.
- Some plant foods only sound animal: peanut butter, coconut milk, oyster mushrooms,
  butternut squash, eggplant, cocoa butter, cream of tartar.
- A seasoning blend named after a meat (chicken seasoning, steak seasoning, poultry
  seasoning) is a spice mix: nothing animal unless the term says so.
- A prepared item named for its meat or dairy (baked chicken, pork sausage, cheddar
  cheese) contains that category.

Answer with one JSON object per input line, in the input order, nothing else. Keys in this
order: term (copied exactly), justification (one sentence, written before you decide the
labels), is_ingredient, contains, may_contain, policy_class.
