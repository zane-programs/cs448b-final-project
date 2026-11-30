"""Within each hall and academic term, at which lag does the menu repeat best?

For each hall-day (rotating lunch and dinner dishes, each marked with its meal), the Jaccard with
the same hall 1 to 70 days earlier, using only pairs whose two days fall in the same term. Per hall
and term: the lag with the highest mean Jaccard (lags with at least 5 pairs), and the Jaccard at
lags 7, 14, 21, 28, 35 and 42. `source` is the most common source of the term's hall-days.

Writes term_period.csv (also copied to chart_data/regime_timeline.csv by chart_tables.py).

    uv run tools/experiments/cycle/term_period.py

Ported from analysis/cycle/term_period.py (old table). Change of method: the term is the v1 `term`
column (for example "2025 Fall"). The old script used its own academic quarter by academic year
("AY25-26 Fall"); the boundaries are the same (Winter from 1 January, Spring from 26 March,
Summer from 16 June, Fall from 15 September), except that the old one split each summer at
1 August, so a v1 summer term can be one old summer block or two.
"""
import pandas as pd

from common import OUT, hall_days, jaccard, load, rotating_services, term_by_date

MIN_PAIRS = 5

menu = load()
lunch_dinner = menu[menu["meal"].isin(["Lunch", "Dinner"])]
by_hall = hall_days(rotating_services(lunch_dinner))
term_of = term_by_date(lunch_dinner)
term_start = dict(zip(lunch_dinner["term"], lunch_dinner["term_start"]))
source_of_hall_day = lunch_dinner.groupby(["hall", "dt"])["source"].agg(lambda sources: sources.mode()[0])

rows = []
for hall, by_date in by_hall.items():
    for date, dishes in by_date.items():
        for lag in range(1, 71):
            earlier = date - pd.Timedelta(days=lag)
            if earlier in by_date and term_of[earlier] == term_of[date]:
                rows.append((hall, term_of[date], lag, jaccard(dishes, by_date[earlier]), source_of_hall_day[(hall, date)]))
pairs = pd.DataFrame(rows, columns=["hall", "term", "lag", "jaccard", "source"])

by_lag = pairs.groupby(["hall", "term", "lag"]).agg(jaccard=("jaccard", "mean"), n=("jaccard", "size")).reset_index()
by_lag = by_lag[by_lag["n"] >= MIN_PAIRS]

results = []
for (hall, term), group in by_lag.groupby(["hall", "term"]):
    group = group.set_index("lag")
    peak = group["jaccard"].idxmax()
    in_term = pairs[(pairs["hall"] == hall) & (pairs["term"] == term)]
    results.append(dict(hall=hall, term=term, term_start=term_start[term], peak_lag=peak,
                        jaccard_peak=round(group["jaccard"].max(), 2),
                        **{f"jaccard_{lag}": round(group["jaccard"].get(lag, float("nan")), 2)
                           for lag in (7, 14, 21, 28, 35, 42)},
                        n_pairs_peak=int(group["n"][peak]), source=in_term["source"].mode()[0]))
table = pd.DataFrame(results).sort_values(["hall", "term_start"])
table.to_csv(OUT / "term_period.csv", index=False)
print(table.to_string(index=False))
