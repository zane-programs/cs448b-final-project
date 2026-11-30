"""Did the sourcing claims vanish from Arrillaga's ingredient strings on 2022-09-14?

Within one source (entree.today, Arrillaga only): the weekly share of in-scope rows whose string
carries "ABF", "grass fed", "cage free", "humanely raised", "organic", "(halal)" or "wild caught".
Then a robustness check: for dishes listed with a claim before the cut-over and again after it,
is the later string the earlier one with only the claim words deleted?

    uv run tools/experiments/ingredients/claims_cutover.py

Writes data/build/experiments/ingredients/chart_data/sourcing_claims_timeline.csv and
data/build/experiments/ingredients/claims_cutover_pairs.csv.

Ported from analysis/ingredients/claims_cutover.py (old table). The claim regexes and the
cut-over date are the script's own and are kept. The weekly shares use in-scope rows
(`in_default_scope`); the old filter was service_validity == 'ok', which dropped Arrillaga lunch
and dinner from 2022-10 to 2023-04 (no hours on file). The before/after pairs use every
non-placeholder row, as before.
"""
import re

import pandas as pd

from experiments.ingredients.common import CHART_DATA, OUT, menu, show_all

show_all()
CLAIM_WORDS = r"\babf\b|grass[- ]?fed|cage[- ]?free|humanely raised|\borganic\b|wild[- ]caught|wild alaskan"
ANY_CLAIM = CLAIM_WORDS + r"|\(halal\)"
CLAIMS = [("abf", r"\babf\b"), ("grass_fed", r"grass[- ]?fed"), ("cage_free", r"cage[- ]?free"),
          ("humanely_raised", r"humanely raised"), ("organic", r"\borganic\b"), ("halal_in_text", r"\bhalal\b"),
          ("wild_caught", r"wild[- ]caught|wild alaskan")]
COLUMNS = [name for name, _ in CLAIMS] + ["any_claim"]
CUTOVER = pd.Timestamp("2022-09-14")

rows = menu("source = 'entree_today' AND ingredients IS NOT NULL AND NOT is_placeholder",
            "date, hall, meal, dish_key, dish_name, ingredients, in_default_scope")
rows["lower"] = rows.ingredients.str.lower()
for name, pattern in CLAIMS:
    rows[name] = rows.lower.str.contains(pattern)
rows["any_claim"] = rows.lower.str.contains(ANY_CLAIM)
rows["week"] = rows.dt.dt.to_period("W-SUN").dt.start_time.dt.date.astype(str)
before, after = rows.dt < CUTOVER, rows.dt >= CUTOVER

# ---- weekly share, in-scope rows ------------------------------------------------------------------
in_scope = rows[rows.in_default_scope]
weekly = in_scope.groupby("week")[COLUMNS].mean().round(4)
weekly["rows"] = in_scope.groupby("week").size()
weekly["claim_dishes"] = in_scope[in_scope.any_claim].groupby("week").dish_key.nunique()
weekly = weekly.fillna(0).reset_index()
weekly.to_csv(CHART_DATA / "sourcing_claims_timeline.csv", index=False)

# ---- the same dish just before and just after the cut-over ---------------------------------------
last_before = rows[before & rows.any_claim].sort_values("date").groupby("dish_key").tail(1).set_index("dish_key")
first_after = rows[after].sort_values("date").groupby("dish_key").head(1).set_index("dish_key")
both = last_before.index.intersection(first_after.index)


def without_claims(text: str) -> str:
    """The string with every claim word removed, for comparing before with after."""
    stripped = re.sub(r"\(\s*halal\s*\)|" + CLAIM_WORDS, "", text.lower())
    return re.sub(r"\s+", " ", stripped).replace(" ,", ",").strip(" ,")


pairs = pd.DataFrame([dict(dish_key=key, dish=last_before.loc[key, "dish_name"],
                           last_before=last_before.loc[key, "date"], first_after=first_after.loc[key, "date"],
                           before=last_before.loc[key, "ingredients"], after=first_after.loc[key, "ingredients"],
                           after_has_claim=bool(re.search(ANY_CLAIM, first_after.loc[key, "lower"])),
                           only_claims_removed=(without_claims(last_before.loc[key, "ingredients"])
                                                == without_claims(first_after.loc[key, "ingredients"])))
                      for key in both])
pairs.to_csv(OUT / "claims_cutover_pairs.csv", index=False)

in_scope_before = in_scope.dt < CUTOVER
print("dishes with a claim before the cut-over:", rows[before & rows.any_claim].dish_key.nunique(),
      "| listed again after:", len(pairs), "| claim kept:", int(pairs.after_has_claim.sum()),
      "| identical except the claim words:", int(pairs.only_claims_removed.sum()))
print("in-scope rows with a claim, before:", int(in_scope[in_scope_before].any_claim.sum()), "of",
      int(in_scope_before.sum()), f"({in_scope[in_scope_before].any_claim.mean():.1%})",
      "| after:", int(in_scope[~in_scope_before].any_claim.sum()), "of", int((~in_scope_before).sum()),
      f"({in_scope[~in_scope_before].any_claim.mean():.1%})")
print("distinct dishes per claim before the cut-over:", {c: int(rows[before & rows[c]].dish_key.nunique()) for c in COLUMNS})
print("distinct dishes per claim after the cut-over: ", {c: int(rows[after & rows[c]].dish_key.nunique()) for c in COLUMNS})
print("\n## Pairs that changed more than the claim words")
print(pairs[~pairs.only_claims_removed][["dish", "before", "after"]].head(8).to_string())
print("\n## Claims still in strings after the cut-over")
print(rows[after & rows.any_claim].drop_duplicates("dish_key")[["date", "dish_name", "ingredients"]].to_string()[:3000])
