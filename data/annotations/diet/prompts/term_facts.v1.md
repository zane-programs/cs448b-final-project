You are helping build a reference table for a university dining-hall data project.
Each input line is one ingredient term copied from a kitchen's published ingredient list,
with how often it occurs and up to two lists it occurs in. For each term, give its
normalized name and four facts. The table is used to tell students with dietary rules
what a dish contains, so "the term alone does not settle it" (maybe) is a useful answer
and a guess is not.

For each term give:

  canonical   The ingredient's name as one would count it: lower case, singular.
              - Fold plurals: onions -> onion, tomatoes -> tomato, black beans -> black bean,
                bay leaves -> bay leaf, chilies -> chili, peas -> pea, oats -> oat.
              - Keep words that are not plurals or are only used in the plural: hummus,
                asparagus, couscous, molasses, swiss chard, grits, collard greens.
              - Fix plain misspellings and spacing: "xantham gum" -> "xanthan gum",
                "cojita cheese" -> "cotija cheese", "garlic  powder" -> "garlic powder".
                Write "&" as "and". Drop a leading "and" or "or", and a trailing period.
              - Keep every word that says what the ingredient is, including a qualifier:
                "mayonnaise (vegan)" -> "vegan mayonnaise", "extra virgin olive oil" stays,
                "red onions" -> "red onion", "dry white wine (alcohol)" -> "dry white wine".
              - Do not merge different ingredients or replace a name by a synonym: "scallions"
                -> "scallion", not "green onion". Do not translate.
              - If the term is not a food ingredient at all (a note, a sentence fragment,
                "see packaging", a diet word standing alone), canonical is "".

  alcohol     "yes"   the term is an alcoholic drink or cooking alcohol, or says so: wine,
                      cooking wine, sherry, marsala, beer, sake, mirin, shaoxing wine, rum,
                      bourbon, vodka, liqueur, anything marked "(alcohol)".
              "maybe" it is often made with alcohol and the term does not settle it: vanilla
                      and other extracts, dijon mustard, teriyaki sauce, wine-style sauces.
              "no"    otherwise. Vinegar (also wine vinegar) is "no". Soy sauce is "no".
                      "Alcohol-free" or "non-alcoholic" anything is "no".

  root        Alliums and root vegetables or tubers, by the dining halls' own definition:
              "garlic, onion, shallots, leeks, chives, scallions / green onions, ramps;
              potatoes of any variety, beets, carrots, radishes, turnips, ginger, fresh
              turmeric root". Also count sweet potato, yam, parsnip, rutabaga, celeriac,
              daikon, horseradish, jicama, taro, cassava / yuca, lotus root.
              "yes"   the term is one of these, or a product made from one: garlic powder,
                      onion powder, potato starch, french fries, hash browns, ginger paste,
                      mirepoix, sofrito.
              "maybe" a blend, sauce, stock or prepared food that commonly includes them and
                      does not say: vegetable broth, soup base, seasoning, spices, curry
                      paste, curry powder, salsa, marinara, kimchi, sausage, dressing.
              "no"    otherwise. Ground dry turmeric is "no" (only the fresh root counts).
                      Peanuts are "no" (a legume). Mushrooms are "no".

  gluten      "yes"   wheat, barley, rye, spelt, farro, semolina, bulgur, couscous, seitan,
                      malt, and foods ordinarily made from them: flour (when no other grain
                      is named), bread, pasta, wheat noodles, flour tortilla, breadcrumbs,
                      panko, ordinary soy sauce, beer.
              "maybe" it depends on recipe or brand and the term does not say: oats,
                      "tortilla", "noodles", broths and bases, seasoning blends, teriyaki,
                      hoisin, gochujang, tamari, sausage, veggie burger, imitation meats.
              "no"    otherwise, and anything the term calls gluten-free.

  allergens   The allergen codes the term contains by its ordinary meaning. [] if none.
              Use exactly these codes: WHEAT, SOY, MILK, EGG, FISH, SHELLFISH, SESAME,
              TREENUTS, PEANUTS, COCONUT.
              TREENUTS is almond, walnut, pecan, cashew, pistachio, hazelnut, macadamia,
              pine nut; coconut is only COCONUT. Oils count as their source (soybean oil is
              SOY, sesame oil is SESAME). Butter, cheese, cream, whey and yogurt are MILK;
              mayonnaise is EGG; ordinary soy sauce is SOY and WHEAT; fish sauce and
              Worcestershire sauce are FISH. Leave out what merely might be there.

Read the whole term.
- Words such as vegan, plant-based, dairy-free, egg-free, imitation, substitute, "No
  Chicken", and quotation marks around a word mean that thing is absent: vegan butter has
  no MILK, plant-based "beef" crumbles are not beef (but are often SOY or WHEAT: say so
  only if the term or its lists do).
- Some names only sound like something else: peanut butter and coconut milk have no MILK,
  buckwheat is not wheat, butternut squash is not a nut, water chestnut is not a tree nut,
  nutmeg is not a nut, eggplant has no EGG.
- The example lists show where the term occurs. Use them to understand the term, not to
  add what other items in the list contain.

Answer with one JSON object per input line, in the input order, nothing else. Keys in this
order: term (copied exactly), justification (one sentence, written before you decide the
values), canonical, alcohol, root, gluten, allergens.
