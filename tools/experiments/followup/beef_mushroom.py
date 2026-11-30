"""Are ground-beef dishes blended with mushrooms, and has that changed?

Read from ingredient lists, so only where they exist: entree.today (Arrillaga, 2022-05 to
2024-12), the official-site scrapes of 2025 and February 2026, and the official site from
2026-09-15 (all halls). Ground-beef dishes are picked by name and ingredients (GROUND_NAME, with
plant, poultry and steak dishes left out); each serving's card is then sorted into: a beef and
mushroom blend, a mushroom seasoning only, mushroom as a separate ingredient, no mushroom, beef not
on the card at all, or a card too short to tell. "Vegetable soup base (contains ... mushroom ...)"
is removed first so that it does not count as a blend. Per period: the share of servings in each
class; per dish: its class by period, and the dishes whose class changed.

    uv run tools/experiments/followup/beef_mushroom.py

Writes data/build/experiments/followup/chart_data/beef_mushroom_by_period.csv and beef_mushroom_dish_examples.csv.

Ported from analysis/followup/beef_mushroom.py (old table). Changes of method:
- rows are in_default_scope (the old filter: service_validity ok, unknown hours or weekend
  breakfast); v1 has no forecast menus, which the old script did not drop.
- the period "Nov 2025 - Feb 2026 scrapes" keeps its dates and label, but on v1 it is empty, so
  it is not printed: its November 2025 week came from maleeka_sql, not a v1 source, and the one
  other day (deanbarrow, 2026-02-15) lists no ground-beef dish.
- "Spring 2025" has fewer servings: most of kevintran's May 2025 menus were captured before their
  day (forecasts), which v1 leaves out.
"""
import re

import numpy as np
import pandas as pd

from experiments.followup.common import CHART_DATA, menu

pd.set_option("display.width", 250)
pd.set_option("display.max_rows", 300)
pd.set_option("display.max_colwidth", 120)

GROUND_NAME = (r"burger|meatball|polpette|bolognese|ragu|lasagna|picadillo|kefted|kofta|kofte|meatloaf|taco|nacho|"
               r"chili(?! (?:glaze|lime|garlic|oil|crisp))|sloppy|keema|shepherd|cottage pie|salisbury|patty|giniling|empanada|"
               r"larb|laab|loco moco|hamburger|ground|moussaka|pastitsio|stuffed pepper|kibbeh|cevapi|gyro|smash")
# Names that are not ground beef: other cuts, plant stand-ins, other meats.
NOT_GROUND_BEEF = (r"carne asada|asada|barbacoa|birria|brisket|bulgogi|steak|plant|vegan|veggie|impossible|beyond|\"beef\"|"
                   r"crumble|lentil|black bean|tofu|mushroom bolognese|meatless|turkey|chicken|lamb(?! & beef)|pork(?!.*beef)")

BLEND = re.compile(
    r"beef[^,;\[\]]{0,25}(and|&|with) mushrooms?|beef,? mushroom blend|mushroom (and|&) beef|mushroom beef|"
    r"beef[^,;\(\)\[\]]{0,20}mushroom blend|ground beef with mushroom|beef patty with mushroom"
    r"|(meatball|meatloaf|patty|burger|kofta|kefted)[^\)\]]{0,25}(mix|blend)?\s*[\(\[][^\)\]]*\bbeef\b[^\)\]]*\bmushrooms?\b"
    r"|\bbeef\b[^,]{0,25}\(halal\),\s*mushrooms?,\s*(panko|bread|kofta|egg)"
    r"|^\s*(\[ ?halal ?\]\s*)?beef,\s*mushrooms?,\s*(meatloaf|panko|bread|egg)")
SEASONING = re.compile(r"mushroom (mix|seasoning|powder|extract)")
CLASSES = ["beef-mushroom blend", "mushroom seasoning only", "mushroom as separate ingredient", "no mushroom",
           "beef not on the card", "card too short to tell"]
PERIODS = ["2022-23 Arrillaga", "2023-24 Arrillaga", "Fall 2024 Arrillaga", "Spring 2025 (Mar/May scrapes)",
           "Nov 2025 – Feb 2026 scrapes", "Fall 2026 (all halls)"]


def strip_soup_base(text: str) -> str:
    """Remove "vegetable soup base (contains carrots, mushroom, celery)" and similar: not a blend."""
    return re.sub(r"(vegetable|veggie|mushroom|beef[- ]style vegetable) (soup )?base\s*[\(\[][^\)\]]*[\)\]]", " ", text)


def classify(ingredients) -> str:
    """The mushroom class of one ingredient card (one of CLASSES)."""
    text = strip_soup_base((ingredients or "").lower())
    items = [item for item in re.split(r",(?![^\(\[]*[\)\]])", text) if item.strip()]  # top-level commas only
    if BLEND.search(text):
        return "beef-mushroom blend"
    if not re.search(r"\bbeef\b|meatball|\bmeat\b|ground chuck|patty|chuck", text):
        return "beef not on the card"
    if len(items) <= 2 and "mushroom" not in text:
        return "card too short to tell"
    if SEASONING.search(text) and not re.search(r"\bmushrooms?\b(?! (mix|seasoning|powder|extract))", text):
        return "mushroom seasoning only"
    if re.search(r"\bmushrooms?\b", text):
        return "mushroom as separate ingredient"
    return "no mushroom"


rows = menu("in_default_scope AND ingredients IS NOT NULL AND trim(ingredients) <> ''")
rows["date"] = rows["dt"].dt.strftime("%Y-%m-%d")
lowered = rows["ingredients"].str.lower()
is_beef = lowered.str.contains(r"\bbeef\b|ground chuck", regex=True) | rows["dish_key"].str.contains(r"\bbeef\b|burger|meatball|bolognese", regex=True)
ground = rows[is_beef
              & (rows["dish_key"].str.contains(GROUND_NAME, regex=True) | lowered.str.contains("ground beef"))
              & ~rows["dish_key"].str.contains(NOT_GROUND_BEEF, regex=True)
              & ~lowered.str.contains(r"plant[- ]based|plant[- ]forward|impossible|beyond|crumbles", regex=True)].copy()
# Buns, sauces, seasonings, bars and stations are not dishes, except a bolognese or ragu sauce.
ground = ground[~ground["dish_key"].str.contains(r"\bbun\b$|sauce$|condiment|seasoning|bar$|station", regex=True)
                | ground["dish_key"].str.contains("bolognese|ragu", regex=True)]
ground["cls"] = ground["ingredients"].map(classify)
from_entree_today = ground["source"].eq("entree_today")
ground["period"] = np.select(
    [from_entree_today & (ground["date"] < "2023-08-01"), from_entree_today & (ground["date"] < "2024-08-01"), from_entree_today,
     ground["date"].between("2025-01-01", "2025-06-30"), ground["date"].between("2025-07-01", "2026-08-31"), ground["date"] >= "2026-09-01"],
    PERIODS, "other")

counts = ground.groupby(["period", "cls"]).size().unstack(fill_value=0).reindex(columns=CLASSES, fill_value=0)
counts["servings"] = counts.sum(axis=1)
counts["dishes"] = ground.groupby("period")["dish_key"].nunique()
share = counts[CLASSES].div(counts["servings"], axis=0).round(3)
share["servings"] = counts["servings"]
share["dishes"] = counts["dishes"]
share = share.reindex([period for period in PERIODS if period in share.index])
print("== ground-beef dish-servings by mushroom treatment (share)")
print(share.to_string())
readable = counts[CLASSES[:4]]
print("\n== same, excluding cards too short to tell")
print(readable.div(readable.sum(axis=1), axis=0).round(3).reindex(share.index).to_string())
share.reset_index().rename(columns={"index": "period"}).to_csv(CHART_DATA / "beef_mushroom_by_period.csv", index=False)

print("\n== per dish: classification by period (servings)")
per_dish = ground.groupby(["dish_key", "period", "cls"]).size().reset_index(name="n")
by_period = per_dish.pivot_table(index="dish_key", columns="period", values="cls", aggfunc=lambda classes: "/".join(sorted(set(classes))))
by_period = by_period.reindex(columns=[period for period in PERIODS if period in by_period.columns])
by_period["servings"] = ground.groupby("dish_key").size()
print(by_period.sort_values("servings", ascending=False).head(45).fillna("").to_string())
examples = (ground.sort_values("date").groupby(["dish_key", "cls"])
            .agg(first=("date", "min"), last=("date", "max"), n=("date", "size"), example=("ingredients", "first")).reset_index())
examples.to_csv(CHART_DATA / "beef_mushroom_dish_examples.csv", index=False)

# The same dish whose recipe changed over time: runs of one class, in date order.
print("\n== dishes whose classification changed between periods")
changed = per_dish.groupby("dish_key")["cls"].nunique()
for key in changed[changed > 1].index:
    dish_rows = ground[ground["dish_key"] == key].sort_values("date")
    run_id = (dish_rows["cls"] != dish_rows["cls"].shift()).cumsum()
    runs = dish_rows.groupby(run_id).agg(cls=("cls", "first"), first=("date", "min"), last=("date", "max"), n=("date", "size"))
    print(f"  {key}: " + " -> ".join(f"{run.cls} ({run.first}..{run.last}, n={run.n})" for run in runs.itertuples()))
    for cls in runs["cls"].unique():
        print(f"      [{cls}] {dish_rows[dish_rows['cls'] == cls]['ingredients'].iloc[0][:150]}")
