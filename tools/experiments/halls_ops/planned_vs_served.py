"""How do menus change between their first publication (up to six days ahead) and the day itself?

Each of three archives of the official R&DE menu site is compared with itself:
  A. the project's collector: every capture, as parse_captures.py re-parsed them (one per service
     and collection day; lead = service date - collection date, 0 to 6). The served ("final")
     menu is the capture made on the day itself (lead 0; from 2026-11-03 it is refreshed late in
     the evening). A service never captured on its own day is left out, as v1 leaves forecasts out.
  B. NeilMin's scraper's git history, recovered/menu_revisions.csv.gz (2026-09-15 to 11-28, about
     four scrapes a day). The final menu is its last scrape of the day.
  C. matmat202's snapshots, recovered/site_snapshots_all.csv.gz (43 commits, 2026-10-17 to 11-07),
     as a cross-check. matmat202 is not a v1 source (agents/data-pipeline.md §3.1); its file is
     read here only for this comparison.
B and C are not in the repository (extra_input; tools/experiments/halls_ops/README.md).
Dishes are compared by the v1 dish key; placeholder names (the v1 rule) and the site's
"Dining Hall Closed" notice are left out.

    uv run tools/experiments/halls_ops/planned_vs_served.py      (after parse_captures.py)

Writes, in data/build/experiments/halls_ops/:
    _lead_compare.parquet   one row per archive x service x lead: the menu at that lead against the final one
    _swaps_lead6.csv        each dish added or removed between lead 6 and the final menu
    chart_data/planned_vs_served_curve.csv, chart_data/planned_vs_served_example_swaps.csv

Ported from analysis/halls_ops/planned_vs_served.py (old table). Changes: dish keys, hall names and
the placeholder rule are v1's (the closed notice is dropped by name); the collector is named
`collector`; the collector's captures run to a later date than in the old run.
"""
import re

import pandas as pd

from common import canonical_hall, chart_output, dish_key, extra_input, is_placeholder_name, jaccard, output, wide_display

wide_display()
NEILMIN = "external-datasets/NeilMin__better-stanford-dining-menu/recovered/menu_revisions.csv.gz"
MATMAT = "external-datasets/matmat202__stanford-dining-menus/recovered/site_snapshots_all.csv.gz"
KEY = ["date", "hall", "meal"]

# The first date with a full six days of earlier captures in each archive (collector: first run
# 2026-11-01; NeilMin: 2026-09-15; matmat202: 2026-10-17).
FULL_WINDOW_FROM = {"collector": "2026-11-07", "neilmin": "2026-09-21", "matmat202": "2026-10-23"}

# A rough dish category from words in the name, the script's own, used only to compare the mix
# of swapped dishes with the mix of all served dishes. The first matching category wins.
DISH_CATEGORIES = [
    ("dessert", r"cake|cookie|brownie|pie\b|tart|pudding|crisp|cobbler|bar\b|blondie|cupcake|mousse|churro|donut|"
                r"muffin|dessert|cheesecake|sundae|parfait"),
    ("soup", r"soup|chowder|bisque|stew|pozole|congee|ramen|pho\b"),
    ("seafood", r"salmon|fish|cod\b|tilapia|shrimp|tuna|pollock|halibut|mahi|seafood|crab|catfish|scallop|basa|rockfish"),
    ("beef/pork/lamb", r"beef|steak|brisket|pork|bacon|ham\b|carnitas|lamb|chorizo|sausage|meatball|burger|pastrami|"
                       r"short rib|bulgogi|char siu|carne"),
    ("poultry", r"chicken|turkey|duck|wings?\b|pollo"),
    ("plant protein", r"tofu|tempeh|seitan|beyond|impossible|falafel|lentil|chickpea|bean|garbanzo|edamame|"
                      r"plant-based|vegan "),
    ("starch/grain", r"rice|pasta|noodle|potato|fries|bread|roll\b|quinoa|couscous|polenta|grits|tortilla|naan|pilaf|"
                     r"orzo|farro|mac\b|macaroni|bun\b"),
    ("vegetable", r"broccoli|carrot|green bean|cauliflower|squash|zucchini|spinach|kale|vegetable|veggie|salad|"
                  r"asparagus|brussels|cabbage|corn\b|peas\b|eggplant|bok choy|greens|mushroom|beet|slaw"),
    ("breakfast", r"egg|pancake|waffle|french toast|oatmeal|oats|granola|hash|biscuit|frittata|omelet|scramble|yogurt"),
]


def category(name: str) -> str:
    for label, pattern in DISH_CATEGORIES:
        if re.search(pattern, name.lower()):
            return label
    return "other"


def compare_with_final(earlier: pd.DataFrame, final: pd.DataFrame, archive: str) -> pd.DataFrame:
    """earlier: one row per service and lead with its dish set (`dishes`) and whether a menu was
    listed (`present`); final: one row per service, the same columns without the lead.
    Returns one row per service and lead: the menu at that lead against the final one."""
    both = earlier.merge(final, on=KEY, suffixes=("_then", "_final"))
    rows = []
    for r in both.itertuples():
        then, served = r.dishes_then, r.dishes_final
        rows.append({
            "source": archive, "date": r.date, "hall": r.hall, "meal": r.meal, "lead": int(r.lead),
            "present_then": r.present_then, "present_final": r.present_final,
            "n_then": len(then), "n_final": len(served), "identical": then == served,
            "jaccard": jaccard(then, served) if (then or served) else 1.0,
            "n_added": len(served - then), "n_removed": len(then - served),
            "added": "|".join(sorted(served - then)), "removed": "|".join(sorted(then - served)),
        })
    compared = pd.DataFrame(rows)
    compared["full_window"] = compared.date >= FULL_WINDOW_FROM[archive]
    return compared


# ------------------------------------------------------------------ A. the collector's captures
meta = pd.read_parquet(output("_captures_meta.parquet"))
items = pd.read_parquet(output("_captures_items.parquet"))
# v1 files the site's Brunch slot under Lunch (pipeline.common.MEAL_LABELS). The Brunch slot is
# empty in practice, so joining the two slots' dishes changes nothing.
meta["meal"] = meta.slot.replace({"Brunch": "Lunch"})
items["meal"] = items.slot.replace({"Brunch": "Lunch"})
items = items[~items.name.map(is_placeholder_name)].copy()
items["dish_key"] = items.name.map(dish_key)
capture_dishes = items.groupby(KEY + ["collected"]).dish_key.agg(frozenset)

captures = meta.groupby(KEY + ["collected"]).agg(any_ok=("status", lambda s: (s == "ok").any())).reset_index()
captures["dishes"] = [capture_dishes.get((r.date, r.hall, r.meal, r.collected), frozenset()) for r in captures.itertuples()]
captures["present"] = captures.any_ok & (captures.dishes.map(len) > 0)
captures["lead"] = (pd.to_datetime(captures.date) - pd.to_datetime(captures.collected)).dt.days
captures = captures[captures.lead.between(0, 6)]

collector_final = captures[captures.lead == 0][KEY + ["dishes", "present"]]
collector = compare_with_final(captures[captures.lead > 0][KEY + ["lead", "dishes", "present"]], collector_final, "collector")

# ------------------------------------------------------------------ B. NeilMin's revisions
revisions = pd.read_csv(extra_input(NEILMIN))
revisions["hall"] = revisions.hall.map(canonical_hall)
revisions = revisions[~revisions.dish.map(is_placeholder_name)].copy()
revisions["dish_key"] = revisions.dish.map(dish_key)
for column in ["first_seen_version", "last_seen_version"]:
    revisions[column] = pd.to_datetime(revisions[column], utc=True, format="mixed").dt.tz_convert("America/Los_Angeles")

neilmin_earlier, neilmin_final = [], []
for date, day in revisions.groupby("date"):
    service_day = pd.Timestamp(date)
    versions = sorted(set(day.first_seen_version) | set(day.last_seen_version))
    services = list(day[["hall", "meal"]].drop_duplicates().itertuples(index=False))
    for lead in range(0, 7):
        # the last version committed on or before the (Pacific) day `lead` days before the service
        before = [v for v in versions if v.tz_localize(None).normalize() <= service_day - pd.Timedelta(days=lead)]
        if not before:
            continue
        version = before[-1]
        current = day[(day.first_seen_version <= version) & (day.last_seen_version >= version)]
        current_sets = current.groupby(["hall", "meal"]).dish_key.agg(frozenset)
        for hall, meal in services:
            dishes = current_sets.get((hall, meal), frozenset())
            neilmin_earlier.append({"date": date, "hall": hall, "meal": meal, "lead": lead, "dishes": dishes,
                                    "present": len(dishes) > 0})
    final_sets = day[day.in_final].groupby(["hall", "meal"]).dish_key.agg(frozenset)
    for hall, meal in services:
        dishes = final_sets.get((hall, meal), frozenset())
        neilmin_final.append({"date": date, "hall": hall, "meal": meal, "dishes": dishes, "present": len(dishes) > 0})
neilmin_all = compare_with_final(pd.DataFrame(neilmin_earlier), pd.DataFrame(neilmin_final), "neilmin")
# Lead 0 is NeilMin's morning-of version; its final file is its last scrape, often 16-23h on the day.
neilmin_same_day = neilmin_all[neilmin_all.lead == 0]
neilmin = neilmin_all[neilmin_all.lead > 0]

# ------------------------------------------------------------------ C. matmat202's snapshots
snapshots = pd.read_csv(extra_input(MATMAT))
snapshots = snapshots[~snapshots.dish.astype(str).map(is_placeholder_name)].copy()
snapshots["dish_key"] = snapshots.dish.map(dish_key)
snapshots["hall"] = snapshots.hall.map(canonical_hall)
snapshots["meal"] = snapshots.meal.replace({"Brunch": "Lunch"})
snapshots["scraped"] = pd.to_datetime(snapshots.scraped_at, utc=True, format="mixed").dt.tz_convert("America/Los_Angeles")
snapshots["lead"] = (pd.to_datetime(snapshots.date) - snapshots.scraped.dt.tz_localize(None).dt.normalize()).dt.days

matmat_earlier, matmat_final = [], []
for (date, hall, meal), service in snapshots.groupby(KEY):
    by_snapshot = service.groupby("scraped").dish_key.agg(frozenset).sort_index()
    lead_of_snapshot = service.groupby("scraped").lead.first().sort_index()
    for lead in range(0, 7):
        # the latest snapshot taken at least `lead` days before the service
        eligible = lead_of_snapshot[lead_of_snapshot >= lead]
        if eligible.empty:
            continue
        matmat_earlier.append({"date": date, "hall": hall, "meal": meal, "lead": lead,
                               "dishes": by_snapshot[eligible.index[-1]], "present": True})
    matmat_final.append({"date": date, "hall": hall, "meal": meal, "dishes": by_snapshot.iloc[-1], "present": True})
matmat = compare_with_final(pd.DataFrame(matmat_earlier), pd.DataFrame(matmat_final), "matmat202")
matmat = matmat[matmat.lead > 0]

# ------------------------------------------------------------------ summaries
compared = pd.concat([collector, neilmin, matmat], ignore_index=True)
compared.to_parquet(output("_lead_compare.parquet"), index=False)
listed_both = compared[compared.present_then & compared.present_final & compared.full_window]

curve = listed_both.groupby(["source", "lead"]).agg(
    n_services=("date", "size"), share_identical=("identical", "mean"), mean_jaccard=("jaccard", "mean"),
    mean_added=("n_added", "mean"), mean_removed=("n_removed", "mean"), mean_n_final=("n_final", "mean")).round(3)
print("=== Curve: menu at lead k vs the final menu (services listed at both; dates with a full 6-day window)")
print(curve.to_string())
print("\nShare identical by meal (collector):")
print(listed_both[listed_both.source == "collector"].groupby(["meal", "lead"]).identical.mean().unstack("lead").round(2))
print("\nBy hall at lead 6 and 1 (collector and NeilMin pooled):")
pooled = listed_both[listed_both.source.isin(["collector", "neilmin"]) & listed_both.lead.isin([1, 6])]
print(pooled.groupby(["hall", "lead"]).agg(identical=("identical", "mean"), n=("date", "size"),
                                           added=("n_added", "mean")).unstack("lead").round(2))

collector_window = compared[(compared.source == "collector") & compared.full_window & compared.present_final]
lead_one = collector_window[collector_window.lead == 1]
print("\nCollector: share of services whose lead-1 menu differs from the final:",
      round((~lead_one.identical).mean(), 3), "n =", len(lead_one))

in_window = compared[compared.full_window]
pulled = in_window[in_window.present_then & ~in_window.present_final]
added_late = in_window[~in_window.present_then & in_window.present_final]
print("\nWhole services listed at lead k but absent from the final menu (pulled):")
print(pulled.groupby(["source", "lead"]).size().unstack("lead"))
print(pulled[pulled.source != "matmat202"].drop_duplicates(["source"] + KEY)
      [["source", "date", "hall", "meal", "lead", "n_then"]].sort_values("date").to_string())
print("\nWhole services absent at lead k but present in the final menu (added late):")
print(added_late.groupby(["source", "lead"]).size().unstack("lead"))
curve.reset_index().to_csv(chart_output("planned_vs_served_curve.csv"), index=False)

# ------------------------------------------------------------------ which dishes are swapped
# Lead 6 against the final menu, collector and NeilMin, services listed at both.
lead_six = listed_both[listed_both.source.isin(["collector", "neilmin"]) & (listed_both.lead == 6)]
swaps = []
for r in lead_six.itertuples():
    for dish in filter(None, r.added.split("|")):
        swaps.append((r.source, r.date, r.hall, r.meal, "added", dish))
    for dish in filter(None, r.removed.split("|")):
        swaps.append((r.source, r.date, r.hall, r.meal, "removed", dish))
swaps = pd.DataFrame(swaps, columns=["source", "date", "hall", "meal", "direction", "dish"])
swaps["category"] = swaps.dish.map(category)
# The baseline: the category mix of every dish on the collector's final menus.
served_dishes = pd.Series([dish for dishes in collector_final.dishes for dish in dishes])
baseline = served_dishes.map(category).value_counts(normalize=True).rename("share_all_final")
mix = swaps.groupby("direction").category.value_counts(normalize=True).unstack("direction").join(baseline).round(3)
print("\nCategory mix of swapped dishes (lead 6 -> final) vs all served dishes (collector finals):")
print(mix.sort_values("share_all_final", ascending=False))
print("n swaps:", swaps.direction.value_counts().to_dict())

one_for_one = lead_six[(lead_six.n_added == 1) & (lead_six.n_removed == 1)]
one_for_one = one_for_one.assign(category_removed=one_for_one.removed.map(category),
                                 category_added=one_for_one.added.map(category))
print("\n1-for-1 swaps:", len(one_for_one), " same category share:",
      round((one_for_one.category_removed == one_for_one.category_added).mean(), 3))
print(one_for_one[["source", "date", "hall", "meal", "removed", "added"]]
      .sample(min(40, len(one_for_one)), random_state=1).sort_values("date").to_string())
print("\nMost often planned then dropped (lead 6 -> final):")
print(swaps[swaps.direction == "removed"].dish.value_counts().head(25))
print("\nMost often added late:")
print(swaps[swaps.direction == "added"].dish.value_counts().head(25))
swaps.to_csv(output("_swaps_lead6.csv"), index=False)
examples = one_for_one[one_for_one.category_removed != "other"].sort_values("date")
examples[["source", "date", "hall", "meal", "removed", "added", "category_removed", "category_added"]].to_csv(
    chart_output("planned_vs_served_example_swaps.csv"), index=False)

# ------------------------------------------------------------------ changes on the last day
changed_overnight = lead_one[lead_one.present_then & ~lead_one.identical]
print("\nCollector: services changed between the evening before (lead 1) and the final capture:",
      len(changed_overnight), "of", lead_one.present_then.sum())
print(changed_overnight.sort_values("n_added", ascending=False)
      [["date", "hall", "meal", "n_then", "n_final", "removed", "added"]].head(25).to_string())
morning = neilmin_same_day[neilmin_same_day.present_then & neilmin_same_day.present_final]
print("\nNeilMin: morning-of version vs its final file the same day: identical share",
      round(morning.identical.mean(), 3), "n", len(morning))
print(morning[~morning.identical].sort_values("n_added", ascending=False)
      [["date", "hall", "meal", "removed", "added"]].head(15).to_string())
