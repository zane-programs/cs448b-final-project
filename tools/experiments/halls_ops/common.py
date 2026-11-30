"""Helpers shared by the scripts in tools/experiments/halls_ops/ (README.md in this folder lists them).

Every script reads the v1 tables through experiments.shared and writes only below
data/build/experiments/halls_ops/ (intermediate tables at the top, chart-ready tables in chart_data/).
"""
from experiments.shared import connect, menu, out_dir, extra_input  # noqa: F401  (used by the scripts)

import re

import numpy as np
import pandas as pd

from pipeline import common as pipeline

ANGLE = "halls_ops"

# Halls in the order of reference/halls.csv, and the short names the printed matrices use.
HALLS = ["Arrillaga", "Branner", "EVGR", "Florence Moore", "Gerhard Casper", "Lakeside", "Ricker", "Stern", "Wilbur"]
SHORT = {"Arrillaga": "AFDC", "Branner": "Branner", "EVGR": "EVGR", "Florence Moore": "FloMo",
         "Gerhard Casper": "Casper", "Lakeside": "Lakeside", "Ricker": "Ricker", "Stern": "Stern", "Wilbur": "Wilbur"}

# A placeholder is the v1 rule (pipeline.common.PLACEHOLDER, applied to the dish key). The scripts
# that read raw captures also drop the site's "Dining Hall Closed" notice, which the site shows in
# the place of a menu; the collector adapter treats it the same way (status closed_notice).
PLACEHOLDER = re.compile(pipeline.PLACEHOLDER)
CLOSED_NOTICE = "dining hall closed"

HALL_ALIASES = pipeline.hall_aliases()


def output(name: str):
    """Path of an intermediate file, in data/build/experiments/halls_ops/."""
    return out_dir(ANGLE) / name


def chart_output(name: str):
    """Path of a chart-ready table, in data/build/experiments/halls_ops/chart_data/."""
    return out_dir(ANGLE, "chart_data") / name


def wide_display() -> None:
    """Print whole tables in the terminal instead of pandas' shortened ones."""
    pd.set_option("display.width", 250)
    pd.set_option("display.max_rows", 500)
    pd.set_option("display.max_columns", 60)
    pd.set_option("display.max_colwidth", 150)


def dish_key(name) -> str:
    """The v1 identity of a dish name (pipeline.common.dish_key), for names read from raw captures."""
    return pipeline.dish_key(name)


def is_placeholder_name(name) -> bool:
    """True for a placeholder name or the closed notice, by the v1 rule."""
    key = dish_key(name)
    return bool(PLACEHOLDER.search(key)) or key == CLOSED_NOTICE


def canonical_hall(label: str) -> str:
    """The canonical hall for a source's label ('FlorenceMoore', 'florencemoore', ...), by halls.csv."""
    return pipeline.canonical_hall(label, HALL_ALIASES, "halls_ops")


def jaccard(a: set, b: set) -> float:
    """Shared dishes / all dishes of two sets; NaN when both are empty."""
    union = len(a | b)
    return len(a & b) / union if union else np.nan


def academic_year(dates: pd.Series) -> pd.Series:
    """Academic year by its starting year (August 2025 to July 2026 is 2025), as shared.menu() adds it."""
    dates = pd.to_datetime(dates)
    return dates.dt.year.where(dates.dt.month >= 8, dates.dt.year - 1)


def source_group(source_tier: pd.Series, ay: pd.Series) -> pd.Series:
    """Which kind of source a service's menu came from, for comparisons that must stay within one kind.

    The v1 tier says official site / entree.today / Stanfood. The official site is split by year,
    because its two stretches (the 2025 windows of flammingfrost, kevintran and deanbarrow, and
    the full fall of 2026 from neilmin and the collector) are far apart and differ in size.
    """
    names = np.select([(source_tier == 1) & (ay >= 2026), source_tier == 1, source_tier == 2, source_tier == 3],
                      ["official_ay2026", "official_earlier", "entree_today", "stanfood"], default="other")
    return pd.Series(names, index=source_tier.index)


def listed_in_half(frame: pd.DataFrame, threshold: float = 0.5) -> pd.DataFrame:
    """The old scripts' own "staple" rule, for the few places where v1's is_always_on cannot be used
    (rows of one source that is not the kept one): a dish listed in at least half of that hall,
    meal and term's services in `frame`. Unlike is_always_on it has no minimum of 20 services.
    Adds a boolean column `staple`."""
    services = frame.groupby(["hall", "meal", "term"]).date.nunique().rename("n_services")
    listed = frame.groupby(["hall", "meal", "term", "dish_key"]).date.nunique().rename("n_listed").reset_index()
    listed = listed.merge(services.reset_index(), on=["hall", "meal", "term"])
    listed["staple"] = listed.n_listed / listed.n_services >= threshold
    return frame.merge(listed[["hall", "meal", "term", "dish_key", "staple"]],
                       on=["hall", "meal", "term", "dish_key"], how="left")
