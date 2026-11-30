# Reviews of the model-made labels

The four tables one folder up (`term_facts.v1.csv`, `dish_facts.v1.csv`,
`ingredient_terms.v1.csv`, `dish_review.v1.csv`) were first filled by Claude Haiku 5.5, batch by
batch (`../runs/`). This folder holds what stronger models changed afterwards, on 2026-11-30:

- `<table>.v1.sonnet_N.jsonl`: corrections by **Claude Sonnet 5.5** reviewers, who each read one
  part of a table from top to bottom looking for Haiku's mistakes.
- `<table>.v1.opus_N.jsonl`: corrections by **Claude Opus 5.5** in the final check.
- `opus_sample_audit.md`, `opus_disagreements.md`: the two Opus reports, as written.

A corrections file has one JSON object per corrected row: a whole replacement row whose
`justification` says what was wrong. `tools/pipeline/annotate/apply_review.py` checks each line
with the rules of the ingest and replaces the row; the table then names the reviewing model in
`method` and this file in `method_detail`. Reviewers never edited a table, a prompt or code.
None of them was shown the held-out check set in `../gold/`.

No person has reviewed these labels row by row. Zane set the procedure (three tiers, each
checking the one before) and the definitions; the judgements are the models'.

## Counts

| table | rows | still Haiku's | decided by Sonnet | decided by Opus |
|---|---|---|---|---|
| `term_facts.v1.csv` | 2,788 | 2,494 | 178 | 116 |
| `dish_facts.v1.csv` | 3,329 | 3,232 | 59 | 38 |
| `ingredient_terms.v1.csv` (the 105 rows added on 2026-11-30, and 24 older rows Opus corrected) | 1,965 | 1,938 | 3 | 24 |
| `dish_review.v1.csv` (67 rows added on 2026-11-30) | 1,626 | 1,622 | 2 | 2 |

A row corrected by Sonnet and again by Opus counts as Opus's. Corrections written: 250 by
Sonnet in 14 files, 180 by Opus in 5.

## Sonnet: what each reviewer did

| file | read | corrected | main kinds of mistake |
|---|---|---|---|
| `term_facts.v1.sonnet_1` to `_3` | all 2,784 terms, in three parts | 57 | single spices given root "maybe"; garlic-heavy sauces given root "no"; qualifiers dropped from names; near-duplicate terms with different facts |
| `term_facts.v1.sonnet_4` | every name in the table, for consistency across the whole table | 127 | one ingredient under two names (hyphens, word order, "5 spice" and "five spice", ten spellings of the canola/olive oil blend); misspellings |
| `dish_facts.v1.sonnet_1` to `_5` | all 3,329 dishes, in five parts | 60 | an allergen a list plainly implies was missing (tofu without SOY); root "cannot tell" although a list names onion; alcohol "yes" from a vinegar, or "no" where lists disagree about mirin |
| `ingredient.v1.sonnet_1`, `dish_review.v1.sonnet_1` | the 101 terms and 65 dishes new since 2026-11-10 | 3 | |
| `term_facts.v1.sonnet_5`, `ingredient.v1.sonnet_2`, `dish_review.v1.sonnet_2` | the 4 terms and 2 dishes added after the final check changed the parser | 3 | "plant-forward mayonnaise" given EGG |

## Opus: the final check

**`opus_sample_audit.md`.** 200 rows of the built file, drawn at random with a fixed seed from
the rows on trusted services (70 with their own ingredient list, 90 judged from their dish's
lists, 40 from the dish's name), each judged on eleven cells. 28 of the 2,200 cells were wrong,
in 26 rows: 15 `inferred_allergens`, 9 `ingredients`, 3 `inferred_glf`, 1 `inferred_root`, and
none of the vegetarian, vegan, meat, animal-product, pork, halal or alcohol cells. Ten came from
table rows (37 corrections, with their siblings) and eighteen from rules in the code.

**`opus_disagreements.md`.** Every place where the file contradicts itself or the published
labels: label against inferred value for each of the four labels, published against inferred
allergens code by code, inferred cells against the row's own ingredients, and all 2,203
ingredient names. 143 corrections. Its section "Published labels that look wrong or mean
something different" lists dishes whose published tags or allergen codes do not match their own
published ingredients.

**Both reports describe the file as it was when they were written.** They were followed by
changes to the code, so some of what they report no longer holds:

| reported | what was changed afterwards |
|---|---|
| audit R1: allergen notes inside lists (`soy sauce (soy, wheat)`) were ignored | they now count towards `inferred_allergens` and gluten |
| audit R2: a list's "no" outweighed the dish reviewer's "cannot tell" | the value is now `__ZMD` |
| audit R3: a row's allergens ignored the dish reviewer's | the two are now joined |
| audit R4: a reviewer's empty allergen list was published as `[]` | on a row without its own list it is now `__ZMD` |
| audit R5, disagreements P1: the allergy-friendly station's "sliced bread" read as wheat | its texts are now treated as a notice, not a list |
| audit R6: `soup base (contains celery, mushroom)` dropped "soup base" | the parser keeps the item's name; the 4 new terms and 2 dishes this produced were labelled and reviewed |
| audit R7: vegetarian and vegan values taken from a notice text | dropped unless the dish's reviewer gave a verdict |
| audit R8: the documentation of the halal rule | corrected |
| disagreements P2: "Panini Station (Branner)" lost most of its items | a list without commas now fails a check (`run_on`) |
| disagreements P4: a reviewer's recorded meat turned a label to `false` although its verdict was "cannot tell" | the value is now `__ZMD` |
| disagreements P5: a vegetarian row could have FISH among its allergens | conflicting cells now become `__ZMD`, and the report checks for them |

Not changed: one published term still gets one name, so about 25 names hold two ingredients
(P3); and the parts of `vegetable oil (corn, canola)` are named `corn` and `canola` (P6).

The sample has not been judged again after these changes, so there is no error rate for the
file as it now stands. `just data-dishes-report` shows its current agreement with the published
labels and runs the checks that must hold.

## Open question for Zane

`inferred_root` counts products made from roots (potato starch, tapioca starch, beet sugar,
carrot fiber), because the labellers' instructions say so. Whether refined products should count
for a Jain reader is a judgement about the diet, not about the data. If they should not, the
`root` column of `term_facts.v1.csv` is where to change it.
