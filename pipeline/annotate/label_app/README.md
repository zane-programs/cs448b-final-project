# Label app

One item at a time, keyboard first. Every label is appended to the output CSV the moment you make it; restarting resumes at the first unlabelled item. Python standard library only; serves on 127.0.0.1.

| Shortcut | What it runs |
|---|---|
| `just label-ingredients` | `uv run pipeline/annotate/label_app/server.py ingredients` |
| `just label-dishes` | `uv run pipeline/annotate/label_app/server.py dishes` |
| `just label-conflicts` | `uv run pipeline/annotate/label_app/server.py conflicts` |
| `just label-demo dishes` | the same on made-up items from `fixtures/`, writing to `build/label-demo/` |

Options, after the shortcut or the raw command: `[--in PATH] [--out PATH] [--annotator NAME] [--port 8765] [--no-open]`.

To try it before real data exists, use `just label-demo ingredients` (or `dishes`, `conflicts`). By hand: point `--in` at a file in `fixtures/` (`ingredients_sample.jsonl`, `dishes_sample.jsonl`, `conflicts_sample.csv`) and `--out` at a scratch file inside the repo, e.g. `build/try.csv`. Paths outside the repo are refused.

## Keys
- All tasks: `Z`/Backspace back one (redo) | `N` note (Enter returns) | `T` table of labelled items (click a row to reopen; filter by label) | `?` legend. Buttons mirror every key.
- ingredients: `Space` nothing animal | letters toggle `B` beef `P` pork `R` other red meat `M` meat unspecified `C` poultry `F` fish `S` shellfish `D` dairy `E` egg `H` honey `O` other animal; `Shift`+letter = may contain; `Enter` saves (needs at least one toggle) | `X` not an ingredient | `U` unsure (keeps toggles).
- dishes: `1` vegan, `2` vegetarian not vegan, `3` vegetarian vegan unclear, `4` not vegetarian, `5` cannot tell, `6` varies; press category letters first to record what it contains.
- conflicts: `V`/`G` choose vegetarian/vegan when the conflict code does not say | `1` yes `2` no `3` varies `4` unknown | `0` skip (writes nothing; it comes back on the next run).

## Files
- ingredients out: `term,is_ingredient,contains,may_contain,unsure,annotator,date,stratum,note`; categories `;`-joined from `beef,pork,other_red_meat,meat_unspecified,poultry,fish,shellfish,dairy,egg,honey,other_animal`; booleans `true`/`false`.
- dishes out: `dish_key,vegetarian,vegan,contains,annotator,date,stratum,note`; vegetarian/vegan in `yes,no,cannot_tell,varies`.
- conflicts out (append): `dish_key,variable,value,decided_by,date,note`; done when a row with that `dish_key` and `variable` exists.
- Input `stratum` is copied to the output but never shown.
