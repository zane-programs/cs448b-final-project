"""What did the official menu site list for each service on each day it was captured, not only on the last day?

The collector captures every hall and slot of the official site once per collection day, for the
day itself and up to six days ahead. Its parsed files (data/menus/*.json, in this repository under
data/sources/data/menus/) and the v1 tables (source_rows, collector_slots) keep the dishes of the
LATEST capture only, plus a fingerprint of every capture. The dishes of the earlier captures are
only in the raw pages, which are not in the repository (71 MB of HTML in the laptop's data
folder, data/raw/). This script parses every one of them again with the collector's own parser
and writes one row per menu date x hall x slot x collection day (and one per dish).

    uv run --with requests --with beautifulsoup4 tools/experiments/halls_ops/parse_captures.py

(The collector's parser needs BeautifulSoup, and collect.py imports requests at the top; the
project environment installs neither, so they are added for this run, as `just data-test` does
for the collector's tests. Nothing is fetched.)

Writes, in data/build/experiments/halls_ops/:
    _captures_meta.parquet    one row per capture: date, hall, slot, collected, status, n_items, fingerprint
    _captures_items.parquet   one row per dish of a capture: ... order, name, item_id, ingredients, allergens

Ported from analysis/halls_ops/parse_captures.py (old table). Changes: the parser is imported from
the versioned copy tools/collector/collect.py (not edited); hall keys are made canonical with
reference/halls.csv; the fingerprints are checked against the repository's copy of the menu files.
Only the laptop collector's raw pages are read, as before; the two days the retired GitHub Action
also captured (data/collected/official/, 2026-11-10 and 11-11) are not merged in.
"""
import json
import re
import sys

import pandas as pd

from common import canonical_hall, extra_input, output
from pipeline import common as pipeline

sys.path.insert(0, str(pipeline.REPO / "tools" / "collector"))
import collect  # noqa: E402  (the collector's parser; importing it fetches nothing)

RAW = extra_input("data/raw")
MENU_FILES = pipeline.data_dir() / "data" / "menus"


def json_fingerprints(date: str) -> dict:
    """{(hall key, slot, collection day): fingerprint} from the repository's copy of that date's menu file."""
    path = MENU_FILES / f"{date}.json"
    if not path.exists():
        return {}
    day = json.loads(path.read_text(encoding="utf-8"))
    fingerprints = {}
    for hall_key, hall_entry in day["halls"].items():
        for slot, slot_entry in hall_entry["meals"].items():
            for capture in slot_entry["captures"]:
                fingerprints[(hall_key, slot, capture["collected_on"])] = capture["fingerprint"]
    return fingerprints


captures, items = [], []
# Folders are named by menu date; _index and _quarantine_expired are skipped.
for folder in sorted(path for path in RAW.iterdir() if re.fullmatch(r"\d{4}-\d{2}-\d{2}", path.name)):
    date = folder.name
    known = json_fingerprints(date)
    for page in sorted(folder.iterdir()):
        match = collect.RAW_RE.match(page.name)
        if not match:
            continue
        parsed = collect.parse_menu(collect.read_gz(page))
        hall_key, slot, collected = match["hall"], match["meal"], match["collected"]
        captures.append({
            "date": date, "hall": canonical_hall(hall_key), "slot": slot, "collected": collected,
            # the collector's own rule: a page with a menu header is "ok", one without is "empty"
            "status": "ok" if parsed["header"] else "empty",
            "n_items": len(parsed["items"]),
            "fingerprint": collect.fingerprint(parsed["items"]) if parsed["items"] else None,
            "json_fingerprint": known.get((hall_key, slot, collected), "MISSING"),
        })
        for item in parsed["items"]:
            items.append({
                "date": date, "hall": canonical_hall(hall_key), "slot": slot, "collected": collected,
                "order": item["order"], "name": item["name"], "item_id": item["item_id"],
                "ingredients": item["ingredients"], "allergens": ";".join(item["allergens"]),
            })

meta = pd.DataFrame(captures)
dishes = pd.DataFrame(items)
in_json = meta[meta.json_fingerprint != "MISSING"]
mismatched = (in_json.fingerprint.fillna("-") != in_json.json_fingerprint.fillna("-")).sum()
print(f"captures {len(meta)}, items {len(dishes)}, menu dates {meta.date.min()} to {meta.date.max()}")
print(f"captures missing from the repository's menu files: {(meta.json_fingerprint == 'MISSING').sum()} "
      "(raw pages newer than the last `just data-sync`)")
print(f"fingerprint mismatches against the menu files: {mismatched}")
meta.to_parquet(output("_captures_meta.parquet"), index=False)
dishes.to_parquet(output("_captures_items.parquet"), index=False)
