"""Is the rise in chicken one daily item, Grilled Chicken? When did it start at each hall?

Three checks, on lunch and dinner entrees:
1. For fall 2024, 2025 and 2026 at Arrillaga, Wilbur and Florence Moore: the five chicken-named
   dishes on the largest share of services.
2. Services listing "Grilled Chicken" per month (the last 30 months).
3. Its first date at each hall since 2025-08-01, and which sources list it since then.

    uv run tools/experiments/followup/chicken_check.py

Prints only.

Ported from analysis/followup/chicken_check.py (old table). Changes of method: v1 terms instead
of the old month-based terms; the source names are v1's (`collector`, not `own_collector`).
"""
from experiments.followup.common import classified_rows, service_table

rows = classified_rows()
entrees = service_table(rows)
chicken = entrees[entrees["chicken"]]
halls = ["Arrillaga", "Wilbur", "Florence Moore"]

for term in ["2024 Fall", "2025 Fall", "2026 Fall"]:
    in_term = entrees[(entrees["term"] == term) & entrees["hall"].isin(halls)]
    n_services = in_term["svc"].nunique()
    chicken_in_term = chicken[(chicken["term"] == term) & chicken["hall"].isin(halls)]
    share_by_dish = chicken_in_term.groupby("dish_key")["svc"].nunique() / n_services
    print(term, "services", n_services, "top chicken dishes (share of services):",
          share_by_dish.sort_values(ascending=False).head(5).round(2).to_dict())

# Grilled Chicken, counted over all lunch and dinner rows (it is an entree by the role rule).
grilled = rows[rows["dish_key"] == "grilled chicken"].copy()
grilled["month"] = grilled["dt"].dt.strftime("%Y-%m")
print(grilled.groupby("month")["svc"].nunique().tail(30).to_dict())
recent = grilled[grilled["date"] >= "2025-08-01"]
print("grilled chicken first day per hall since 2025-08:", recent.groupby("hall")["date"].min().to_dict())
print(recent["source"].value_counts().to_dict())
