"""Do the halls share one calendar? Rotating-dish overlap of hall A on day d with hall B on day d + k.

For every pair of halls, lunch and dinner separately, and every offset k from -40 to +40 days: the
mean Jaccard of A's rotating dishes on d and B's on d + k, by academic year (of A's date). If two
halls follow the same calendar, the best offset is 0; a hall that runs one day behind peaks at
k = -1 or +1; a shared cycle of L days also shows at k = +/- L.

Writes cross_hall_lag.csv (pair x meal x AY x offset: mean and number of pairs) and
cross_hall_best.csv (pair x meal x AY: best offset among those with at least 10 pairs, its
Jaccard, the Jaccard at 0 and the median over all offsets). Prints the dinner table for the
academic years 2024-25 to 2026-27.

    uv run tools/experiments/cycle/cross_hall.py

Ported from analysis/cycle/cross_hall.py (old table).
"""
import numpy as np
import pandas as pd

from common import OUT, academic_year, ay_label, jaccard, load, rotating_services

OFFSETS = range(-40, 41)
MIN_PAIRS = 10

rotating = rotating_services(load())
halls = sorted({hall for hall, _ in rotating})

rows = []
for meal in ("Lunch", "Dinner"):
    for i, hall_a in enumerate(halls):
        for hall_b in halls[i + 1:]:
            menus_a = rotating.get((hall_a, meal), {})
            menus_b = rotating.get((hall_b, meal), {})
            for date, dishes_a in menus_a.items():
                year = academic_year(date)
                for offset in OFFSETS:
                    dishes_b = menus_b.get(date + pd.Timedelta(days=offset))
                    if dishes_b is not None:
                        rows.append((hall_a, hall_b, meal, year, offset, jaccard(dishes_a, dishes_b)))
pairs = pd.DataFrame(rows, columns=["hall_a", "hall_b", "meal", "ay", "offset", "jaccard"])

by_offset = pairs.groupby(["hall_a", "hall_b", "meal", "ay", "offset"])["jaccard"].agg(["mean", "size"]).reset_index()
by_offset.to_csv(OUT / "cross_hall_lag.csv", index=False)

best_rows = []
enough = by_offset[by_offset["size"] >= MIN_PAIRS]
for (hall_a, hall_b, meal, year), group in enough.groupby(["hall_a", "hall_b", "meal", "ay"]):
    mean_by_offset = group.set_index("offset")["mean"]
    best_rows.append(dict(hall_a=hall_a, hall_b=hall_b, meal=meal, ay=year,
                          best_offset=mean_by_offset.idxmax(), jaccard_best=round(mean_by_offset.max(), 3),
                          jaccard_0=round(mean_by_offset.get(0, np.nan), 3),
                          jaccard_median=round(mean_by_offset.median(), 3)))
best = pd.DataFrame(best_rows)
best.to_csv(OUT / "cross_hall_best.csv", index=False)

for year in (2024, 2025, 2026):
    print("==", ay_label(year))
    dinner = best[(best["ay"] == year) & (best["meal"] == "Dinner")]
    print(dinner.sort_values("jaccard_best", ascending=False).to_string(index=False))
