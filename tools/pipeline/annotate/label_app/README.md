# Review app

One item at a time, keyboard first. For `ingredients` and `dishes` a model (Sonnet now, Haiku later) has already proposed a label: you agree with one key or correct it. For `conflicts` you rule from scratch. Every label is written to the output CSV the moment you make it; restarting resumes at the first unreviewed item. Python standard library only; serves on 127.0.0.1.

**A reviewed label is a model's label checked by a person who could see it. That is weaker evidence than a label made blind.** Items with no proposal are labelled from scratch (verdict `labelled`).

| Shortcut | What it runs |
|---|---|
| `just label-ingredients` | `uv run tools/pipeline/annotate/label_app/server.py ingredients` |
| `just label-dishes` | `uv run tools/pipeline/annotate/label_app/server.py dishes` |
| `just label-conflicts` | `uv run tools/pipeline/annotate/label_app/server.py conflicts` |
| `just label-demo dishes` | the same on made-up items and proposals from `fixtures/`, writing to `data/build/label-demo/` |

Options: `[--in PATH] [--out PATH] [--proposed PATH] [--earlier PATH] [--annotator NAME] [--port 8765] [--no-open]`. Paths outside the repo are refused. Try it with `just label-demo ingredients` (or `dishes`, `conflicts`).

## Keys
- Agree: `A` or `Enter` (ingredients and dishes). Saves the proposal as the final label and advances.
- Correct, ingredients: letters toggle `B` beef `P` pork `R` other red meat `M` meat unspecified `C` poultry `F` fish `S` shellfish `D` dairy `E` egg `H` honey `O` other animal (toggles start from the proposal); `Shift`+letter = may contain; `Enter` saves | `Space` nothing animal | `X` not an ingredient | `U` unsure.
- Correct, dishes: `1` vegan, `2` vegetarian not vegan, `3` vegetarian vegan unclear, `4` not vegetarian, `5` cannot tell, `6` varies; category letters first record what it contains.
- All: `N` why (optional reason; Enter returns) | `Z`/Backspace/left arrow back | right arrow next | `T` table (filter by agree / corrected; click a row to reopen) | `?` legend. Buttons mirror every key.
- conflicts: `V`/`G` vegetarian or vegan when the conflict code does not say | `1` yes `2` no `3` varies `4` unknown | `0` skip (writes nothing).

The verdict is worked out for you: final label equals the proposal means `agree`, otherwise `corrected`.

## Files
- Proposals (read only, never written): `data/annotations/diet/gold/ingredient_gold.v1.sonnet.csv`, `dish_gold.v1.sonnet.csv`. Either the gold format (justification in `note`, proposer in `annotator`) or the pipeline table (`justification`, `method`); columns are read by name, extras ignored. A missing file or row means no proposal.
- Your earlier hand labels (read only, shown as "Your earlier label"): `ingredient_gold.v1.csv`, `dish_gold.v1.csv`, rows whose annotator is not a model.
- ingredients out `data/annotations/diet/gold/ingredient_review.v1.csv`: `term,verdict,is_ingredient,contains,may_contain,unsure,proposed_by,proposed_is_ingredient,proposed_contains,proposed_may_contain,reviewer,date,stratum,reason`
- dishes out `data/annotations/diet/gold/dish_review.v1.csv`: `dish_key,verdict,vegetarian,vegan,contains,proposed_by,proposed_vegetarian,proposed_vegan,proposed_contains,reviewer,date,stratum,reason`
- `verdict` is `agree`, `corrected` or `labelled`. The label columns are always the final label. One row per item; re-reviewing replaces it. Categories are `;`-joined from `beef,pork,other_red_meat,meat_unspecified,poultry,fish,shellfish,dairy,egg,honey,other_animal`; vegetarian/vegan are `yes,no,cannot_tell,varies`.
- conflicts out (append): `data/annotations/diet/owner_decisions.csv` with `dish_key,variable,value,decided_by,date,note`.
- `stratum` is copied to the output but never shown.
