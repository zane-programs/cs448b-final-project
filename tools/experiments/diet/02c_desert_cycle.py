"""Are vegan and GF + dairy-free "deserts" scheduled?

A desert here is a lunch or dinner with no rotating vegan (or GF + DF) entree. For each lag
(7, 14, ..., 70 days): of the deserts at a hall and meal, what share are deserts again that many
days later at the same hall and meal, against the base rate? Then a side check: the vegan and
vegetarian tags of the chick'n / plant-forward tenders, with their ingredients and allergens.

    uv run tools/experiments/diet/02c_desert_cycle.py

Prints only.

Ported from analysis/diet/02c_desert_cycle.py (old table). The old script read the files 02_choice.py
had written (a CSV, and a parquet file in /tmp); this one rebuilds the same rows and counts with
common.official_2026_rows() and common.service_counts().
"""
import pandas as pd

from experiments.diet.common import codes_text, official_2026_rows, service_counts

pd.set_option("display.width", 250)
pd.set_option("display.max_colwidth", 200)

rows = official_2026_rows()
services = service_counts(rows)
services = services[~services["in_break"] & services["meal"].isin(["Lunch", "Dinner"])].copy()
services["dt"] = pd.to_datetime(services["date"])

for column, label in [("rot_vegan", "vegan"), ("rot_gf_df", "GF+DF")]:
    services["zero"] = services[column] == 0
    base_rate = services["zero"].mean()
    results = []
    for lag in [7, 14, 21, 28, 35, 42, 70]:
        # Shift each service back by `lag` days, so that joining on the date pairs every service
        # with the same hall and meal `lag` days later.
        later = services[["hall", "meal", "dt", "zero"]].copy()
        later["dt"] = later["dt"] - pd.Timedelta(days=lag)
        pairs = services.merge(later, on=["hall", "meal", "dt"], suffixes=("", "_later"))
        results.append((lag, len(pairs), round(pairs[pairs["zero"]]["zero_later"].mean(), 3), int(pairs["zero"].sum())))
    print(f"{label}: base rate zero-rotating {base_rate:.3f}; lag, pairs, P(zero at t+lag | zero at t), n zero:", results)

tenders = rows[rows["dish_name"].str.contains("Chick.n. Tenders|Plant-Forward Tenders", regex=True)]
print(tenders.groupby("dish_name")[["vegan", "vegetarian"]].mean())
listing = tenders.drop_duplicates("dish_name")[["dish_name", "ingredients", "allergens"]].copy()
listing["allergens"] = codes_text(listing["allergens"])
print(listing.to_string())
