"""Single numbers and named examples from this folder's outputs, gathered in one place to check.

  - Return gaps of rotating lunch and dinner dishes (up to 120 days) from academic year 2025-26 on:
    share exactly 35 days, a multiple of 35, a multiple of 7, and 1 day; at the shared-cycle halls
    and at the others. For 2023-24 and 2024-25 (shared-cycle halls): share exactly 28 and 21.
  - Weekday lock, 2025-26, shared-cycle halls, rotating lunch and dinner dishes with at least 3
    appearances: share always on the same weekday, and share on it at least 80% of the time.
  - The dates of a few named dishes, the weekday share of a few breakfast dishes, and Arrillaga's
    lunch and dinner on Thanksgiving 2025 and 2026 and a week before each.

Run return_intervals.py and weekday.py first.

    uv run tools/experiments/cycle/key_numbers.py

Ported from analysis/cycle/key_numbers.py (old table). Change: the Thanksgiving menus print lunch
and dinner separately, each in listed order; the old script printed the first 12 rows of both.
"""
import pandas as pd

from common import OUT, SHARED_CYCLE_HALLS, load

gaps = pd.read_csv(OUT / "return_intervals.csv")
gaps = gaps[gaps["meal"].isin(["Lunch", "Dinner"]) & (gaps["gap_days"] <= 120)]
shared = gaps["hall"].isin(SHARED_CYCLE_HALLS)


def gap_shares(frame: pd.DataFrame) -> str:
    gap = frame["gap_days"]
    return (f"n {len(frame)} | exactly 35: {(gap == 35).mean():.3f} | multiple of 35: {(gap % 35 == 0).mean():.3f}"
            f" | multiple of 7: {(gap % 7 == 0).mean():.3f} | 1 day: {(gap == 1).mean():.3f}")


print("shared-cycle halls, AY25-26 on:", gap_shares(gaps[shared & (gaps["ay"] >= 2025)]))
print("other halls, AY25-26 on:      ", gap_shares(gaps[~shared & (gaps["ay"] >= 2025)]))
for year in (2023, 2024):
    in_year = gaps[shared & (gaps["ay"] == year)]
    print(year, "shared-cycle halls: exactly 28:", round((in_year["gap_days"] == 28).mean(), 3),
          "exactly 21:", round((in_year["gap_days"] == 21).mean(), 3))

lock = pd.read_csv(OUT / "weekday_lock.csv")
lock = lock[lock["hall"].isin(SHARED_CYCLE_HALLS) & (lock["ay"] == 2025) & lock["meal"].isin(["Lunch", "Dinner"])]
print("AY25-26 shared-cycle halls, rotating lunch and dinner dishes (>= 3 appearances):", len(lock),
      "| always the same weekday:", round((lock["modal_share"] == 1).mean(), 3),
      "| at least 80%:", round((lock["modal_share"] >= 0.8).mean(), 3))

menu = load()

for dish, hall, meal in [("harissa braised chicken", "Arrillaga", "Dinner"),
                         ("thai lemongrass chicken curry", "Arrillaga", "Dinner"),
                         ("butter chicken", "Arrillaga", "Lunch"),
                         ("beef bulgogi flomo", "Florence Moore", "Dinner"),
                         ("chicken parmesan", "Ricker", "Dinner")]:
    rows = menu[(menu["dish_key"] == dish) & (menu["hall"] == hall) & (menu["meal"] == meal)]
    dates = sorted(set(rows["dt"]))[-12:]
    print(f"{dish} @ {hall} {meal}:", ", ".join(f"{date.date()}({date.day_name()[:3]})" for date in dates))

fried_rice = menu[(menu["dish_key"] == "breakfast fried rice") & (menu["meal"] == "Breakfast")]
print("breakfast fried rice: appearances", len(fried_rice),
      "| on Tuesday", round((fried_rice["weekday"] == "Tuesday").mean(), 3),
      "| halls", fried_rice["hall"].nunique(), "| from", fried_rice["dt"].min().date(), "to", fried_rice["dt"].max().date())
one_per_date = fried_rice.drop_duplicates("dt")
print("  distinct dates", len(one_per_date), "| Tuesday share", round((one_per_date["weekday"] == "Tuesday").mean(), 3))
for dish in ["pasta pesto", "chilaquiles with roasted tomato salsa", "breakfast burrito", "breakfast taco bar"]:
    rows = menu[menu["dish_key"] == dish]
    weekday_share = rows["weekday"].value_counts(normalize=True)
    print(dish, "| appearances", len(rows), "| most common weekday", weekday_share.index[0],
          round(weekday_share.iloc[0], 3), "| from", rows["dt"].min().date(), "to", rows["dt"].max().date())

for date in ["2025-11-27", "2026-11-26", "2025-11-20", "2026-11-19"]:
    for meal in ("Lunch", "Dinner"):
        service = menu[(menu["dt"] == date) & (menu["hall"] == "Arrillaga") & (menu["meal"] == meal)]
        print(date, meal, "|", "; ".join(service.sort_values("position")["dish_name"].head(12)) or "(not in scope)")
