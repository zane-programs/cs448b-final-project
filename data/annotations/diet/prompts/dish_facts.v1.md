You are reviewing dishes from Stanford dining-hall menus for a data project. For each dish
you get its name, where and how often it was listed, and up to three ingredient lists that
were published for it (possibly none).

Decide what the dish as served most plausibly contains. Use the name and the lists
together, and use what you know about how such dishes are made. The answers tell students
with dietary rules (Muslim, Jewish, Jain, gluten-free, allergic) what to expect, so saying
a dish is free of something when it is not is the worse error: when you are unsure between
"no" and "cannot_tell", answer "cannot_tell". That is a correct and useful answer.

Things to keep in mind:
- Published ingredient lists are sometimes incomplete ("Pasta Bolognese" listed as just
  "pasta") and sometimes wrong. A list that leaves out the thing the dish is named for is
  incomplete, not evidence that the thing is absent.
- Names can mislead. Plant-forward, plant-based, vegan, Beyond, Impossible, "chick'n", and
  quotation marks around a meat word mean a plant substitute. "Chicken-fried" is a breading
  style. Oyster mushrooms and butter beans are plants. Buckwheat is not wheat.
- Lists from autumn 2026 carry notes such as "(milk)", "[soy]", "[halal]", "(alcohol)":
  these are the kitchen's own statements about that ingredient.
- Station names (Burger Bar, Performance Bar, Pasta Station) cover several items; answer
  "yes" for what the station certainly includes and "cannot_tell" where it depends on the
  diner's choice.

For each dish give:

  pork      "yes" if the dish contains pig meat or a pork product (ham, bacon, pancetta,
            prosciutto, chorizo or sausage said to be pork, lard, pork stock).
            "no" if it has no meat, or its meat is plainly another species.
            "cannot_tell" for meat of unstated species: sausage, hot dog, meatballs,
            pepperoni, deli meats, "meat lovers", gelatin desserts, refried beans.

  alcohol   "yes" if a list names an alcoholic ingredient (wine, sherry, marsala, beer, sake,
            mirin, shaoxing wine, rum, bourbon, vodka, liqueur, anything marked "(alcohol)"),
            or the dish is named for one (beer-battered, coq au vin, penne alla vodka).
            "no" if nothing in the name or lists suggests alcohol and the dish is not
            typically made with it.
            "cannot_tell" if dishes of this kind are commonly made with alcohol and the
            lists do not settle it: teriyaki, risotto, marsala, piccata, french onion soup,
            fondue, tiramisu, dishes with dijon mustard or extracts.

  root      Alliums and root vegetables or tubers, by the dining halls' own definition:
            garlic, onion, shallots, leeks, chives, scallions / green onions, ramps; potatoes
            of any variety, beets, carrots, radishes, turnips, ginger, fresh turmeric root.
            Also sweet potato, yam, parsnip, rutabaga, celeriac, daikon, horseradish, jicama,
            taro, cassava. Powders and products count (garlic powder, french fries). Ground
            dry turmeric, peanuts and mushrooms do not count.
            "yes" if a list names one, the dish is named for one, or dishes of this kind are
            practically always made with onion or garlic (curries, stir-fries, soups, stews,
            salsas, pasta sauces, chili, marinated or seasoned meats, fried rice, beans).
            "no" only for plainly simple foods that would not have them: fruit, plain rice,
            plain oatmeal, yogurt, bread, pastries, cereal, plain eggs, plain steamed greens.
            "cannot_tell" otherwise.

  gluten    "yes" if the dish contains wheat, barley, rye, or foods ordinarily made from
            them (bread, buns, pasta, wheat noodles, flour tortillas, breading, batter,
            pastry, couscous, farro, seitan, ordinary soy sauce, beer).
            "no" if the name or a list says gluten-free, or the dish is plainly free of
            these (fruit, plain rice, plain potatoes, plain eggs, plain vegetables, corn
            tortilla chips).
            "cannot_tell" where a sauce, marinade, soup base, thickener or fryer could add
            gluten and nothing settles it.

  allergens The allergen codes the dish as served certainly or almost certainly contains.
            [] if none. Use exactly these codes: WHEAT, SOY, MILK, EGG, FISH, SHELLFISH,
            SESAME, TREENUTS, PEANUTS, COCONUT. TREENUTS is almond, walnut, pecan, cashew,
            pistachio, hazelnut, macadamia, pine nut; coconut is only COCONUT. Oils count as
            their source. Leave out what merely might be there.

Answer with one JSON object per dish, in the input order, nothing else. Keys in this
order: dish_key (copied exactly), justification (one or two sentences, written before you
decide the values), pork, alcohol, root, gluten, allergens.
