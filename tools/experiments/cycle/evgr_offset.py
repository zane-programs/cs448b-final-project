"""Does EVGR run one day behind the other halls (academic year 2024-25)?

For each EVGR lunch or dinner service from 1 September 2024 to 30 June 2025, the Jaccard of its
rotating dishes with the same meal at five other halls k = -2 to +2 days away (k = other hall's
date minus EVGR's date, so k = -1 means EVGR serves what the other hall served the day before).
Separately for EVGR services taken from Stanfood and from an official source, because a
one-day offset in Stanfood alone would be a Stanfood dating problem, not a menu fact.

    uv run tools/experiments/cycle/evgr_offset.py

Ported from analysis/cycle/evgr_offset.py (old table). "official" is source_tier <= 2; in this
window and hall that means flammingfrost and kevintran.
"""
import pandas as pd

from common import jaccard, load, rotating_services

OTHER_HALLS = ["Arrillaga", "Wilbur", "Florence Moore", "Branner", "Stern"]

menu = load()
window = menu[menu["meal"].isin(["Lunch", "Dinner"]) & (menu["dt"] >= "2024-09-01") & (menu["dt"] <= "2025-06-30")]
rotating = rotating_services(window)
evgr_is_official = window[window["hall"] == "EVGR"].groupby(["meal", "dt"])["is_official"].first()

rows = []
for meal in ("Lunch", "Dinner"):
    evgr = rotating.get(("EVGR", meal), {})
    for hall in OTHER_HALLS:
        other = rotating.get((hall, meal), {})
        for date, dishes in evgr.items():
            evgr_source = "official" if evgr_is_official[(meal, date)] else "stanfood"
            for k in (-2, -1, 0, 1, 2):
                other_dishes = other.get(date + pd.Timedelta(days=k))
                if other_dishes is not None:
                    rows.append((evgr_source, hall, meal, k, jaccard(dishes, other_dishes)))
pairs = pd.DataFrame(rows, columns=["evgr_source", "hall", "meal", "k", "jaccard"])
print("k = other hall's date minus EVGR's date (k = -1: EVGR serves what the other hall served the day before)")
print(pairs.pivot_table(index=["evgr_source", "meal"], columns="k", values="jaccard", aggfunc="mean").round(3))
print("pairs:")
print(pairs.groupby(["evgr_source", "k"]).size().unstack())
