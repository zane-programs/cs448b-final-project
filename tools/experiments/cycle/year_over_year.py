"""Is fall 2026's cycle a revised copy of fall 2025's, aligned on the same cycle day?

Both 35-day cycles start on a mid-September Monday, 52 weeks (364 days) apart. For each service
from 15 September to 28 November 2026, the share of its rotating lunch or dinner dishes that the
same hall and meal served 364 days earlier, against control lags (329 and 399 = 364 -/+ 35 days,
357 and 371 = -/+ one week). "exact" compares dish names; "fuzzy" counts a dish as served when an
earlier dish shares at least half of its content words (Jaccard of the word sets >= 0.5), which
catches renamed versions of the same dish.

Writes year_over_year.csv (one row per service and lag).

    uv run tools/experiments/cycle/year_over_year.py

Ported from analysis/cycle/year_over_year.py (old table).
"""
import re

import numpy as np
import pandas as pd

from common import OUT, load, overlap_share, rotating_services

LAGS = (329, 357, 364, 371, 399)
# Words that say little about which dish it is.
STOP_WORDS = {"with", "and", "the", "of", "in", "style", "a", "&", "on", "de", "al", "plant", "based", "forward", "vegan"}


def content_words(dish_key: str) -> frozenset:
    return frozenset(word for word in re.findall(r"[a-zà-ÿ]+", dish_key.lower())
                     if word not in STOP_WORDS and len(word) > 2)


def fuzzy_overlap(dishes: frozenset, earlier: frozenset) -> float:
    """Share of `dishes` that have a dish in `earlier` sharing at least half their content words."""
    if not dishes:
        return np.nan
    earlier_words = [content_words(dish) for dish in earlier]
    found = 0
    for dish in dishes:
        words = content_words(dish)
        if any(words and other and len(words & other) / len(words | other) >= 0.5 for other in earlier_words):
            found += 1
    return found / len(dishes)


menu = load()
rotating = rotating_services(menu[menu["meal"].isin(["Lunch", "Dinner"])])

rows = []
for (hall, meal), by_date in rotating.items():
    for date, dishes in by_date.items():
        if not (pd.Timestamp("2026-09-15") <= date <= pd.Timestamp("2026-11-28")):
            continue
        for lag in LAGS:
            earlier = by_date.get(date - pd.Timedelta(days=lag))
            if earlier is None:
                continue
            rows.append(dict(hall=hall, meal=meal, date=date.date(), lag=lag,
                             exact=overlap_share(dishes, earlier), fuzzy=fuzzy_overlap(dishes, earlier)))
pairs = pd.DataFrame(rows)
pairs.to_csv(OUT / "year_over_year.csv", index=False)

print(pairs.groupby("lag")[["exact", "fuzzy"]].mean().round(3).assign(n=pairs.groupby("lag").size()))
print(pairs[pairs["lag"] == 364].groupby("hall")[["exact", "fuzzy"]].mean().round(2))
# On the services that have all three of lags 357, 364 and 371: how often does 364 beat both?
paired = pairs[pairs["lag"].isin([357, 364, 371])].pivot_table(index=["hall", "meal", "date"], columns="lag",
                                                               values="fuzzy").dropna()
wins = ((paired[364] > paired[357]) & (paired[364] > paired[371])).mean()
print("services with all 3 lags:", len(paired), "share where 364 beats both controls:", round(wins, 3))
