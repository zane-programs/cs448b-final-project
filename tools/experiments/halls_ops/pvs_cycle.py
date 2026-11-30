"""Is the menu published six days ahead "the cycle", and the changes near the day local edits?

For each service whose six-days-ahead menu differs from the served one (collector and NeilMin,
dates with a full six-day window), compares:
    J(plan at lead 6, menu served 35 days earlier at the same hall and meal)
        against J(served menu, menu served 35 days earlier)
    share of the plan's dishes found at the other halls that day
        against the same share for the served menu
35 days is the rotation length found by the cycle experiments for AY25-26.

    uv run tools/experiments/halls_ops/pvs_cycle.py      (after planned_vs_served.py)

Writes _pvs_cycle.csv in data/build/experiments/halls_ops/.

Ported from analysis/halls_ops/pvs_cycle.py (old table). Changes: the served menus are v1's
(the `menu` view, default scope), keyed by v1's dish_key; the collector is named `collector`.
"""
import numpy as np
import pandas as pd

from common import HALLS, jaccard, menu, output, wide_display

wide_display()
compared = pd.read_parquet(output("_lead_compare.parquet"))
lead_six = compared[compared.full_window & compared.present_then & compared.present_final
                    & compared.source.isin(["collector", "neilmin"]) & (compared.lead == 6)]
frame = menu(columns="date, hall, meal, dish_key, position")
frame["day"] = frame.dt.dt.strftime("%Y-%m-%d")
served = frame.groupby(["day", "hall", "meal"]).dish_key.agg(frozenset)

rows = []
for r in lead_six.itertuples():
    final = served.get((r.date, r.hall, r.meal))
    if final is None:  # not in v1's default scope (or not kept): nothing to compare with
        continue
    # The plan is the served menu with the late additions taken out and the removed dishes put back.
    plan = (final - set(filter(None, r.added.split("|")))) | set(filter(None, r.removed.split("|")))
    five_weeks_before = (pd.Timestamp(r.date) - pd.Timedelta(days=35)).strftime("%Y-%m-%d")
    earlier = served.get((five_weeks_before, r.hall, r.meal))
    others = [served.get((r.date, hall, r.meal)) for hall in HALLS if hall != r.hall]
    others = frozenset().union(*[o for o in others if o])
    rows.append({
        "source": r.source, "date": r.date, "hall": r.hall, "meal": r.meal, "changed": not r.identical,
        "J_plan_prev35": jaccard(plan, earlier) if earlier else np.nan,
        "J_final_prev35": jaccard(final, earlier) if earlier else np.nan,
        "share_plan_in_others": len(plan & others) / len(plan) if others else np.nan,
        "share_final_in_others": len(final & others) / len(final) if others else np.nan,
    })
result = pd.DataFrame(rows)
measures = ["J_plan_prev35", "J_final_prev35", "share_plan_in_others", "share_final_in_others"]
changed = result[result.changed]
print("Changed services only (lead 6 != final): n =", len(changed),
      "| with a menu 35 days earlier:", changed.J_plan_prev35.notna().sum())
print(changed[measures].mean().round(3))
print("\nBy hall:")
print(changed.groupby("hall")[measures].mean().round(3))
print("share of changed services where the plan matches 35 days earlier better than the final:",
      round((changed.J_plan_prev35 > changed.J_final_prev35).mean(), 3),
      "worse:", round((changed.J_plan_prev35 < changed.J_final_prev35).mean(), 3))
result.to_csv(output("_pvs_cycle.csv"), index=False)

# Where did Wilbur's planned Thanksgiving dinner go?
for dish in ["caramelized herb roasted turkey", "jackfruit wellington", "maple glazed yams with marshmallows",
             "grilled ny steak with peppercorn sauce"]:
    seen = frame[(frame.dish_key == dish) & (frame.dt >= "2026-10-01")]
    print(dish, "->", seen[["day", "hall", "meal"]].drop_duplicates().values.tolist())
