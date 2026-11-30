"""Is the jump in dishes per service from AY24-25 to AY25-26 in Stanfood (about 11 to about 17) real?
Compares Stanfood with an official scrape of the same services, in each window where both exist,
then lists the dishes that appear in at least 40% of a hall's dinners in each year.

    uv run tools/experiments/halls_ops/menu_size_check.py

Writes nothing.

Ported from analysis/halls_ops/menu_size_check.py (old table). Changes of method:
  - Reads v1's source_rows (each source's own rows, kept or not), in place of the old
    all_source_rows. A row counts when its service is not `unscheduled` in v1's schedule, its
    name is not a placeholder, and it was captured on or after its day (v1 sets forecasts aside;
    this removes most of kevintran's rows, which were captured days ahead).
  - The maleeka window (2025-11-08 to 11-14) cannot be checked: maleeka is not a v1 source
    (agents/data-pipeline.md §3.1), and v1 takes that week from Stanfood alone.
  - The old script also read _service_sizes.csv without using it; that read is gone.
"""
import pandas as pd

from common import academic_year, connect, wide_display

wide_display()
con = connect()
rows = con.execute("""
    SELECT r.source, r.date, r.hall, r.meal, r.dish_key, r.dish_name
    FROM source_rows r JOIN services s USING (date, hall, meal)
    WHERE s.schedule_status <> 'unscheduled' AND NOT is_placeholder(r.dish_key)
      AND (r.captured_on IS NULL OR r.captured_on >= r.date)""").df()
rows["dt"] = pd.to_datetime(rows.date)
dishes_per_service = rows.groupby(["source", "dt", "hall", "meal"]).dish_key.nunique().rename("n").reset_index()

for source, first, last in [("flammingfrost", "2025-03-17", "2025-03-29"), ("kevintran", "2025-05-06", "2025-05-29"),
                            ("neilmin", "2026-09-21", "2026-10-31")]:
    window = dishes_per_service[dishes_per_service.dt.between(first, last) & dishes_per_service.source.isin([source, "stanfood"])]
    # only services that both sources list
    both = window.pivot_table(index=["dt", "hall", "meal"], columns="source", values="n").dropna()
    print(f"{source} {first}..{last}: services in both = {len(both)}; mean dishes "
          f"official = {both[source].mean():.1f}, stanfood = {both['stanfood'].mean():.1f}")
    print("   by meal:", both.groupby(level="meal").mean().round(1).to_dict())
print("maleeka 2025-11-08..14: not checked (maleeka is not a v1 source)")

# Which dishes are on most dinners in each Stanfood year (Arrillaga and Wilbur as examples)?
stanfood = rows[rows.source == "stanfood"].copy()
stanfood["ay"] = academic_year(stanfood.dt)
for hall in ["Arrillaga", "Wilbur"]:
    for ay in [2024, 2025]:
        dinners = stanfood[(stanfood.hall == hall) & (stanfood.meal == "Dinner") & (stanfood.ay == ay)]
        n_dinners = dinners.dt.nunique()
        share = (dinners.groupby("dish_name").dt.nunique() / n_dinners).sort_values(ascending=False)
        print(f"\n{hall} Dinner AY{ay} (n={n_dinners}) dishes in >= 40% of dinners:", share[share >= 0.4].round(2).to_dict())
# One date's menu in each year.
for day in ["2025-02-12", "2026-02-11"]:
    one = stanfood[(stanfood.hall == "Arrillaga") & (stanfood.meal == "Dinner") & (stanfood.dt == day)]
    print(f"\nArrillaga dinner {day} ({len(one)}):", "; ".join(one.dish_name))
