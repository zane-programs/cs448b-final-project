"""Does every hall follow one cycle calendar, and what happens to it over breaks?

For each regime (a period with one cycle length L), one reference cycle of L consecutive days is
taken, starting on a known Monday, so the cycle day of each reference day is known by
construction. Every other hall-day of the regime (its rotating lunch and dinner dishes) is matched
to the most similar reference day of the same hall (Jaccard). The matched day gives an implied
cycle day; the calendar gives another. Their difference, the "shift", stays constant while the
cycle runs day by day, and jumps when the cycle pauses (a pause of p days raises the shift by L - p,
modulo L) or skips.

A match counts as confident when its Jaccard is at least 0.5 and beats the second-best reference
day by at least 0.2. Per date, the consensus shift is the most common shift among the halls with
a confident match, and `agree` is the share of those halls that have it.

Writes cycle_clock_daily.csv (one row per hall-day) and cycle_clock_consensus.csv (one row per
date) and prints the runs of constant consensus shift.

    uv run tools/experiments/cycle/cycle_clock.py

Ported from analysis/cycle/cycle_clock.py (old table). The regimes, anchors and reference windows
are the old script's, unchanged.
"""
import pandas as pd

from common import OUT, hall_days, jaccard, load, rotating_services

menu = load()
by_hall = hall_days(rotating_services(menu[menu["meal"].isin(["Lunch", "Dinner"])]))

T = pd.Timestamp
# (label, cycle length L, anchor Monday = cycle day 1, first day of the reference cycle,
#  first and last date the regime covers)
REGIMES = [
    ("AY22-23 (21d)", 21, T("2022-09-19"), T("2022-10-10"), T("2022-08-01"), T("2023-08-31")),
    ("AY23-24 Fall (21d)", 21, T("2023-09-18"), T("2023-10-16"), T("2023-08-01"), T("2023-12-31")),
    ("AY23-24 W-Su (28d)", 28, T("2024-01-08"), T("2024-04-29"), T("2024-01-01"), T("2024-09-14")),
    ("AY24-25 (28d)", 28, T("2024-09-16"), T("2024-10-28"), T("2024-09-15"), T("2025-09-14")),
    ("AY25-26 (35d)", 35, T("2025-09-15"), T("2025-10-20"), T("2025-09-15"), T("2026-09-13")),
    ("AY26-27 (35d)", 35, T("2026-09-14"), T("2026-10-19"), T("2026-09-14"), T("2026-12-31")),
]
MIN_DISHES = 3  # a hall-day with fewer rotating dishes is too small to match

rows = []
for label, L, anchor, reference_start, first, last in REGIMES:
    reference_end = reference_start + pd.Timedelta(days=L)
    for hall, by_date in by_hall.items():
        reference_days = [reference_start + pd.Timedelta(days=i) for i in range(L)]
        references = [(day, by_date[day]) for day in reference_days
                      if day in by_date and len(by_date[day]) >= MIN_DISHES]
        # A hall with less than 60% of its reference cycle on record cannot be placed reliably.
        if len(references) < L * 0.6:
            continue
        for date, dishes in by_date.items():
            if not (first <= date <= last) or len(dishes) < MIN_DISHES:
                continue
            if reference_start <= date < reference_end:
                continue  # a reference day would match itself
            scored = sorted(((jaccard(dishes, reference), day) for day, reference in references), reverse=True)
            best_jaccard, best_day = scored[0]
            second_jaccard = scored[1][0] if len(scored) > 1 else 0
            cycle_day_matched = (best_day - anchor).days % L + 1
            cycle_day_calendar = (date - anchor).days % L + 1
            rows.append(dict(regime=label, L=L, hall=hall, date=date.date(), weekday=date.day_name()[:3],
                             jaccard=round(best_jaccard, 2), margin=round(best_jaccard - second_jaccard, 2),
                             cycle_day_matched=cycle_day_matched, cycle_day_calendar=cycle_day_calendar,
                             shift_days=(cycle_day_matched - cycle_day_calendar) % L))
daily = pd.DataFrame(rows)
daily.to_csv(OUT / "cycle_clock_daily.csv", index=False)

confident = daily[(daily["jaccard"] >= 0.5) & (daily["margin"] >= 0.2)]
print("confident matches:", len(confident), "of", len(daily))


def most_common(values: pd.Series):
    return values.mode()[0]


by_date = confident.groupby(["regime", "date"])["shift_days"]
consensus = pd.DataFrame({
    "shift": by_date.agg(most_common),
    "n_halls": by_date.size(),
    "agree": by_date.agg(lambda shifts: (shifts == most_common(shifts)).mean()).round(2),
}).reset_index()
consensus.to_csv(OUT / "cycle_clock_consensus.csv", index=False)

# Print each run of dates that share one consensus shift.
for label, dates in consensus.groupby("regime", sort=False):
    dates = dates.sort_values("date")
    print("==", label, "dates", len(dates), "mean hall agreement", round(dates["agree"].mean(), 3))
    run = None  # [shift, first date, last date, number of dates]
    for row in dates.itertuples():
        if run is not None and row.shift == run[0]:
            run[2] = row.date
            run[3] += 1
            continue
        if run is not None:
            print(f"   shift {run[0]:>2}: {run[1]} -> {run[2]} ({run[3]} dates)")
        run = [row.shift, row.date, row.date, 1]
    print(f"   shift {run[0]:>2}: {run[1]} -> {run[2]} ({run[3]} dates)")
