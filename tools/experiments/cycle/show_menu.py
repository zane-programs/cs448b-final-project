"""Print one hall's menus for a date range, one line per date: a helper for reading the data by eye.

    uv run tools/experiments/cycle/show_menu.py HALL FIRST_DATE LAST_DATE [MEAL]
    uv run tools/experiments/cycle/show_menu.py Arrillaga 2026-10-05 2026-10-11 Dinner

MEAL defaults to Dinner. Each line: date, weekday, source, then the dishes in listed order.

Ported from analysis/cycle/show_menu.py (old table).
"""
import sys

from common import load

if len(sys.argv) < 4:
    raise SystemExit(__doc__)
hall, first, last = sys.argv[1:4]
meal = sys.argv[4] if len(sys.argv) > 4 else "Dinner"

menu = load()
rows = menu[(menu["hall"] == hall) & (menu["meal"] == meal) & (menu["dt"] >= first) & (menu["dt"] <= last)]
for date, service in rows.groupby("dt"):
    service = service.sort_values("position")
    print(date.date(), service["weekday"].iloc[0][:3], service["source"].iloc[0], "|", "; ".join(service["dish_name"]))
