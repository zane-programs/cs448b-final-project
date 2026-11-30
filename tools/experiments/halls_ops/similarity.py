"""How alike are the halls' menus on the same day? Same-day pairwise Jaccard on rotating dishes,
how many halls serve each rotating dish ("central kitchen"), how distinctive each hall is, and
which hall is closest to all the others.

Rotating dishes are those that are not always-on (v1's is_always_on: listed on at least half of a
hall's services of that term and meal, where it has at least 20). Halls are compared only within
one kind of source on a date (common.source_group: the official site in AY2026, the official site
earlier, entree.today, Stanfood), so that two sources' naming habits do not count as difference.

    uv run tools/experiments/halls_ops/similarity.py

Writes, in data/build/experiments/halls_ops/:
    _pairwise_daily.parquet                  one row per source group x date x meal x pair of halls
    hall_similarity_matrix_all_periods.csv   mean Jaccard per period, meal and pair (chart_tables.py filters it)
    chart_data/hall_distinctiveness.csv

Ported from analysis/halls_ops/similarity.py (old table). Changes of method: "staple" is v1's
is_always_on (was: in at least half of the hall-meal's services in the same academic year and
quarter, with no minimum number of services); the quarter is v1's `term`; source groups come from
source_tier; services are those in v1's default scope.
"""
import itertools

import numpy as np
import pandas as pd

from common import SHORT, chart_output, jaccard, menu, output, source_group, wide_display

wide_display()
frame = menu(columns="date, hall, meal, dish_key, source_tier, term, is_always_on")
frame["group"] = source_group(frame.source_tier, frame.ay)
rotating = frame[~frame.is_always_on]

# ---------- pairwise Jaccard per date and meal, within one source group
sets = rotating.groupby(["group", "ay", "dt", "meal", "hall"]).dish_key.agg(frozenset)
rows = []
for (group, ay, date, meal), halls in sets.groupby(level=[0, 1, 2, 3]):
    by_hall = {key[-1]: dishes for key, dishes in halls.items()}
    for a, b in itertools.combinations(sorted(by_hall), 2):
        rows.append((group, ay, date, meal, a, b, jaccard(by_hall[a], by_hall[b]), len(by_hall[a] & by_hall[b])))
pairs = pd.DataFrame(rows, columns=["group", "ay", "date", "meal", "hall_a", "hall_b", "jaccard", "n_shared"])
pairs.to_parquet(output("_pairwise_daily.parquet"), index=False)

per_period = pairs.groupby(["group", "ay", "meal", "hall_a", "hall_b"]).agg(
    jaccard=("jaccard", "mean"), n_days=("date", "nunique"), mean_shared=("n_shared", "mean")).reset_index()


def period(row) -> str | None:
    """The periods the matrix is drawn for: the official site's fall 2026, and each Stanfood year."""
    if row.group == "official_ay2026":
        return "Fall 2026 (official)"
    if row.group == "stanfood":
        return f"AY{str(row.ay)[2:]}-{str(row.ay + 1)[2:]} (Stanfood)"
    return None


per_period["period"] = per_period.apply(period, axis=1)
matrix = per_period[per_period.period.notna() & (per_period.n_days >= 10)].copy()
mirrored = matrix.rename(columns={"hall_a": "hall_b", "hall_b": "hall_a"})
symmetric = pd.concat([matrix, mirrored])[["period", "meal", "hall_a", "hall_b", "jaccard", "n_days", "mean_shared"]]
symmetric["jaccard"] = symmetric.jaccard.round(3)
symmetric["mean_shared"] = symmetric.mean_shared.round(2)
symmetric.sort_values(["period", "meal", "hall_a", "hall_b"]).to_csv(output("hall_similarity_matrix_all_periods.csv"), index=False)

for name in sorted(matrix.period.unique()):
    for meal in ["Breakfast", "Lunch", "Dinner"]:
        cells = matrix[(matrix.period == name) & (matrix.meal == meal)]
        if cells.empty:
            continue
        table = pd.concat([cells, cells.rename(columns={"hall_a": "hall_b", "hall_b": "hall_a"})]) \
            .pivot(index="hall_a", columns="hall_b", values="jaccard")
        table.index = [SHORT[h] for h in table.index]
        table.columns = [SHORT[h] for h in table.columns]
        print(f"\n=== {name} {meal}  (mean pair J={cells.jaccard.mean():.3f})")
        print(table.round(2).to_string())

print("\nMean pairwise Jaccard by source group, academic year and meal (all pairs, daily mean):")
print(pairs.groupby(["group", "ay", "meal"]).agg(J=("jaccard", "mean"), n=("jaccard", "size"),
                                                 days=("date", "nunique")).round(3))
# The six residential halls open in every period, so that a change of the hall mix cannot move the mean.
CORE = ["Arrillaga", "Florence Moore", "Lakeside", "Ricker", "Stern", "Wilbur"]
core = pairs[pairs.hall_a.isin(CORE) & pairs.hall_b.isin(CORE)]
core = core.merge(frame[["dt", "term"]].drop_duplicates().rename(columns={"dt": "date"}), on="date")
print("\nCore-6 halls, mean pairwise Jaccard by source group, term and meal:")
print(core.groupby(["group", "term", "meal"]).agg(J=("jaccard", "mean"), days=("date", "nunique")).round(3).unstack("meal"))

# ---------- central kitchen: on each date and meal, how many of the open halls serve each rotating dish
spread = rotating.groupby(["group", "ay", "dt", "meal", "dish_key"]).hall.nunique().rename("n_halls").reset_index()
open_halls = rotating.groupby(["group", "dt", "meal"]).hall.nunique().rename("n_open").reset_index()
spread = spread.merge(open_halls, on=["group", "dt", "meal"])
spread = spread[spread.n_open >= 4]
spread["bucket"] = np.where(spread.n_halls == 1, "1 hall",
                            np.where(spread.n_halls == spread.n_open, "all open",
                                     np.where(spread.n_halls / spread.n_open >= 0.5, "half+", "2..<half")))
print("\nDistinct rotating dishes per date and meal, by how many halls serve them (dates with >= 4 halls open):")
print(pd.crosstab([spread.group, spread.meal], spread.bucket, normalize="index").round(3))

# ---------- distinctiveness: of a hall's rotating dish-services, the share unique that day, the share
# never served elsewhere (within the source group), and the share served by most open halls
listed = rotating.merge(spread[["group", "dt", "meal", "dish_key", "n_halls", "n_open"]], on=["group", "dt", "meal", "dish_key"])
listed["unique_today"] = listed.n_halls == 1
listed["in_majority"] = listed.n_halls / listed.n_open > 0.5
halls_ever = rotating.groupby(["group", "dish_key"]).hall.nunique().rename("n_halls_ever").reset_index()
listed = listed.merge(halls_ever, on=["group", "dish_key"])
listed["unique_ever"] = listed.n_halls_ever == 1
distinct = listed.groupby(["group", "hall", "meal"]).agg(
    n=("dish_key", "size"), unique_today=("unique_today", "mean"), unique_ever=("unique_ever", "mean"),
    in_majority=("in_majority", "mean")).round(3)
print("\nDistinctiveness (shares of a hall's rotating dish-services; rows with n >= 200):")
print(distinct[distinct.n >= 200].to_string())
distinct.reset_index().to_csv(chart_output("hall_distinctiveness.csv"), index=False)

# ---------- the "template" hall: the hall with the highest mean Jaccard to the others on a date and meal
both_ways = pd.concat([pairs, pairs.rename(columns={"hall_a": "hall_b", "hall_b": "hall_a"})])
to_others = both_ways.groupby(["group", "date", "meal", "hall_a"]).jaccard.mean().reset_index().dropna(subset=["jaccard"])
closest = to_others.loc[to_others.groupby(["group", "date", "meal"]).jaccard.idxmax()]
print("\nMedoid hall (highest mean J to the others on that date and meal), share of date-meals:")
print(pd.crosstab([closest.group, closest.meal], closest.hall_a, normalize="index").round(2))
print("\nMean J to all others, by hall:")
print(to_others.groupby(["group", "meal", "hall_a"]).jaccard.mean().unstack("hall_a").round(3))
