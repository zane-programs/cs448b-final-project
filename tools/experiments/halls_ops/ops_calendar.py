"""How many hours a week did each hall publish per term, and how many services per week appear in the menus?

Two halves:
  1. Published hours per term, from the archive of R&DE's hours page (external-datasets/
     hours-history/hours.csv, not in the repository). v1 has no opening times: its curated
     schedule (reference/hall_schedule.csv) records which meals a hall served, not when, so
     this half still needs the archive.
  2. Services per week that the menus show, from v1's `services` (one kept menu per service),
     and which halls served in each break.

    uv run tools/experiments/halls_ops/ops_calendar.py

Writes chart_data/term_hours_by_hall.csv and _weekly_ops.csv (chart_tables.py turns the latter
into chart_data/weekly_ops_timeline.csv) in data/build/experiments/halls_ops/.

Ported from analysis/halls_ops/ops_calendar.py (old table). Changes of method in half 2: a service
counts when it is in v1's default scope (in_default_scope: the schedule does not rule it out and it
lists more than 3 dishes) and lists a dish that is not a placeholder; the old rule was
service_validity == 'ok' on coverage.csv. v1 has no forecasts, so the old cut-off date
(2026-11-28) is no longer needed. Half 1 is unchanged. The archive's source_url column is only
compared as text; nothing is fetched.
"""
import numpy as np
import pandas as pd

from common import HALLS, SHORT, academic_year, chart_output, connect, extra_input, output, wide_display

wide_display()

# ------------------------------------------------------------------ 1. published hours per term
hours = pd.read_csv(extra_input("external-datasets/hours-history/hours.csv"), dtype=str).fillna("")
# The archive also holds copies from other sites; keep R&DE's own pages and the owner's reports.
hours = hours[hours.source_url.str.startswith("https://rde.stanford.edu") | hours.source_url.str.startswith("user_report")]
hours["captured"] = pd.to_datetime(hours.capture_ts.str[:8], format="%Y%m%d", errors="coerce")
hours.loc[hours.captured.isna(), "captured"] = pd.to_datetime(hours.valid_from)
# A page that lists several quarters says which one a row is for in its notes ("quarter=Fall").
hours["quarter_tag"] = hours.notes.str.extract(r"quarter=(\w+)")[0]
hours["meal"] = hours.meal.replace({"Brunch": "Lunch"})


def duration(opens: str, closes: str) -> float:
    """Hours between two HH:MM times; NaN when either is missing."""
    if not opens or not closes:
        return np.nan
    return (int(closes[:2]) + int(closes[3:]) / 60) - (int(opens[:2]) + int(opens[3:]) / 60)


hours["duration"] = [duration(o, c) for o, c in zip(hours.open, hours.close)]

# The script's own term windows for choosing an hours page. They are not v1's `term` (which runs
# to the next term's start): the hours pages describe teaching weeks, so the ends are earlier.
TERM_WINDOWS = {"Fall": ((9, 15), (12, 15)), "Winter": ((1, 1), (3, 25)), "Spring": ((3, 26), (6, 15))}


def term_window(ay: int, quarter: str) -> tuple[pd.Timestamp, pd.Timestamp]:
    (start_month, start_day), (end_month, end_day) = TERM_WINDOWS[quarter]
    year = ay if quarter == "Fall" else ay + 1
    return pd.Timestamp(year, start_month, start_day), pd.Timestamp(year, end_month, end_day)


rows = []
for ay in range(2020, 2027):
    for quarter in TERM_WINDOWS:
        start, end = term_window(ay, quarter)
        for hall in HALLS:
            pages = hours[(hours.hall == hall) & ~hours.source_url.str.startswith("user_report")]
            valid_from = pd.to_datetime(pages.valid_from)
            valid_to = pd.to_datetime(pages.valid_to.replace("", np.nan)).fillna(valid_from)
            # days a row's validity overlaps the term (from a week before it starts)
            overlap = (np.minimum(valid_to, end) - np.maximum(valid_from, start - pd.Timedelta(days=7))).dt.days
            usable = (pages.quarter_tag.isna() | (pages.quarter_tag == quarter)) & (overlap >= 0)
            candidates = pages[usable].assign(overlap=overlap[usable], tagged=pages.quarter_tag[usable].eq(quarter))
            if candidates.empty:
                continue
            # the capture whose rows overlap the term most (a page tagged for this quarter wins ties)
            best = (candidates.groupby("captured").agg(overlap=("overlap", "max"), tagged=("tagged", "max"))
                    .sort_values(["overlap", "tagged"]).index[-1])
            for (day_type, meal), page_rows in candidates[candidates.captured == best].groupby(["day_type", "meal"]):
                rows.append({"ay": ay, "quarter": quarter, "hall": hall, "day_type": day_type, "meal": meal,
                             "open": page_rows.open.iloc[0], "close": page_rows.close.iloc[0],
                             "dur": page_rows.duration.iloc[0], "capture": best.date(), "how": "overlap"})
term_hours = pd.DataFrame(rows)

# The owner reports, and R&DE's pages agree from 2025-10-10, that Casper serves no breakfast and
# nothing at weekends from AY2025; reference/hall_schedule.csv records the same (documented).
casper_closed = (term_hours.hall == "Gerhard Casper") & (term_hours.ay >= 2025) & \
                ((term_hours.meal == "Breakfast") | (term_hours.day_type == "weekend"))
term_hours = term_hours[~casper_closed]

DAYS_PER_WEEK = {"weekday": 5, "weekend": 2, "saturday": 1, "sunday": 1, "all": 7}
term_hours["days_per_week"] = term_hours.day_type.map(DAYS_PER_WEEK)
# Use saturday/sunday rows only where the page has no weekend row, and "all" only where it has
# neither weekday nor weekend rows, so that no day is counted twice.
day_types = term_hours.groupby(["ay", "quarter", "hall", "meal"]).day_type
has_weekend = day_types.transform(lambda s: (s == "weekend").any())
has_weekday_or_weekend = day_types.transform(lambda s: s.isin(["weekday", "weekend"]).any())
double_counted = (term_hours.day_type.isin(["saturday", "sunday"]) & has_weekend) | \
                 ((term_hours.day_type == "all") & has_weekday_or_weekend)
term_hours = term_hours[~double_counted].copy()
term_hours["hours_per_week"] = term_hours.dur * term_hours.days_per_week
term_hours.to_csv(chart_output("term_hours_by_hall.csv"), index=False)

QUARTER_ORDER = {"Fall": 0, "Winter": 1, "Spring": 2}
per_hall = term_hours.groupby(["ay", "quarter", "hall"]).agg(hours_per_week=("hours_per_week", "sum"),
                                                             services_per_week=("days_per_week", "sum")).reset_index()
hours_table = per_hall.pivot_table(index=["ay", "quarter"], columns="hall", values="hours_per_week").round(1)
hours_table.columns = [SHORT[c] for c in hours_table.columns]
hours_table = hours_table.reset_index()
hours_table["order"] = hours_table.quarter.map(QUARTER_ORDER)
hours_table = hours_table.sort_values(["ay", "order"]).drop(columns="order").set_index(["ay", "quarter"])
hours_table["TOTAL"] = hours_table.sum(axis=1).round(1)
hours_table["n_halls"] = hours_table.drop(columns="TOTAL").notna().sum(axis=1)
print("=== Published hall-meal-hours per week by term (R&DE hours page; the capture that best covers the term)")
print(hours_table.to_string())

services_table = per_hall.pivot_table(index=["ay", "quarter"], columns="hall", values="services_per_week")
services_table.columns = [SHORT[c] for c in services_table.columns]
services_table["TOTAL"] = services_table.sum(axis=1)
print("\n=== Published hall-meal services per week")
print(services_table.reindex(hours_table.index).to_string())

breakfast = term_hours[(term_hours.meal == "Breakfast") & (term_hours.day_type == "weekday")] \
    .groupby(["ay", "quarter"]).hall.apply(lambda s: ",".join(SHORT[h] for h in sorted(s)))
print("\nWeekday-breakfast halls per term:")
print(breakfast.reindex(hours_table.index).to_string())
weekend = term_hours[term_hours.day_type == "weekend"] \
    .groupby(["ay", "quarter"]).hall.apply(lambda s: ",".join(sorted({SHORT[h] for h in s})))
print("\nWeekend halls per term:")
print(weekend.reindex(hours_table.index).to_string())


def minutes(clock: str) -> int:
    return int(clock[:2]) * 60 + int(clock[3:])


def hours_any_hall_open(term_rows: pd.DataFrame) -> float:
    """Hours per week during which at least one hall is serving: the union of the open intervals."""
    total = 0.0
    for day_type, days in [("weekday", 5), ("weekend", 2)]:
        rows_of_day = term_rows[term_rows.day_type == day_type]
        intervals = sorted((minutes(o), minutes(c)) for o, c in zip(rows_of_day.open, rows_of_day.close) if o and c)
        covered, current = 0, None
        for opens, closes in intervals:
            if current is None or opens > current[1]:
                if current:
                    covered += current[1] - current[0]
                current = [opens, closes]
            else:
                current[1] = max(current[1], closes)
        if current:
            covered += current[1] - current[0]
        total += days * covered / 60
    return total


union = pd.Series({key: hours_any_hall_open(g) for key, g in term_hours.groupby(["ay", "quarter"])})
print("\nHours/week with at least one hall serving:")
print(union.reindex(hours_table.index).round(1).to_string())

# ------------------------------------------------------------------ 2. services per week in the menus
con = connect()
served = con.execute("""
    SELECT date, hall, meal, source, is_weekend, term
    FROM services
    WHERE in_default_scope AND n_offerings - n_placeholders > 0
    ORDER BY date, hall_order(hall), meal_order(meal)""").df()
served["dt"] = pd.to_datetime(served.date)
served["week"] = served.dt - pd.to_timedelta(served.dt.dt.day_of_week, unit="D")  # the Monday
served["day_type"] = np.where(served.is_weekend, "weekend", "weekday")
served["ay"] = academic_year(served.dt)
served["quarter"] = served.term.str.split(" ").str[1]
# The published duration of each service, from its term's hours (summer terms have none: NaN).
durations = term_hours[term_hours.day_type.isin(["weekday", "weekend"])][["ay", "quarter", "hall", "day_type", "meal", "dur"]]
served = served.merge(durations, on=["ay", "quarter", "hall", "day_type", "meal"], how="left")
weekly = served.groupby("week").agg(n_hall_meals=("meal", "size"), n_halls=("hall", "nunique"), n_days=("dt", "nunique"),
                                    meal_hours=("dur", "sum"),
                                    sources=("source", lambda s: ",".join(sorted(set(s))))).reset_index()
per_hall_week = served.groupby(["week", "hall"]).size().unstack("hall").fillna(0).astype(int)
per_hall_week.columns = ["n_" + SHORT[c] for c in per_hall_week.columns]
weekly = weekly.merge(per_hall_week.reset_index(), on="week")
weekly["week"] = weekly.week.dt.date
weekly.to_csv(output("_weekly_ops.csv"), index=False)
print("\n=== Services per week in the menus (from 2024-03, all halls; one kept source per service)")
print(weekly[weekly.week >= pd.Timestamp("2024-03-25").date()]
      [["week", "n_halls", "n_hall_meals", "meal_hours", "sources"]].to_string(index=False))

# ------------------------------------------------------------------ breaks: which halls serve
BREAKS = [("Thanksgiving 2024", "2024-11-23", "2024-12-01"), ("Thanksgiving 2025", "2025-11-22", "2025-11-30"),
          ("Thanksgiving 2026", "2026-11-21", "2026-11-29"), ("Winter break 2024-25", "2024-12-14", "2025-01-05"),
          ("Winter break 2025-26", "2025-12-13", "2026-01-04"), ("Spring break 2025", "2025-03-22", "2025-03-30"),
          ("Spring break 2026", "2026-03-21", "2026-03-29"), ("Summer 2024", "2024-06-16", "2024-09-14"),
          ("Summer 2025", "2025-06-16", "2025-09-14")]
for name, first, last in BREAKS:
    window = served[(served.dt >= pd.Timestamp(first)) & (served.dt <= pd.Timestamp(last))]
    print(f"\n--- {name} ({first}..{last}):")
    print(window.groupby("hall").agg(days=("dt", "nunique"), services=("meal", "size"),
                                     meals=("meal", lambda s: ",".join(sorted(set(s))))).to_string())
