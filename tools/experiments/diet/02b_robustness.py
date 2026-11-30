"""How robust are the "real choice" numbers of 02_choice.py?

Re-counts rotating vegan, vegetarian, gluten-free and GF + dairy-free entrees per lunch and dinner
when the standing-staple threshold changes (20%, 30%, 50%, never), on weekdays only, at weekend
brunch and dinner, and in the March 2025 official scrape; then names the weekday dinners with no
rotating vegan entree and the most rotating entrees.

    uv run tools/experiments/diet/02b_robustness.py

Prints only.

Ported from analysis/diet/02b_robustness.py (old table). Changes: the threshold is passed to
common.mark_standing() instead of being set as a global; services are the v1 default scope. The
old script also ran the November 2025 scrape (maleeka_sql); that source is not in v1, so that line
is not reproduced. kevintran (May 2025) is not used either: it publishes no vegan tags.
"""
import pandas as pd

from experiments.diet.common import (BREAK, OFFICIAL_2026, add_flags, add_roles, mark_standing, menu)

pd.set_option("display.width", 250)
pd.set_option("display.max_colwidth", 200)
SERVICE = ["date", "weekday", "hall", "meal"]


def load(where: str) -> pd.DataFrame:
    """Rows of the default scope that match `where`, with roles and restriction flags."""
    rows = add_flags(add_roles(menu(f"in_default_scope AND ({where})")))
    rows["date"] = rows["dt"].dt.strftime("%Y-%m-%d")
    rows["gf_df"] = rows["gluten_free"] & rows["dairy_free"]
    return rows


def services(rows: pd.DataFrame, threshold: float) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Per lunch/dinner service outside the break: all rows (n), rotating entrees (rot), and the
    rotating entrees each restriction leaves. Standing staples are found on all the rows given."""
    rows = mark_standing(rows, threshold)
    rows = rows[~rows["date"].between(*BREAK) & rows["meal"].isin(["Lunch", "Dinner"])]
    rotating = rows[rows["entree_kind"] == "rotating"]
    counts = rows.groupby(SERVICE).size().rename("n").to_frame()
    counts["rot"] = rotating.groupby(SERVICE).size()
    for restriction in ["vegan", "vegetarian", "gf_df", "gluten_free"]:
        counts[restriction] = rotating.groupby(SERVICE)[restriction].sum()
    return counts.fillna(0).reset_index(), rows


def summarise(counts: pd.DataFrame, label: str) -> None:
    print(f"{label:45s} n={len(counts):5d} rot med {counts.rot.median():.0f} mean {counts.rot.mean():.2f} | "
          f"vegan mean {counts.vegan.mean():.2f} med {counts.vegan.median():.0f} "
          f"zero {(counts.vegan == 0).mean():.2f} <=1 {(counts.vegan <= 1).mean():.2f} | "
          f"GF+DF mean {counts.gf_df.mean():.2f} zero {(counts.gf_df == 0).mean():.2f} <=1 {(counts.gf_df <= 1).mean():.2f}")


official = load(OFFICIAL_2026)
for threshold in [0.2, 0.3, 0.5, 1.01]:  # 1.01: nothing is standing, every entree is rotating
    counts, _ = services(official, threshold)
    summarise(counts, f"official 2026, standing >= {threshold}")

counts, rows = services(official, 0.30)
weekdays = counts[~counts.weekday.isin(["Saturday", "Sunday"])]
summarise(weekdays, "official 2026 weekdays only")
summarise(counts[counts.weekday.isin(["Saturday", "Sunday"]) & (counts.meal == "Lunch")], "official 2026 weekend lunch (=brunch)")
summarise(counts[counts.weekday.isin(["Saturday", "Sunday"]) & (counts.meal == "Dinner")], "official 2026 weekend dinner")

march_2025, _ = services(load("source = 'flammingfrost'"), 0.30)
summarise(march_2025, "flammingfrost (March 2025)")
print("maleeka_sql (November 2025): not a v1 source, not reproduced")

print("\nweekday L/D: share of services with ZERO rotating vegan entree, by hall:",
      weekdays.assign(zero=weekdays.vegan == 0).groupby("hall").zero.mean().round(2).to_dict())
print("weekday L/D: mean rotating vegan entrees by hall:", weekdays.groupby("hall").vegan.mean().round(2).to_dict())
print("weekday L/D: share ZERO rotating GF+DF entree by hall:",
      weekdays.assign(zero=weekdays.gf_df == 0).groupby("hall").zero.mean().round(2).to_dict())
print("weekday vegan zero-share by weekday:", weekdays.assign(zero=weekdays.vegan == 0).groupby("weekday").zero.mean().round(2).to_dict())

# Named examples: weekday dinners with no rotating vegan entree, most rotating entrees first.
examples = weekdays[(weekdays.vegan == 0) & (weekdays.meal == "Dinner")].sort_values(["rot", "date", "hall"], ascending=[False, True, True]).head(8)
for example in examples.itertuples():
    meal = rows[(rows.date == example.date) & (rows.hall == example.hall) & (rows.meal == example.meal)]
    rotating = meal[meal.entree_kind == "rotating"]
    vegan_items = meal[meal.vegan & (meal.role != "placeholder")]
    print(f"\n{example.date} {example.weekday} {example.hall} {example.meal}: rotating entrees = {list(rotating.dish_name)}; "
          f"vegan items = {list(vegan_items.dish_name)}")
