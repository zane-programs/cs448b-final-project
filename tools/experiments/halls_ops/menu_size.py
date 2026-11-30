"""How many dishes does a service list? By hall, meal, source and academic year; weekday against
weekend; in the last weeks of a term; and in Thanksgiving week against the two weeks before.
Every comparison stays within one kind of source (common.source_group), because sources print
different numbers of station items.

    uv run tools/experiments/halls_ops/menu_size.py

Writes _service_sizes.csv in data/build/experiments/halls_ops/ (one row per service).

Ported from analysis/halls_ops/menu_size.py (old table). Changes of method: the size of a service is
v1's n_offerings - n_placeholders, for services in the default scope (which leaves out menus of 3
dishes or fewer, which the old filter kept); the term is v1's `term`; source groups come from
source_tier.
"""
import numpy as np
import pandas as pd

from common import SHORT, academic_year, connect, output, source_group, wide_display

wide_display()
con = connect()
sizes = con.execute("""
    SELECT date, hall, meal, source, source_tier, weekday, is_weekend, term, term_start,
           n_offerings - n_placeholders AS n
    FROM services WHERE in_default_scope
    ORDER BY date, hall_order(hall), meal_order(meal)""").df()
sizes["dt"] = pd.to_datetime(sizes.date)
sizes["ay"] = academic_year(sizes.dt)
sizes["group"] = source_group(sizes.source_tier, sizes.ay)
sizes["quarter"] = sizes.term.str.split(" ").str[1]

print("=== Median dishes per service by source group / academic year / meal / hall")
main_groups = sizes[sizes.group.isin(["stanfood", "official_ay2026", "entree_today"])]
table = main_groups.groupby(["group", "ay", "meal", "hall"]).n.median().unstack("hall")
table.columns = [SHORT[c] for c in table.columns]
print(table.to_string())
print("\n=== Mean dishes per service, weekday vs weekend (weekend Lunch is the brunch), by source group")
not_breakfast = sizes[sizes.meal != "Breakfast"]
print(not_breakfast.groupby(["group", "meal", "is_weekend"]).n.mean().unstack("is_weekend").round(1))
print(not_breakfast[not_breakfast.group == "official_ay2026"]
      .groupby(["hall", "meal", "is_weekend"]).n.mean().unstack("is_weekend").round(1))

arrillaga = sizes[(sizes.hall == "Arrillaga") & (sizes.source == "entree_today")]
print("\n=== Arrillaga (entree_today) mean dishes per service by term and meal")
print(arrillaga.groupby(["term_start", "term", "meal"]).n.mean().unstack("meal").round(1)
      .droplevel("term_start").to_string())
stanfood = sizes[sizes.source == "stanfood"]
print("\n=== Stanfood, all-hall mean dishes per service by term and meal (weekdays only)")
print(stanfood[~stanfood.is_weekend].groupby(["term_start", "term", "meal"]).n.mean().unstack("meal").round(1)
      .droplevel("term_start").to_string())


def days_to_term_end(rows: pd.DataFrame) -> pd.DataFrame:
    """Adds days_to_end: days to the last date of the term on which at least 6 halls served."""
    rows = rows.copy()
    halls_open = rows.groupby("dt").hall.nunique()
    busy_days = set(halls_open[halls_open >= 6].index)
    ends = {}
    for term, term_rows in rows.groupby("term"):
        days = sorted(set(term_rows.dt) & busy_days)
        if days:
            ends[term] = days[-1]
    rows["days_to_end"] = [(ends[term] - day).days if term in ends else np.nan for term, day in zip(rows.term, rows.dt)]
    return rows


teaching = days_to_term_end(stanfood)
teaching = teaching[teaching.quarter.isin(["Fall", "Winter", "Spring"]) & ~teaching.is_weekend]
teaching["weeks_to_end"] = (teaching.days_to_end // 7).clip(upper=9)
print("\n=== Stanfood weekday dishes per service by weeks before the end of term (0 = final week),")
print("    relative to that term-hall-meal's median in weeks 2 to 6")
baseline = teaching[teaching.weeks_to_end.between(2, 6)].groupby(["term", "hall", "meal"]).n.median().rename("baseline")
teaching = teaching.join(baseline, on=["term", "hall", "meal"])
teaching["relative"] = teaching.n / teaching.baseline
print(teaching[teaching.weeks_to_end <= 9].groupby(["weeks_to_end", "meal"]).relative.mean().unstack("meal").round(3))
print(teaching[teaching.weeks_to_end <= 1].groupby(["term", "weeks_to_end"]).relative.mean().unstack("weeks_to_end").round(3))

print("\n=== Break consolidation: dishes per service in Thanksgiving week vs the 2 weeks before (open halls only)")
for year, first, last in [(2024, "2024-11-23", "2024-12-01"), (2025, "2025-11-22", "2025-11-30"),
                          (2026, "2026-11-21", "2026-11-29")]:
    week = sizes[sizes.dt.between(first, last)]
    before = sizes[(sizes.dt >= pd.Timestamp(first) - pd.Timedelta(days=14)) & (sizes.dt < pd.Timestamp(first))]
    compared = week.groupby(["hall", "meal"]).n.mean().rename("thanksgiving_wk").to_frame() \
        .join(before.groupby(["hall", "meal"]).n.mean().rename("prior_2wk")).round(1)
    compared["sources"] = week.groupby(["hall", "meal"]).source.agg(lambda s: ",".join(sorted(set(s))))
    print(f"-- {year}")
    print(compared.to_string())
sizes.drop(columns="dt").to_csv(output("_service_sizes.csv"), index=False)
