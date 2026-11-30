"""Copy the raw files the pipeline reads into data/sources/, so they are tracked in this repository.

    uv run tools/pipeline/sync_sources.py            (or: just data-sync)
    uv run tools/pipeline/sync_sources.py --check    say what would change; copy nothing

The raw data lives in ~/stanford-dining-data-exploration (FROM below): mirrors of other people's
scrapes, and the archive the hourly laptop collector writes. That folder is 650 MB, most of it
files no adapter opens (raw HTML pages, git histories, sources that were examined and left out).
This script copies only what COPIES lists, to the same relative path under data/sources/, and
removes a copy whose original is gone. It never writes to FROM. Nothing here uses the network.

One file is written rather than copied: data/sources/data/capture_times.csv, the time each
slot's latest raw page was saved (see capture_times() below).

The build then reads data/sources/ (common.data_dir()), so a clone can rebuild every table.
Run this before `just data-build` to pick up the menus the collector has added since.
"""
import argparse
import csv
import datetime
import filecmp
import io
import json
import shutil
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
FROM = Path("~/stanford-dining-data-exploration").expanduser()
TO = REPO / "data" / "sources"

# (folder, pattern): the files of `folder` that match `pattern`, non-recursive unless it has "/".
# The data lines are exactly what the adapters in tools/pipeline/ingest/ open (the paths in
# tools/pipeline/reference/sources.csv). The README lines are each mirror's own note on where it
# came from and how it was retrieved.
COPIES = [
    # this project's collector: one parsed file per menu date
    ("data/menus", "[0-9]*.json"),
    # other people's scrapes of the official site
    ("external-datasets/NeilMin__better-stanford-dining-menu", "README.md"),
    ("external-datasets/NeilMin__better-stanford-dining-menu/repo/data/menus/archive", "*/*/*.json"),
    ("external-datasets/FlammingFrost__Dining-Hall-Explorer", "README.md"),
    ("external-datasets/FlammingFrost__Dining-Hall-Explorer/data/stanford_dining_menus", "*.json"),
    ("external-datasets/kevintran-stanford_food", "README.txt"),
    ("external-datasets/kevintran-stanford_food", "menu_*.json"),
    ("external-datasets/Deanbarrow10__savor", "README.md"),
    ("external-datasets/Deanbarrow10__savor", "stanford_inventory.json"),
    # entree.today (Arrillaga, 2022 to 2024) and Stanfood (used with permission)
    ("external-datasets/entree.today", "README.txt"),
    ("external-datasets/entree.today", "FoodsFinal.csv"),
    ("external-datasets/stanfood", "README.md"),
    ("external-datasets/stanfood/raw", "*.json"),
]


def wanted_files() -> dict[Path, Path]:
    """{path relative to FROM and TO: the original}. A listed folder that is missing is an error."""
    wanted = {}
    for folder, pattern in COPIES:
        if not (FROM / folder).is_dir():
            raise SystemExit(f"not found: {FROM / folder}")
        matches = sorted(path for path in (FROM / folder).glob(pattern) if path.is_file())
        if not matches:
            raise SystemExit(f"nothing matches {pattern} in {FROM / folder}")
        for path in matches:
            wanted[path.relative_to(FROM)] = path
    return wanted


TIMES = Path("data/capture_times.csv")


def capture_times() -> str:
    """The CSV text of capture_times.csv: for every hall x meal of every menu file, the raw page
    its latest capture names and that page's modification time (UTC).

    The collector's menu files say on which date a slot was last captured, not at what time.
    The collector adapter needs the time when two archives captured the same slot on the same
    day (ingest/collector.py, slot_rank). The time is the raw page's file time, and neither the
    pages nor file times are kept in git, so it is written down here."""
    rows = []
    for path in sorted((FROM / "data/menus").glob("[0-9]*.json")):
        day = json.loads(path.read_text(encoding="utf-8"))
        for hall in day["halls"].values():
            for menu in hall["meals"].values():
                latest = next(c for c in menu["captures"] if c["collected_on"] == menu["latest_capture"])
                page = FROM / "data" / latest["raw"] if latest.get("raw") else None
                if page is not None and page.exists():
                    modified = datetime.datetime.fromtimestamp(page.stat().st_mtime, datetime.timezone.utc)
                    rows.append((latest["raw"], modified.isoformat()))
    out = io.StringIO()
    writer = csv.writer(out, lineterminator="\n")
    writer.writerow(["raw", "modified_at"])
    writer.writerows(sorted(rows))
    return out.getvalue()


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--check", action="store_true", help="report only; change nothing")
    args = parser.parse_args()

    wanted = wanted_files()
    existing = {path.relative_to(TO) for path in TO.rglob("*") if path.is_file()} if TO.is_dir() else set()
    existing.discard(TIMES)
    times = capture_times()
    times_changed = not (TO / TIMES).exists() or (TO / TIMES).read_text(encoding="utf-8") != times

    added = [name for name in wanted if name not in existing]
    changed = [name for name in wanted if name in existing and not filecmp.cmp(wanted[name], TO / name, shallow=False)]
    removed = sorted(existing - set(wanted))

    if not args.check:
        for name in added + changed:
            (TO / name).parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(wanted[name], TO / name)
        for name in removed:
            (TO / name).unlink()
        if times_changed:
            (TO / TIMES).write_text(times, encoding="utf-8")

    verb = "would be" if args.check else "were"
    print(f"data/sources/: {len(wanted):,} files listed; {len(added)} {verb} added, "
          f"{len(changed)} changed, {len(removed)} removed. "
          f"{TIMES.name}: {'rewritten' if times_changed else 'unchanged'}.")
    for label, names in [("added", added), ("changed", changed), ("removed", removed)]:
        for name in names[:10]:
            print(f"  {label}: {name}")
        if len(names) > 10:
            print(f"  ... and {len(names) - 10} more {label}")


if __name__ == "__main__":
    main()
