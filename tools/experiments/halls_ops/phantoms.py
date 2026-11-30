"""Phantom services: menus the official site published for services the hall's schedule says do not happen.

v1 decides this with the curated hall schedule (reference/hall_schedule.csv): services.schedule_status
is `unscheduled` when the schedule says the hall did not serve that meal on that day. The headline
uses the official site's menus of fall 2026 (neilmin and the collector), one row per service.

    uv run tools/experiments/halls_ops/phantoms.py

Writes chart_data/phantom_services_by_hall.csv and _phantom_list_fall2026.csv in
data/build/experiments/halls_ops/.

Ported from analysis/halls_ops/phantoms.py (old table). Changes of method:
  - The old service_validity had two reasons for a phantom (hall_closed_per_hours,
    outside_published_hours), decided from the nearest archived hours page. v1 has one status,
    `unscheduled`, from the curated schedule, so the two reasons cannot be told apart here.
  - The old count read coverage.csv, which also had forecast menus (captured before their day)
    and matmat202's snapshots. v1 keeps no forecast in `services`; the forecast-only official
    services are counted separately below, without a schedule status. matmat202 is not a v1
    source; it covered dates that neilmin covers too.
  - The old `weekend_breakfast_likely_brunch` is v1's `weekend_breakfast`.
"""
import pandas as pd

from common import connect, chart_output, menu, output, wide_display

wide_display()
con = connect()

# One row per official-site service of fall 2026 (the kept source is neilmin or the collector).
official = con.execute("""
    SELECT date, strftime(date, '%a') AS weekday, hall, meal, source, n_offerings, n_placeholders,
           schedule_status, schedule_basis, is_fragment
    FROM services
    WHERE source_tier = 1 AND date >= DATE '2026-09-15'
    ORDER BY date, hall_order(hall), meal_order(meal)""").df()
print(f"Fall 2026, official site (neilmin, collector): {len(official)} services, "
      f"{official.date.min()} to {official.date.max()}, by schedule_status:")
print(official.schedule_status.value_counts())
print(pd.crosstab(official.hall, official.schedule_status, margins=True))

phantoms = official[official.schedule_status == "unscheduled"]
print("\nPhantom services (official site, fall 2026) by hall and meal:")
print(phantoms.groupby(["hall", "meal"]).agg(
    n=("date", "size"), first=("date", "min"), last=("date", "max"),
    mean_dishes=("n_offerings", lambda n: round(n.mean(), 1)),
    weekdays=("weekday", lambda days: ",".join(sorted(set(days)))),
    basis=("schedule_basis", lambda b: ",".join(sorted(set(b.dropna()))))).to_string())

print("\nweekend_breakfast (a weekend Breakfast that is probably the brunch) by hall:")
print(official[official.schedule_status == "weekend_breakfast"].groupby("hall").agg(
    n=("date", "size"), mean_dishes=("n_offerings", "mean")).round(1))

# The official site also lists menus up to six days ahead. Those captured only before their day
# are forecasts: not in `services`, so they have no schedule status. Counted here so that the
# difference from the old count (which included them) is visible.
print("\nOfficial-site services seen only as forecasts (source_coverage outcome 'forecast', no kept menu):")
print(con.execute("""
    SELECT c.hall, c.meal, count(*) AS n, min(c.date) AS first, max(c.date) AS last
    FROM source_coverage c LEFT JOIN services s USING (date, hall, meal)
    WHERE c.source = 'collector' AND c.outcome = 'forecast' AND s.date IS NULL AND c.date >= DATE '2026-09-15'
    GROUP BY c.hall, c.meal ORDER BY hall_order(c.hall), meal_order(c.meal)""").df().to_string(index=False))

# Stanfood (third party, 2024-03 to 2026-11): every service it lists, kept or not, with the
# schedule status of that service. Stanfood's own misfiling (a wrong meal or hall) is included.
stanfood = con.execute("""
    SELECT c.hall, coalesce(s.schedule_status, 'no kept service') AS schedule_status
    FROM source_coverage c LEFT JOIN services s USING (date, hall, meal)
    WHERE c.source = 'stanfood'""").df()
print("\nStanfood 2024-03 to 2026-11, services by schedule_status:")
print(pd.crosstab(stanfood.hall, stanfood.schedule_status, margins=True))

by_hall = official.assign(phantom=official.schedule_status == "unscheduled").groupby("hall").agg(
    services=("date", "size"), phantoms=("phantom", "sum"))
by_hall["share"] = (by_hall.phantoms / by_hall.services).round(3)
print("\nShare of each hall's published fall-2026 services that are phantoms:")
print(by_hall)
by_hall.reset_index().to_csv(chart_output("phantom_services_by_hall.csv"), index=False)
phantoms[["date", "weekday", "hall", "meal", "source", "n_offerings", "schedule_status", "schedule_basis"]] \
    .sort_values(["hall", "date"]).to_csv(output("_phantom_list_fall2026.csv"), index=False)

# A few phantom menus, dish by dish.
rows = menu(where="schedule_status = 'unscheduled' AND source IN ('neilmin', 'collector')",
            columns="date, hall, meal, position, dish_key, dish_name")
for (date, hall, meal), dishes in list(rows.groupby(["date", "hall", "meal"]))[:6]:
    print(date, hall, meal, len(dishes), "|", "; ".join(dishes.dish_name.head(10)))
