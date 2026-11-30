"""How much of a service's rotating menu was also served L days earlier, for every lag L from 1 to 70?

A fixed menu cycle shows up as a peak at its length (and at multiples of it). Computed per hall,
meal and academic year, and separately for four groups of services, so that a peak can be checked
within one kind of source:
  all                         every service in scope
  official                    services from the official site or entree.today (source_tier <= 2)
  stanfood                    services taken from Stanfood
  stanfood_seen_in_official   Stanfood rows whose dish name also appears in an official source

Both services of a pair must be in the same group. "Overlap" is the share of the later service's
rotating dishes that are also in the earlier one; the Jaccard index is also kept.

Writes lag_profile_detail.csv (hall x meal x AY x lag) and lag_profile_pooled.csv (all halls).

    uv run tools/experiments/cycle/lag_profile.py

Ported from analysis/cycle/lag_profile.py (old table). Change of method: the old fourth group,
stanfood_matched, kept Stanfood rows whose dish the old pipeline found somewhere in official data
(its per-row `official_match`). v1 has no per-row match; the nearest column is the per-dish
`seen_in_official`, so the group is now "Stanfood rows of dishes ever seen in an official source".
"""
import pandas as pd

from common import OUT, academic_year, ay_label, jaccard, load, overlap_share, rotating_services

LAGS = range(1, 71)

menu = load()
groups = {
    "all": menu,
    "official": menu[menu["is_official"]],
    "stanfood": menu[menu["source"] == "stanfood"],
    "stanfood_seen_in_official": menu[(menu["source"] == "stanfood") & menu["seen_in_official"]],
}

rows = []
for group_name, subset in groups.items():
    rotating = rotating_services(subset)
    for (hall, meal), by_date in rotating.items():
        for date, dishes in by_date.items():
            for lag in LAGS:
                earlier = by_date.get(date - pd.Timedelta(days=lag))
                if earlier is None:
                    continue
                rows.append((group_name, hall, meal, academic_year(date), lag,
                             overlap_share(dishes, earlier), jaccard(dishes, earlier)))
pairs = pd.DataFrame(rows, columns=["group", "hall", "meal", "ay", "lag", "overlap", "jaccard"])

detail = (pairs.groupby(["group", "hall", "meal", "ay", "lag"])
          .agg(overlap=("overlap", "mean"), jaccard=("jaccard", "mean"), n_pairs=("overlap", "size"))
          .reset_index())
detail.to_csv(OUT / "lag_profile_detail.csv", index=False)
pooled = (pairs.groupby(["group", "ay", "lag"])
          .agg(overlap=("overlap", "mean"), jaccard=("jaccard", "mean"), n_pairs=("overlap", "size"))
          .reset_index())
pooled.to_csv(OUT / "lag_profile_pooled.csv", index=False)

# Per group and academic year: the four lags with the highest overlap, then the overlap at the
# multiples of a week that matter (7 = weekly, 21 / 28 / 35 = the cycle lengths seen so far).
for group_name in groups:
    print("==", group_name)
    for year, by_lag in pooled[pooled["group"] == group_name].groupby("ay"):
        by_lag = by_lag.set_index("lag")
        top = by_lag["overlap"].nlargest(4)
        at = {lag: by_lag["overlap"].get(lag, float("nan")) for lag in (7, 14, 21, 28, 35, 42)}
        print(ay_label(year), "pairs at lag 7:", by_lag["n_pairs"].get(7),
              "| top:", ", ".join(f"{lag}:{value:.2f}" for lag, value in top.items()),
              "| " + " ".join(f"{lag}:{value:.2f}" for lag, value in at.items()))
