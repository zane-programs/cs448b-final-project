# Reference labels for checking the diet annotations

These files are the check set for the automated diet labels (`agents/data-pipeline.md` §6.10): a
sample of 150 ingredient terms and 60 dishes with no published ingredient list, drawn with a fixed
seed by `pipeline/annotate/draw_early_samples.py`. More dish strata are added by the diet lane.

> **Reminder for Zane (left 2026-11-10 at your request):** go back through these labels yourself
> when you have the time, with `just label-ingredients` and `just label-dishes`. Until then the
> reference set is Sonnet's, provisionally accepted. The 11 terms where your hand label and
> Sonnet's differ are in `ingredient_gold.v1.disagreements.csv`; start there.

## Who labelled what, and how much weight it carries

| File | Labelled by | How | Status |
|---|---|---|---|
| `ingredient_gold.v1.sonnet.csv`, `dish_gold.v1.sonnet.csv` | Claude Sonnet (`llm:claude-sonnet-5-5`), one justification per label | Blind to every other label; batches and raw output in `runs/sonnet.v1/` | **The provisional reference set.** The owner accepted these wholesale on 2026-11-10 without item-by-item review. Agreement with them is agreement between two models, not a measured accuracy. |
| `ingredient_gold.v1.csv`, rows with `annotator` = `zanestjohn` (52 terms) | The owner, by hand | Blind: no model output or published tag was shown | The strongest evidence here. 20 of the 52 are flagged `unsure`. |
| `ingredient_gold.v1.csv` (other rows), `dish_gold.v1.csv` | Sonnet rows copied in by `gold_by_model.py merge`, so each file covers every sampled item | Same labels as the `.sonnet.csv` files | Same status as the provisional reference set. |
| `ingredient_gold.v1.disagreements.csv` | — | The 11 terms where the owner's hand label and Sonnet's differ | For the owner to rule on. |
| `old_gold_267.csv` | An agent, for the old pipeline (its `pipeline/diet_gold.csv`; labels and rationale copied, ingredient text left out) | Not blind to the old classifier; four of its disagreements tuned the old lexicon | A regression check only (`diet_checks.py` §1): no gold "no" should become "yes". Not an accuracy figure. |
| `ingredient_review.v1.csv`, `dish_review.v1.csv` (created by the review app, `just label-ingredients` / `just label-dishes`) | The owner, reviewing Sonnet's proposal | Not blind: the proposal is on screen | A row here upgrades that item from "provisionally accepted" to "checked by a person who could see the model's label", which is still weaker than a blind label. Absent until the owner reviews. |

Every row names its labeller in `annotator` (or `reviewer`), so any report can say exactly which
labels it was checked against. Nothing in this folder is shown to the model passes that label the
full data: a check set that the labeller has seen checks nothing.

`*_sample.v1.jsonl` are the sampled items themselves (the `stratum` field is hidden from every
labeller).
