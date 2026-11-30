"""How many services per week does each hall run in a typical full week of each term, and which halls
served on each day of the Thanksgiving and spring breaks?

    uv run tools/experiments/halls_ops/ops_check.py      (after ops_calendar.py)

Reads _weekly_ops.csv (ops_calendar.py) and v1's `services`. Writes nothing.

Ported from analysis/halls_ops/ops_check.py (old table). Changes of method: a service counts when it
is in v1's default scope and lists a dish that is not a placeholder (was service_validity == 'ok'
on coverage.csv); the services left out in each window are listed by v1's schedule_status and
is_fragment instead of the old validity reasons. The term of a week is v1's term of its Thursday.
"""
import pandas as pd

from common import academic_year, connect, output, wide_display
from pipeline import common as pipeline

wide_display()
con = connect()
weekly = pd.read_csv(output("_weekly_ops.csv"))
weekly["thursday"] = pd.to_datetime(weekly.week) + pd.Timedelta(days=3)
weekly["ay"] = academic_year(weekly.thursday)
weekly["quarter"] = weekly.thursday.map(lambda day: pipeline.term(day.date())[0].split(" ")[1])  # v1's term

# Only full weeks: at least 100 services in the week (a full term week has about 130 to 150).
full_weeks = weekly[weekly.n_hall_meals >= 100]
hall_columns = [c for c in weekly.columns if c.startswith("n_") and c not in ("n_halls", "n_hall_meals", "n_days")]
print("Median services per full week, by academic year and quarter:")
print(full_weeks.groupby(["ay", "quarter"])[hall_columns + ["n_hall_meals", "meal_hours"]].median().to_string())

services = con.execute("""
    SELECT strftime(date, '%Y-%m-%d') AS date, hall, meal, schedule_status, is_fragment,
           in_default_scope AND n_offerings - n_placeholders > 0 AS counted
    FROM services ORDER BY date, hall_order(hall), meal_order(meal)""").df()
for first, last in [("2024-11-23", "2024-12-01"), ("2025-11-22", "2025-11-30"), ("2026-11-21", "2026-11-29"),
                    ("2026-03-21", "2026-03-29"), ("2025-03-22", "2025-03-30")]:
    window = services[(services.date >= first) & (services.date <= last)]
    counted = window[window.counted]
    grid = counted.groupby(["hall", "date"]).meal.apply(lambda meals: "".join(sorted(m[0] for m in meals))) \
        .unstack("date").fillna(".")
    grid.columns = [d[5:] + pd.Timestamp(d).strftime("%a")[:2] for d in grid.columns]
    print(f"\n{first}..{last}  (B/L/D = services counted, with dishes)")
    print(grid.to_string())
    left_out = window[~window.counted]
    print("  services left out in the window (hall, schedule_status, is_fragment):",
          left_out.groupby(["hall", "schedule_status", "is_fragment"]).size().to_dict())
