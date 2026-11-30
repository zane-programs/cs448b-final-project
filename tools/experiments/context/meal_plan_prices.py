"""What did the undergraduate 19 Meal Plan cost each year, and what is that per meal swipe?

The prices are transcribed by hand (below) from R&DE's meal-plan pages, as archived by the Wayback
Machine and as live on 2026-11-29; the source of each row is in the table. Per year: the three
quarter prices, the total, the change on the year before, and the price per swipe under an
explicit assumption of weeks of service (WEEKS), if every swipe is used and if two thirds are.

    uv run tools/experiments/context/meal_plan_prices.py

Writes data/build/experiments/context/meal_plan_prices.csv. Reads nothing: no menu table, no network.

Ported from analysis/context/scripts/meal_plan_prices.py. Unchanged in method; the pages behind
the numbers were read by the old run and are listed in analysis/context/sources.csv (outside
this repository). The prices were not re-checked here (that would need the network).
"""
import csv

from experiments.shared import out_dir

# (academic year, fall, winter, spring, total, source). Fall/winter/spring unknown for 2016-17.
PRICES = [
    ("2016-17", None, None, None, 5889, "Stanford Daily 2017-03-10 (plan type not stated; article also says $5,899)"),
    ("2021-22", 2421, 2165, 2107, 6693, "rde.stanford.edu/dining/dining-hall-meal-plans @ Wayback 2021-10"),
    ("2022-23", 2509, 2244, 2184, 6937, "rde.stanford.edu/dining/dining-hall-meal-plans @ Wayback 2023-04"),
    ("2023-24", 2649, 2369, 2307, 7325, "rde.stanford.edu/dining-hospitality/dining-hall-meal-plans @ Wayback 2023-10"),
    ("2024-25", 2797, 2502, 2436, 7735, "same page @ Wayback 2024-09"),
    ("2025-26", 2873, 2569, 2502, 7944, "same page @ Wayback 2025-09"),
    ("2026-27", 2945, 2633, 2564, 8142, "live page, fetched 2026-11-29"),
]
# ASSUMPTION: about 12 (fall, with move-in) + 11 (winter) + 10.5 (spring) weeks of dining-hall
# service. Not checked against the service days in the menu data.
WEEKS = 33
SWIPES = 19 * WEEKS

table = []
previous_total = None
for year, fall, winter, spring, total, source in PRICES:
    # No change is computed for 2021-22: the year before it in the table is 2016-17, five years earlier.
    change = round(100 * (total / previous_total - 1), 1) if previous_total and year != "2021-22" else ""
    table.append(dict(academic_year=year, fall=fall, winter=winter, spring=spring, total=total, yoy_pct=change,
                      per_swipe_if_all_used=round(total / SWIPES, 2),
                      per_swipe_if_two_thirds_used=round(total / (SWIPES * 2 / 3), 2), source=source))
    previous_total = total

with open(out_dir("context") / "meal_plan_prices.csv", "w", newline="") as handle:
    writer = csv.DictWriter(handle, fieldnames=table[0].keys())
    writer.writeheader()
    writer.writerows(table)
for row in table:
    print(row)
print(f"assumed swipes/year = {SWIPES}; 2021-22 -> 2026-27 change = {100 * (8142 / 6693 - 1):.1f}%")
