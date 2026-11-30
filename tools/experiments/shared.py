"""Shared helpers for the experiment scripts (see README.md in this folder).

Every script here reads the tables the pipeline built (run `just data-build` first) through
the same DuckDB connection the pipeline and tools/eda/ use, and writes only below
data/build/experiments/.

    from experiments.shared import connect, menu, out_dir, extra_input
"""
import os
from pathlib import Path

import pandas as pd

from pipeline import common as pipeline

REPO = pipeline.REPO

# The filter most old scripts applied by default was: service_validity == 'ok', not
# placeholder_like, and (in some folders only) not provisional. Its nearest equivalent on the
# v1 tables:
#   in_default_scope     the hall's schedule does not say the service was not served, and the
#                        menu has more than 3 dishes (v1 also drops these fragments; the old
#                        filter did not)
#   NOT is_placeholder   the dish name is not a generic "Chef's Choice ..." item
# Forecast ("provisional") menus are never in the v1 `menu` view, so there is nothing to drop.
DEFAULT_SCOPE = "in_default_scope AND NOT is_placeholder"


def connect():
    """pipeline.common.connect(), after checking that the build has produced the menu view."""
    con = pipeline.connect()
    con.execute("SET enable_progress_bar = false")  # it would print into the scripts' output
    built = con.execute("SELECT count(*) FROM information_schema.tables WHERE table_name = 'menu'").fetchall()[0][0]
    if not built:
        raise SystemExit(f"no built tables in {pipeline.build_dir()}: run `just data-build` first")
    return con


def menu(where: str = DEFAULT_SCOPE, columns: str = "*") -> pd.DataFrame:
    """Rows of the v1 `menu` view (one row per dish listed at one date x hall x meal) as a pandas
    frame, in a fixed order. `where` is a SQL condition; pass "true" for every row.

    Two columns are added because nearly every script wants them:
      dt   the date as a pandas Timestamp (`date` stays as DuckDB returns it)
      ay   the academic year by its starting year: August 2025 to July 2026 is 2025
    """
    con = connect()
    frame = con.execute(f"SELECT {columns} FROM menu WHERE {where} "
                        "ORDER BY date, hall_order(hall), meal_order(meal), position, dish_key").df()
    con.close()
    if "date" in frame.columns:
        frame["dt"] = pd.to_datetime(frame["date"])
        frame["ay"] = frame["dt"].dt.year.where(frame["dt"].dt.month >= 8, frame["dt"].dt.year - 1)
    return frame


def is_true(tag: pd.Series) -> pd.Series:
    """A published tag (is_vegan, is_halal, ...) as plain True/False: True only where the source
    says true. The tag columns can be missing (the source cannot say), and pandas skips a missing
    value in a mean or a sum without warning, which overstates "share tagged". Counting a missing
    tag as not tagged is a choice; make it in one visible place, with this function."""
    return tag.eq(True).fillna(False).astype(bool)


def out_dir(angle: str, *parts: str) -> Path:
    """data/build/experiments/<angle>/[parts...], created. Nothing is written anywhere else."""
    directory = pipeline.build_dir() / "experiments" / angle
    for part in parts:
        directory = directory / part
    pipeline.output_path(directory / "x")  # creates the folder, and refuses a path inside the raw data
    return directory


def extra_input(relative_path: str) -> Path:
    """A file the experiment needs that is NOT in this repository: something in the laptop's
    data folder that no pipeline adapter reads (git-history recoveries, the hours archive, the
    collector's raw pages). Read-only. The script stops with a clear message when it is absent,
    so a clone without that folder can still run every other script."""
    folder = Path(os.environ.get("DINING_EXPLORATION_DIR", "~/stanford-dining-data-exploration")).expanduser()
    path = folder / relative_path
    if not path.exists():
        raise SystemExit(f"this script needs {path}, which is not in the repository (tools/experiments/README.md)")
    return path
