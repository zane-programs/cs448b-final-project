"""Helpers shared by the scripts in this folder: the menu-cycle experiments.

Most scripts here compare the "rotating" dishes of two services: the dishes of a service that are
not always-on. Always-on dishes (station items and staples, `is_always_on` on the menu view) are
listed on most days, so leaving them in would make any two days look alike.

Run a script from the repository root, for example

    uv run tools/experiments/cycle/lag_profile.py

Robustness check: with CYCLE_SCHEDULED_ONLY=1 every script keeps only the services the hall
schedule positively lists (schedule_status = 'scheduled', so not 'unknown' and not
'weekend_breakfast') and writes to data/build/experiments/cycle/scheduled_only/ instead. The old
scripts had the same switch (CYCLE_VALID=ok, which kept only services inside published hours).

Ported from analysis/cycle/common.py (old table). Changes of method:
- "staple" is the v1 column `is_always_on` (at least 20 services in the hall, term and meal, and
  listed on at least half). The old rule was "listed on at least half of the services of the
  hall, meal, academic year and quarter", with no minimum number of services. The quarters had
  the same boundaries as the v1 `term`, except that the old blocks split each summer at 1 August.
- "official" is `source_tier <= 2`: the official site (tier 1) or entree.today, which archives
  the official menus (tier 2). The old hand-written set of official sources also included
  entree_today, so the meaning is unchanged; it now leaves out maleeka and matmat202, which are
  not in v1.
"""
from experiments.shared import connect, menu, out_dir, extra_input  # noqa: F401  (connect and extra_input are for the scripts)
from experiments.shared import DEFAULT_SCOPE

import os
from collections import defaultdict

import numpy as np
import pandas as pd

# ---- scope and output folder ----------------------------------------------------------------

SCHEDULED_ONLY = os.environ.get("CYCLE_SCHEDULED_ONLY") == "1"
if SCHEDULED_ONLY:
    SCOPE = DEFAULT_SCOPE + " AND schedule_status = 'scheduled'"
    OUT = out_dir("cycle", "scheduled_only")
    CHART_DATA = out_dir("cycle", "scheduled_only", "chart_data")
else:
    SCOPE = DEFAULT_SCOPE
    OUT = out_dir("cycle")
    CHART_DATA = out_dir("cycle", "chart_data")

# The columns the scripts use. Loading only these keeps the frame small (the menu view has ~50).
COLUMNS = ("date, hall, meal, dish_key, dish_name, position, source, source_tier, weekday, term, "
           "term_start, is_always_on, seen_in_official")

# The halls whose rotating dishes follow the shared calendar most closely in the old analysis
# (see return_intervals.py and loose_halls.py). Used to split results, not to filter data.
SHARED_CYCLE_HALLS = ["Arrillaga", "Wilbur", "Stern", "Florence Moore", "Branner"]

pd.set_option("display.width", 250)
pd.set_option("display.max_columns", 30)


def load() -> pd.DataFrame:
    """The menu rows in this folder's scope, one row per dish listed in one service.

    `menu()` adds `dt` (the date as a Timestamp) and `ay` (academic year by its starting year).
    `is_official` marks rows from the official site or entree.today (see the module docstring).
    """
    frame = menu(SCOPE, COLUMNS)
    frame["is_official"] = frame["source_tier"] <= 2
    return frame


# ---- calendar helpers -----------------------------------------------------------------------

def academic_year(timestamp: pd.Timestamp) -> int:
    """Academic year by its starting year: August 2025 to July 2026 is 2025 (as shared.menu's `ay`)."""
    return timestamp.year if timestamp.month >= 8 else timestamp.year - 1


def ay_label(year: int) -> str:
    """2025 -> 'AY25-26'."""
    return f"AY{str(year)[2:]}-{str(year + 1)[2:]}"


def term_by_date(frame: pd.DataFrame) -> dict:
    """Timestamp -> v1 term (for example '2025 Fall'). A term depends on the date alone."""
    return dict(zip(frame["dt"], frame["term"]))


# ---- service sets ---------------------------------------------------------------------------

def services(frame: pd.DataFrame) -> dict:
    """(hall, meal) -> {Timestamp: frozenset of dish_key}: the dishes of every service in `frame`."""
    by_hall_meal = defaultdict(dict)
    for (hall, meal, date), group in frame.groupby(["hall", "meal", "dt"]):
        by_hall_meal[(hall, meal)][date] = frozenset(group["dish_key"])
    return by_hall_meal


def rotating_services(frame: pd.DataFrame) -> dict:
    """Like services(), but only the rotating dishes (not always-on). A service whose dishes are all
    always-on has nothing to compare, so it is left out."""
    return services(frame[~frame["is_always_on"]])


def hall_days(rotating: dict, meals=("Lunch", "Dinner"), prefix_meal: bool = True) -> dict:
    """hall -> {Timestamp: frozenset}: the rotating dishes of one hall on one day, over `meals`.

    Pooling a day's lunch and dinner makes the comparison robust to a dish moving between the two
    meals, and to Stanfood days whose meal labels are rotated. With prefix_meal, each dish carries
    its meal ('L:pasta pesto'), so the same dish at lunch and at dinner still counts as two.
    """
    by_hall = defaultdict(dict)
    for (hall, meal), by_date in rotating.items():
        if meal not in meals:
            continue
        for date, dishes in by_date.items():
            if prefix_meal:
                dishes = frozenset(f"{meal[0]}:{dish}" for dish in dishes)
            by_hall[hall][date] = by_hall[hall].get(date, frozenset()) | dishes
    return by_hall


def overlap_share(a: frozenset, b: frozenset) -> float:
    """Share of a's dishes that are also in b (the old scripts called it 'echo')."""
    return len(a & b) / len(a) if a else np.nan


def jaccard(a: frozenset, b: frozenset) -> float:
    """Dishes in both, over dishes in either."""
    union = len(a | b)
    return len(a & b) / union if union else np.nan


# ---- the cycle model --------------------------------------------------------------------------
# Derived by the old cycle_clock.py on the old table and kept as it was, so that the scripts that use
# it (predict.py, cycle_model_eval.py, chart_tables.py) ask the same question. cycle_clock.py
# re-derives the shifts on the v1 tables; its README section says whether they still hold.
# Each regime: cycle length L in days, the dates it covers, the anchor (the Monday that is cycle day
# 1), and pauses: (first day of the pause, days during which the cycle is frozen or a week repeats).

REGIMES = [
    dict(name="AY24-25", L=28, start=pd.Timestamp("2024-09-23"), end=pd.Timestamp("2025-06-22"),
         anchor=pd.Timestamp("2024-09-16"),
         pauses=[(pd.Timestamp("2024-12-15"), 21), (pd.Timestamp("2025-05-05"), 7), (pd.Timestamp("2025-06-09"), 7)]),
    dict(name="AY25-26", L=35, start=pd.Timestamp("2025-09-15"), end=pd.Timestamp("2026-09-13"),
         anchor=pd.Timestamp("2025-09-15"),
         pauses=[(pd.Timestamp("2025-12-15"), 21)]),
    dict(name="AY26-27", L=35, start=pd.Timestamp("2026-09-14"), end=pd.Timestamp("2026-12-31"),
         anchor=pd.Timestamp("2026-09-14"),
         pauses=[]),
]


def cycle_position(date: pd.Timestamp):
    """(regime name, L, cycle number counted from 0, cycle day 1..L) for a date, or None outside the
    regimes. Days inside a pause do not advance the cycle."""
    for regime in REGIMES:
        if regime["start"] <= date <= regime["end"]:
            days_counted = (date - regime["anchor"]).days - sum(
                length for pause_start, length in regime["pauses"] if date >= pause_start)
            return regime["name"], regime["L"], days_counted // regime["L"], days_counted % regime["L"] + 1
    return None


def cycle_length_on(date: pd.Timestamp) -> int:
    """The calendar cycle length in force on a date (before March 2024 this is Arrillaga's alone)."""
    if date < pd.Timestamp("2024-01-29"):
        return 21
    if date < pd.Timestamp("2025-09-15"):
        return 28
    return 35
