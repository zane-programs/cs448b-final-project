"""Robustness checks for hall similarity and signature dishes:
  1. Did Stanfood list identical full menus at several halls (a sign of copying, not of the kitchens)?
  2. Branner's similarity to Arrillaga and to all others, month by month; Branner's common dishes.
  3. Share of dishes with no top allergen, by hall (Branner is the allergen-friendly hall).
  4. On the same dates (2026-09-15 to 11-01), does Stanfood give the same pairwise Jaccard as the
     official site (neilmin)?

    uv run tools/experiments/halls_ops/similarity_checks.py      (after similarity.py)

Writes nothing.

Ported from analysis/halls_ops/similarity_checks.py (old table). Changes of method:
  - Check 3 counts only dishes whose source has an allergen field (v1: allergens is NULL when the
    source has none); the old script counted a missing field as "no allergen".
  - Check 4 reads v1's source_rows (the old all_source_rows). A row counts when its service is not
    `unscheduled` in v1's schedule, its name is not a placeholder, and it was captured on or after
    its day. Its "staple" rule is the script's own (listed in half of that source's services of
    the hall, meal and term, common.listed_in_half), because is_always_on describes only the kept
    source of each service, not Stanfood where neilmin won.
"""
import itertools

import pandas as pd

from common import connect, jaccard, listed_in_half, menu, output, wide_display

wide_display()
pairs = pd.read_parquet(output("_pairwise_daily.parquet"))
pairs["month"] = pairs.date.dt.strftime("%Y-%m")
frame = menu(columns="date, hall, meal, dish_key, dish_name, source, source_tier, allergens")
frame["month"] = frame.dt.dt.strftime("%Y-%m")

# 1. Stanfood: on each date and meal, the largest group of halls with exactly the same full menu.
stanfood = frame[frame.source == "stanfood"]
full_menus = stanfood.groupby(["month", "dt", "meal", "hall"]).dish_key.agg(frozenset).reset_index()
largest_identical = full_menus.groupby(["month", "dt", "meal"]).dish_key.agg(lambda menus: menus.value_counts().max())
print("Stanfood: mean over date-meals of the largest group of halls with IDENTICAL full menus, by month:")
print(largest_identical.groupby("month").mean().round(2).to_string())


# 2. Branner against Arrillaga and against every other hall, by month.
def pair_by_month(a: str, b: str) -> pd.DataFrame:
    pair = pairs[((pairs.hall_a == a) & (pairs.hall_b == b)) | ((pairs.hall_a == b) & (pairs.hall_b == a))]
    return pair.groupby(["group", "month", "meal"]).jaccard.mean().unstack("meal").round(2)


print("\nBranner-Arrillaga J by month:")
print(pair_by_month("Arrillaga", "Branner").to_string())
branner = pairs[(pairs.hall_a == "Branner") | (pairs.hall_b == "Branner")]
print("\nBranner mean J to all other halls by month (Dinner):")
print(branner[branner.meal == "Dinner"].groupby(["group", "month"]).jaccard.mean().round(3).to_string())
official_fall = frame[(frame.source_tier == 1) & (frame.dt >= "2026-09-15")]
branner_now = official_fall[(official_fall.hall == "Branner") & (official_fall.meal == "Dinner")]
print("\nBranner fall 2026 dinner, most common dishes:", branner_now.dish_name.value_counts().head(25).to_dict())
branner_then = frame[(frame.hall == "Branner") & frame.dt.between("2024-09-15", "2025-06-15") & (frame.meal == "Dinner")]
print("\nBranner AY24-25 dinner, most common dishes:", branner_then.dish_name.value_counts().head(15).to_dict())

# 3. Dishes with no top allergen, by hall (only where the source has an allergen field).
with_field = official_fall[official_fall.allergens.notna()]
with_field = with_field.assign(n_allergens=with_field.allergens.map(len))
print(f"\nFall 2026 official: share of dishes with zero top allergens, by hall "
      f"({len(with_field)} dish-services with an allergen field, {official_fall.allergens.isna().sum()} without):")
print(with_field.groupby("hall").agg(share_no_allergen=("n_allergens", lambda n: (n == 0).mean()),
                                     mean_allergens=("n_allergens", "mean")).round(3))
for ay in [2024, 2025]:
    year = frame[(frame.source == "stanfood") & (frame.ay == ay) & frame.allergens.notna()]
    shares = year.allergens.map(len).eq(0).groupby(year.hall).mean().round(3)
    print(f"Stanfood AY{ay}: share zero-allergen dishes by hall:", shares.to_dict())

# 4. Stanfood against neilmin on the same dates, each source's own rows.
con = connect()
rows = con.execute("""
    SELECT r.source, r.date, r.hall, r.meal, r.dish_key, term(r.date) AS term
    FROM source_rows r JOIN services s USING (date, hall, meal)
    WHERE r.source IN ('stanfood', 'neilmin') AND r.date BETWEEN DATE '2026-09-15' AND DATE '2026-11-01'
      AND s.schedule_status <> 'unscheduled' AND NOT is_placeholder(r.dish_key)
      AND (r.captured_on IS NULL OR r.captured_on >= r.date)""").df()
results = []
for source, source_rows in rows.groupby("source"):
    source_rows = listed_in_half(source_rows.drop_duplicates(["date", "hall", "meal", "dish_key"]))
    source_rows = source_rows[~source_rows.staple]
    sets = source_rows.groupby(["date", "meal", "hall"]).dish_key.agg(frozenset)
    for (date, meal), halls in sets.groupby(level=[0, 1]):
        by_hall = {key[-1]: dishes for key, dishes in halls.items()}
        for a, b in itertools.combinations(sorted(by_hall), 2):
            results.append((source, date, meal, a, b, jaccard(by_hall[a], by_hall[b])))
results = pd.DataFrame(results, columns=["source", "date", "meal", "a", "b", "J"])
side_by_side = results.groupby(["meal", "a", "b", "source"]).J.mean().unstack("source").dropna()
print("\nSame dates (2026-09-15..11-01): pairwise J, Stanfood vs neilmin (official):")
print(side_by_side.groupby("meal").mean().round(3))
print("correlation across pairs:", round(side_by_side.corr().iloc[0, 1], 3))
print(side_by_side.round(2).to_string())
