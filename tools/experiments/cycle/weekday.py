"""Do dishes keep to a day of the week?

(1) Weekday lock: for each rotating dish at a hall and meal in one academic year (at least 3
appearances), the share of its appearances on its most common weekday. Every cycle so far is a
whole number of weeks, so a dish that follows the cycle always lands on the same weekday.
(2) Weekly items, all dishes including always-on ones: a dish listed on at least 60% of one
weekday's services of a hall and meal in an academic year (at least 6 such services), and on at
most 10% of every other weekday's.

Writes weekday_lock.csv and weekly_items.csv, and prints the weekly items found in the most
hall-years.

    uv run tools/experiments/cycle/weekday.py

Ported from analysis/cycle/weekday.py (old table). The weekday is the v1 `weekday` column.
"""
import pandas as pd

from common import OUT, load

menu = load()

# (1) weekday lock of rotating dishes
rotating = menu[~menu["is_always_on"]]
by_dish = rotating.groupby(["hall", "meal", "ay", "dish_key"])["weekday"]
lock = pd.DataFrame({
    "n": by_dish.size(),
    "modal_weekday": by_dish.agg(lambda days: days.value_counts().index[0]),
    "modal_share": by_dish.agg(lambda days: days.value_counts().iloc[0] / len(days)),
})
lock = lock[lock["n"] >= 3].reset_index()
lock.to_csv(OUT / "weekday_lock.csv", index=False)
print(lock.groupby("ay").apply(lambda year: pd.Series({
    "dishes": len(year),
    "share_always_same_weekday": (year["modal_share"] == 1).mean(),
    "mean_modal_share": year["modal_share"].mean(),
}), include_groups=False).round(3))

# (2) weekly items
services_per_weekday = menu.groupby(["hall", "meal", "ay", "weekday"])["dt"].nunique()
services_listing = menu.groupby(["hall", "meal", "ay", "weekday", "dish_key"])["dt"].nunique()
share = (services_listing / services_per_weekday.reindex(services_listing.index.droplevel("dish_key")).values)
share = share.rename("share").reset_index()
share_by_weekday = share.pivot_table(index=["hall", "meal", "ay", "dish_key"], columns="weekday",
                                     values="share", fill_value=0)
services_table = services_per_weekday.unstack("weekday")

rows = []
for (hall, meal, year, dish), shares in share_by_weekday.iterrows():
    top_weekday = shares.idxmax()
    other_max = shares.drop(top_weekday).max()
    n_services = services_table.loc[(hall, meal, year), top_weekday]
    if shares[top_weekday] >= 0.6 and other_max <= 0.1 and n_services >= 6:
        rows.append(dict(hall=hall, meal=meal, ay=year, dish_key=dish, weekday=top_weekday,
                         share_on=round(shares[top_weekday], 2), share_other_max=round(other_max, 2),
                         n_weekday_services=int(n_services)))
weekly = pd.DataFrame(rows)
weekly.to_csv(OUT / "weekly_items.csv", index=False)
print("weekly items (hall x meal x year x dish):", len(weekly))

across = weekly.groupby(["dish_key", "meal", "weekday"]).agg(
    n_hall_years=("hall", "size"),
    halls=("hall", lambda halls: ",".join(sorted({hall[:4] for hall in halls}))),
    years=("ay", lambda years: ",".join(sorted({str(year) for year in years}))),
    share_on=("share_on", "mean"),
).reset_index()
pd.set_option("display.max_rows", 400)
print(across.sort_values("n_hall_years", ascending=False).head(60).to_string(index=False))
