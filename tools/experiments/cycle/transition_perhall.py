"""A compact grid of transition_weekly.csv: for each hall and week, the best of lags 21, 28 and 35.

A cell reads "35:0.62" (lag 35 repeats best, at 0.62 overlap), "--0.21" (no lag reaches 0.3) or
"." (no data). Run transition.py first. The two optional arguments bound the weeks shown.

    uv run tools/experiments/cycle/transition_perhall.py [FIRST_WEEK LAST_WEEK]
    uv run tools/experiments/cycle/transition_perhall.py 2025-08-01 2025-12-31

Ported from analysis/cycle/transition_perhall.py (old table). The old script required the two
dates; without them this one shows every week.
"""
import sys

import pandas as pd

from common import OUT

weekly = pd.read_csv(OUT / "transition_weekly.csv", parse_dates=["week"])
if len(sys.argv) == 3:
    first, last = sys.argv[1], sys.argv[2]
    weekly = weekly[(weekly["week"] >= first) & (weekly["week"] <= last)]


def cell(row: pd.Series) -> str:
    overlaps = row[["21", "28", "35"]].astype(float)
    if overlaps.isna().all():
        return "  .   "
    best_lag = overlaps.fillna(-1).idxmax()
    best = overlaps.max()
    return f"{best_lag}:{best:.2f}" if best >= 0.3 else f"--{best:.2f}"


weekly["cell"] = weekly.apply(cell, axis=1)
grid = weekly.pivot(index="week", columns="hall", values="cell").fillna("  .   ")
grid.columns = [hall[:8] for hall in grid.columns]
pd.set_option("display.max_rows", 500)
print(grid.to_string())
