"""Small tidy tables in chart_data/, built from the outputs of other scripts in this folder.

  echo_by_lag.csv           group (all | official) x scope (all halls | one hall) x academic year x
                            meal group (Breakfast | Lunch+Dinner) x lag 1..70 -> mean overlap
                            (from lag_profile_detail.csv; cells with fewer than 10 pairs dropped)
  regime_timeline.csv       hall x term: peak lag and Jaccard at fixed lags (a copy of term_period.csv)
  return_interval_hist.csv  academic year x hall group x gap 1..120 days -> share of returns of
                            rotating lunch and dinner dishes (from return_intervals.csv)
  cycle_calendar.csv        every rotating dinner dish at Arrillaga, Wilbur and Stern from 15
                            September 2025, with its cycle position (common.cycle_position) and
                            whether it is on the same cycle day in the previous and next cycle

Run lag_profile.py, term_period.py and return_intervals.py first.

    uv run tools/experiments/cycle/chart_tables.py

Ported from analysis/cycle/chart_tables.py (old table). Changes: rotating means not
`is_always_on`; the old calendar's `official_match` column has no v1 equivalent and was dropped
(the old script dropped it before writing too). The overlap column is `overlap` (the old `echo`).
"""
import numpy as np
import pandas as pd

from common import CHART_DATA, OUT, SHARED_CYCLE_HALLS, ay_label, cycle_position, load

# ---- echo by lag ----
detail = pd.read_csv(OUT / "lag_profile_detail.csv")
detail = detail[detail["group"].isin(["all", "official"])].copy()
detail["meal_group"] = np.where(detail["meal"] == "Breakfast", "Breakfast", "Lunch+Dinner")
detail["weighted"] = detail["overlap"] * detail["n_pairs"]  # so pooled means weight each pair equally


def pool(frame: pd.DataFrame, scope: str) -> pd.DataFrame:
    pooled = (frame.groupby(["group", "ay", "meal_group", "lag"])
              .agg(weighted=("weighted", "sum"), n_pairs=("n_pairs", "sum")).reset_index())
    pooled["overlap"] = (pooled["weighted"] / pooled["n_pairs"]).round(3)
    pooled["scope"] = scope
    return pooled.drop(columns="weighted")


echo = pd.concat([pool(detail, "all halls")] + [pool(group, hall) for hall, group in detail.groupby("hall")])
echo = echo[echo["n_pairs"] >= 10].rename(columns={"group": "source_group"})
echo["ay"] = echo["ay"].map(ay_label)
# The calendar cycle length in force for most of each year (Arrillaga's alone before 2024).
echo["cycle_length_in_force"] = echo["ay"].map({"AY21-22": 21, "AY22-23": 21, "AY23-24": 28, "AY24-25": 28,
                                                 "AY25-26": 35, "AY26-27": 35})
echo = echo[["source_group", "scope", "ay", "cycle_length_in_force", "meal_group", "lag", "overlap", "n_pairs"]]
echo.to_csv(CHART_DATA / "echo_by_lag.csv", index=False)
print("echo_by_lag", echo.shape)

# ---- regime timeline ----
pd.read_csv(OUT / "term_period.csv").to_csv(CHART_DATA / "regime_timeline.csv", index=False)

# ---- return intervals ----
gaps = pd.read_csv(OUT / "return_intervals.csv")
gaps = gaps[gaps["meal"].isin(["Lunch", "Dinner"]) & (gaps["gap_days"] <= 120)].copy()
gaps["hall_group"] = np.where(gaps["hall"].isin(SHARED_CYCLE_HALLS), "shared-cycle halls",
                              "looser halls (Lakeside, Ricker, Casper, EVGR)")
histogram = gaps.groupby(["ay", "hall_group", "gap_days"]).size().rename("n").reset_index()
histogram["share"] = (histogram["n"] / histogram.groupby(["ay", "hall_group"])["n"].transform("sum")).round(4)
histogram["ay"] = histogram["ay"].map(ay_label)
histogram.to_csv(CHART_DATA / "return_interval_hist.csv", index=False)
print("most common gap per year and hall group:")
print(histogram.loc[histogram.groupby(["ay", "hall_group"])["share"].idxmax(), ["ay", "hall_group", "gap_days", "share"]]
      .to_string(index=False))

# ---- cycle calendar ----
menu = load()
calendar = menu[menu["hall"].isin(["Arrillaga", "Wilbur", "Stern"]) & (menu["meal"] == "Dinner")
                & (menu["dt"] >= "2025-09-15") & ~menu["is_always_on"]].copy()
positions = {date: cycle_position(date) for date in calendar["dt"].unique()}
calendar["cycle_year"] = calendar["dt"].map(lambda date: positions[date][0] if positions[date] else None)
calendar["cycle_number"] = calendar["dt"].map(lambda date: positions[date][2] + 1 if positions[date] else None)
calendar["cycle_day"] = calendar["dt"].map(lambda date: positions[date][3] if positions[date] else None)
calendar["cycle_week"] = (calendar["cycle_day"] - 1) // 7 + 1
# Is the dish on the same cycle day at the same hall in the previous / next cycle?
listed = set(zip(calendar["hall"], calendar["cycle_year"], calendar["cycle_number"], calendar["cycle_day"],
                 calendar["dish_key"]))
calendar["in_previous_cycle"] = [(hall, year, number - 1, day, dish) in listed for hall, year, number, day, dish
                                 in zip(calendar["hall"], calendar["cycle_year"], calendar["cycle_number"],
                                        calendar["cycle_day"], calendar["dish_key"])]
calendar["in_next_cycle"] = [(hall, year, number + 1, day, dish) in listed for hall, year, number, day, dish
                             in zip(calendar["hall"], calendar["cycle_year"], calendar["cycle_number"],
                                    calendar["cycle_day"], calendar["dish_key"])]
calendar["date"] = calendar["dt"].dt.date
calendar = calendar[["hall", "meal", "date", "weekday", "cycle_year", "cycle_number", "cycle_week", "cycle_day",
                     "dish_name", "dish_key", "position", "in_previous_cycle", "in_next_cycle", "source"]]
calendar = calendar.sort_values(["hall", "date", "position"])
calendar.to_csv(CHART_DATA / "cycle_calendar.csv", index=False)
print("calendar", calendar.shape)
