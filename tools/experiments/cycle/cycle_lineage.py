"""When the cycle changed length, was the new cycle the old one with weeks added, or a new menu?

For each regime, a canonical menu per cycle day: the rotating lunch and dinner dishes of one hall
that appear on that cycle day in at least half of up to three consecutive repetitions of a clean
reference cycle. Each cycle day of a regime is then matched (Jaccard) against every cycle day of
the previous regime's canonical cycle at the same hall. If the new cycle kept the old weeks, its
days find their old counterparts with a high Jaccard; if it is a new menu, every match is weak.

Writes cycle_lineage.csv (one row per hall, regime pair and new cycle day) and prints the matches
week by week. lineage_summary.py summarizes the file.

    uv run tools/experiments/cycle/cycle_lineage.py

Ported from analysis/cycle/cycle_lineage.py (old table). The reference cycles are the old script's.
"""
from collections import defaultdict

import pandas as pd

from common import OUT, hall_days, jaccard, load, rotating_services

menu = load()
by_hall = hall_days(rotating_services(menu[menu["meal"].isin(["Lunch", "Dinner"])]))

T = pd.Timestamp
# regime -> (first Monday of a clean reference cycle, cycle length)
REFERENCE_CYCLES = {
    "21d AY23-24 fall": (T("2023-10-16"), 21),
    "28d AY23-24 spring": (T("2024-04-29"), 28),
    "28d AY24-25 fall": (T("2024-10-28"), 28),
    "35d AY25-26 fall": (T("2025-10-20"), 35),
    "35d AY26-27 fall": (T("2026-10-19"), 35),
}
# (older regime, newer regime) pairs to compare
PAIRS = [("21d AY23-24 fall", "28d AY23-24 spring"), ("28d AY23-24 spring", "28d AY24-25 fall"),
         ("28d AY24-25 fall", "35d AY25-26 fall"), ("35d AY25-26 fall", "35d AY26-27 fall")]
HALLS = ["Arrillaga", "Wilbur", "Florence Moore", "Stern", "Branner", "Lakeside"]


def canonical_cycle(hall: str, start: pd.Timestamp, L: int, repetitions: int = 3) -> dict:
    """cycle day (0-based) -> dishes present on that cycle day in at least half of the repetitions
    on record. Pooling repetitions removes one-day substitutions."""
    canonical = {}
    for cycle_day in range(L):
        menus = [by_hall[hall].get(start + pd.Timedelta(days=cycle_day + i * L)) for i in range(repetitions)]
        menus = [dishes for dishes in menus if dishes]
        if not menus:
            continue
        times_seen = defaultdict(int)
        for dishes in menus:
            for dish in dishes:
                times_seen[dish] += 1
        canonical[cycle_day] = frozenset(dish for dish, n in times_seen.items() if n / len(menus) >= 0.5)
    return canonical


rows = []
for hall in HALLS:
    for older, newer in PAIRS:
        (old_start, old_L), (new_start, new_L) = REFERENCE_CYCLES[older], REFERENCE_CYCLES[newer]
        old_cycle = canonical_cycle(hall, old_start, old_L)
        new_cycle = canonical_cycle(hall, new_start, new_L)
        # Skip a hall whose data covers less than 60% of either reference cycle.
        if len(old_cycle) < old_L * 0.6 or len(new_cycle) < new_L * 0.6:
            continue
        for new_day, new_dishes in new_cycle.items():
            scored = sorted(((jaccard(new_dishes, old_dishes), old_day) for old_day, old_dishes in old_cycle.items()),
                            reverse=True)
            rows.append(dict(hall=hall, old=older, new=newer, new_cycle_day=new_day + 1,
                             new_weekday=(new_start + pd.Timedelta(days=new_day)).day_name()[:3],
                             best_old_cycle_day=scored[0][1] + 1, jaccard=round(scored[0][0], 2),
                             jaccard_second=round(scored[1][0], 2)))
lineage = pd.DataFrame(rows)
lineage.to_csv(OUT / "cycle_lineage.csv", index=False)

for (hall, older, newer), group in lineage.groupby(["hall", "old", "new"], sort=False):
    print(f"## {hall}: {newer} days matched to {older} (new day -> best old day / Jaccard)")
    new_L = REFERENCE_CYCLES[newer][1]
    for week in range(new_L // 7):
        days = group[(group["new_cycle_day"] > week * 7) & (group["new_cycle_day"] <= week * 7 + 7)]
        print(f"  week {week + 1}: "
              + " ".join(f"{r.new_cycle_day}->{r.best_old_cycle_day}/{r.jaccard:.2f}" for r in days.itertuples()),
              f"| mean Jaccard {days['jaccard'].mean():.2f}")
