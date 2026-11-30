"""Declared versus "shared equipment" (trace) allergens, by hall; a closer look at Branner.

Official fall 2026 rows outside the Thanksgiving break, stations, staples and placeholders left
out. Per hall: the share of rows declaring any top-9 allergen, any trace allergen, all nine as
trace, and the shares free of the top 9 (with and without trace warnings). Then: does a trace list
mean "everything not declared"? Branner's declared codes and its rows that declare any; and per
hall, the lunches and dinners with at least two top-9-free entrees.

    uv run tools/experiments/diet/04_trace_by_hall.py

Writes data/build/experiments/diet/allergens_by_hall.csv.

Ported from analysis/diet/04_trace_by_hall.py (old table). Allergen codes are lists on the v1
tables. The per-meal counts were read from 02_choice.py's CSV; they are now rebuilt with
common.service_counts().
"""
import pandas as pd

from experiments.diet.common import TOP9, codes_text, official_2026_rows, out_dir, service_counts

pd.set_option("display.width", 250)

all_rows = official_2026_rows()
rows = all_rows[~all_rows["is_placeholder"] & ~all_rows["role"].isin(["station", "staple"]) & ~all_rows["in_break"]].copy()
trace_columns = ["trace_" + code.lower() for code in TOP9]
declared_columns = ["has_" + code.lower() for code in TOP9]
rows["any_declared"] = ~rows["top9_free"]
rows["any_trace"] = rows[trace_columns].any(axis=1)
rows["n_trace"] = rows[trace_columns].sum(axis=1)
rows["trace_all9"] = rows["n_trace"] == 9

by_hall = rows.groupby("hall").agg(
    rows=("dish_name", "size"), dishes=("dish_key", "nunique"), declared_any_top9=("any_declared", "mean"),
    trace_any=("any_trace", "mean"), trace_all9=("trace_all9", "mean"), top9_free=("top9_free", "mean"),
    top9_free_strict=("top9_free_strict", "mean"), milk=("has_milk", "mean"), wheat=("has_wheat", "mean"),
    egg=("has_egg", "mean"), soy=("has_soy", "mean"), sesame=("has_sesame", "mean"), coconut=("has_coconut", "mean"),
    vegan=("vegan", "mean"), gf=("gluten_free", "mean")).round(3)
print(by_hall.to_string())
by_hall.to_csv(out_dir("diet") / "allergens_by_hall.csv")

print("\noverall: declared any", round(rows["any_declared"].mean(), 3), "trace any", round(rows["any_trace"].mean(), 3),
      "trace all 9", round(rows["trace_all9"].mean(), 3))
print("trace code frequency (share of rows):", {code: round(rows["trace_" + code.lower()].mean(), 3) for code in TOP9})

# Does a trace list mean "every allergen not declared"? If so, declared + trace would cover all nine.
with_trace = rows[rows["any_trace"]]
covers_all = (with_trace[declared_columns].values | with_trace[trace_columns].values).all(axis=1)
print("rows with any trace:", len(with_trace), "; of which declared+trace cover all 9:", round(covers_all.mean(), 3))
print("trace share by role:", rows.groupby("role")["any_trace"].mean().round(3).to_dict())
print("trace share by meal:", rows.groupby("meal")["any_trace"].mean().round(3).to_dict())

branner = rows[rows["hall"] == "Branner"]
print("\nBranner declared allergen codes:", branner["allergens"].map(list).explode().value_counts().to_dict())
print("Branner rows declaring a top-9 allergen:")
declaring = branner[branner["any_declared"]][["date", "meal", "dish_name", "allergens"]].copy()
declaring["allergens"] = codes_text(declaring["allergens"])
print(declaring.to_string())
print("Branner rows with trace:", int(branner["any_trace"].sum()), branner[branner["any_trace"]]["dish_name"].unique()[:20])

services = service_counts(all_rows)
lunch_dinner = services[~services["in_break"] & services["meal"].isin(["Lunch", "Dinner"])]
print("\nL/D services with >=2 top-9-free entrees (incl standing), by hall:",
      lunch_dinner.assign(ok=lunch_dinner["all_top9_free"] >= 2).groupby("hall")["ok"].mean().round(2).to_dict())
print("median top9-free rotating entrees:", lunch_dinner.groupby("hall")["rot_top9_free"].median().to_dict())
print("Branner meals served:", branner.groupby("meal")["date"].nunique().to_dict(), "weekdays:", sorted(branner["weekday"].unique()))
