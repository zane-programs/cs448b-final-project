"""Summary of cycle_lineage.csv: when the cycle changed, did the new cycle's days keep their old slots?

For each pair of regimes: the share of new-cycle days whose best match in the old cycle is the
same cycle day (offset 0) or one week later (offset +7), and the mean best-match Jaccard. Chance
for the same slot is 1 / (old cycle length).

Run cycle_lineage.py first.

    uv run tools/experiments/cycle/lineage_summary.py

Ported from analysis/cycle/lineage_summary.py (old table).
"""
import pandas as pd

from common import OUT

lineage = pd.read_csv(OUT / "cycle_lineage.csv")
OLD_CYCLE_LENGTH = {"21d AY23-24 fall": 21, "28d AY23-24 spring": 28, "28d AY24-25 fall": 28, "35d AY25-26 fall": 35}
lineage["old_L"] = lineage["old"].map(OLD_CYCLE_LENGTH)
lineage["offset"] = (lineage["best_old_cycle_day"] - lineage["new_cycle_day"]) % lineage["old_L"]

summary = lineage.groupby(["old", "new"]).apply(lambda group: pd.Series({
    "days": len(group),
    "same_slot": (group["offset"] == 0).mean(),
    "slot_plus_7": (group["offset"] == 7).mean(),
    "mean_best_jaccard": group["jaccard"].mean(),
    "chance": 1 / group["old_L"].iloc[0],
}), include_groups=False)
print(summary.round(2))
