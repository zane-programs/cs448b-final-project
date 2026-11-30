"""Builds the tidy chart-ready tables from the intermediate outputs of the other scripts.

    uv run tools/experiments/halls_ops/chart_tables.py
    (after similarity.py and ops_calendar.py)

Writes, in data/build/experiments/halls_ops/chart_data/:
    hall_similarity_matrix.csv       the matrix for AY24-25 and AY25-26 (Stanfood) and fall 2026 (official), short hall names
    branner_divergence_monthly.csv   Branner-Arrillaga and Branner-all-others Jaccard by month
    term_access_summary.csv          published hours and services per week, per term
    weekly_ops_timeline.csv          services per week in the menus; summer weeks have no published durations

Ported from analysis/halls_ops/chart_tables.py (old table). Change: the old script rewrote two of
its inputs in place (the similarity matrix and the weekly timeline), so running it twice broke
them; here it reads hall_similarity_matrix_all_periods.csv and _weekly_ops.csv and writes new files.
"""
import numpy as np
import pandas as pd

from common import SHORT, chart_output, output
from pipeline import common as pipeline

# 1. The similarity matrix, for the periods with enough days of one source.
matrix = pd.read_csv(output("hall_similarity_matrix_all_periods.csv"))
matrix = matrix[matrix.period.isin(["AY24-25 (Stanfood)", "AY25-26 (Stanfood)", "Fall 2026 (official)"])].copy()
matrix["hall_a"] = matrix.hall_a.map(SHORT)
matrix["hall_b"] = matrix.hall_b.map(SHORT)
matrix.to_csv(chart_output("hall_similarity_matrix.csv"), index=False)

# 2. Branner's divergence, by month.
pairs = pd.read_parquet(output("_pairwise_daily.parquet"))
pairs["month"] = pairs.date.dt.strftime("%Y-%m")
with_arrillaga = pairs[(pairs.hall_a == "Arrillaga") & (pairs.hall_b == "Branner")]
branner = with_arrillaga.groupby(["month", "group", "meal"]).agg(
    jaccard_branner_afdc=("jaccard", "mean"), n_days=("date", "nunique")).reset_index()
with_all = pairs[(pairs.hall_a == "Branner") | (pairs.hall_b == "Branner")] \
    .groupby(["month", "group", "meal"]).jaccard.mean().rename("jaccard_branner_all_others").reset_index()
branner = branner.merge(with_all, on=["month", "group", "meal"], how="left").round(3)
# Stanfood's first months copied menus across halls (similarity_checks.py, check 1).
branner = branner[~((branner.group == "stanfood") & (branner.month < "2024-09"))]
branner.to_csv(chart_output("branner_divergence_monthly.csv"), index=False)

# 3. Published access per term.
term_hours = pd.read_csv(chart_output("term_hours_by_hall.csv"))
by_term = term_hours.groupby(["ay", "quarter"])
summary = pd.DataFrame({
    "published_hall_meal_hours_per_week": by_term.hours_per_week.sum().round(1),
    "published_hall_services_per_week": by_term.days_per_week.sum(),
    "halls_listed": by_term.hall.nunique(),
    "weekday_breakfast_halls": term_hours[(term_hours.meal == "Breakfast") & (term_hours.day_type == "weekday")]
    .groupby(["ay", "quarter"]).hall.nunique(),
    "weekend_halls": term_hours[term_hours.day_type == "weekend"].groupby(["ay", "quarter"]).hall.nunique(),
    "source_capture": by_term.capture.max()}).reset_index()
summary["term"] = summary.apply(lambda r: f"{r.quarter} {r.ay if r.quarter == 'Fall' else r.ay + 1}", axis=1)
# Fall of AY2022 has a parse gap in the archive (Arrillaga and Lakeside lunch and dinner). The
# old script also marked AY2020 incomplete without saying why; the flag is kept as it was.
summary["complete"] = ~(((summary.ay == 2022) & (summary.quarter == "Fall")) | (summary.ay == 2020))
summary.to_csv(chart_output("term_access_summary.csv"), index=False)
print(summary.to_string())

# 4. Weekly services in the menus; summer weeks have no published durations, so NaN rather than 0.
weekly = pd.read_csv(output("_weekly_ops.csv"))
thursday = pd.to_datetime(weekly.week) + pd.Timedelta(days=3)
weekly["quarter"] = thursday.map(lambda day: pipeline.term(day.date())[0].split(" ")[1])  # v1's term
weekly.loc[weekly.quarter == "Summer", "meal_hours"] = np.nan
weekly = weekly.rename(columns={"meal_hours": "published_meal_hours_of_services_seen"})
weekly.to_csv(chart_output("weekly_ops_timeline.csv"), index=False)
