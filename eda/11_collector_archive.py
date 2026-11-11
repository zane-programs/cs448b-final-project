# /// script
# requires-python = ">=3.10"
# dependencies = ["duckdb", "pandas", "pyarrow"]
# ///
"""The forward-collected archive (data/menus/*.json, data/raw/, data/runs.jsonl): what it holds, which
fields it has, and whether data/unified/dishes.parquet reflects it (it did not on 2026-11-10: the
table was built 2026-11-02 and carries forecast menus for the following days).

Read-only: parses the JSON in place; does not run the collector.

    uv run eda/11_collector_archive.py [DATA_DIR]
"""
import collections
import json
import re
import unicodedata

from common import connect, data_dir

D = data_dir() / "data"
HALL = {"FlorenceMoore": "Florence Moore", "GerhardCasper": "Gerhard Casper"}


def key(s: str) -> str:  # same idea as the pipeline's dish_key
    s = unicodedata.normalize("NFKC", s)
    for a, b in (("’", "'"), ("‘", "'"), ("“", '"'), ("”", '"')):
        s = s.replace(a, b)
    return re.sub(r"\s+", " ", s.lower()).strip()


files = sorted((D / "menus").glob("*.json"))
print(f"menu files: {len(files)} ({files[0].stem} .. {files[-1].stem})")
rows, per_date, status, kinds, fields = set(), [], collections.Counter(), collections.Counter(), collections.Counter()
ids, names, n_items, dropped = set(), set(), 0, []
for f in files:
    j = json.loads(f.read_text())
    ok = empty = items = revised = 0
    last = set()
    for hall, hv in j["halls"].items():
        for meal, mv in hv["meals"].items():
            status[mv["status"]] += 1
            caps = mv["captures"]
            if mv["status"] == "ok":
                ok += 1; last.add(mv["latest_capture"]); revised += mv["n_distinct_versions"] > 1
                for it in mv["items"]:
                    items += 1; ids.add(it["item_id"]); names.add(key(it["name"])); kinds[it["item_id_kind"]] += 1
                    rows.add((f.stem, HALL.get(hall, hall), meal, key(it["name"])))
                    for k, v in it.items():
                        if v not in (None, "", [], {}): fields[k] += 1
            else:
                empty += 1
                if any(c["status"] == "ok" and c["n_items"] > 1 for c in caps):
                    dropped.append((f.stem, hall, meal, [(c["collected_on"], c["status"], c["n_items"]) for c in caps]))
    n_items += items
    per_date.append((f.stem, ok, empty, items, max(last) if last else None, revised))
print(f"{'menu date':11s} {'ok svc':>6s} {'empty':>5s} {'items':>5s}  latest capture  services with >1 version")
for r in per_date:
    kind = "same-day capture" if r[4] == r[0] else "FORECAST only"
    print(f"{r[0]:11s} {r[1]:6d} {r[2]:5d} {r[3]:5d}  {r[4]}  {r[5]:3d}   {kind}")
print(f"\nitems: {n_items:,}; distinct item_id {len(ids)}; distinct names {len(names)}; item_id kinds {dict(kinds)}; service status {dict(status)}")
print("share of items with a non-empty value per field:", {k: round(v / n_items, 3) for k, v in sorted(fields.items())})
print("\nservices that had a menu in an earlier capture but are empty in the latest one:")
for d in dropped: print("  ", d)

runs = [json.loads(l) for l in (D / "runs.jsonl").read_text().splitlines() if l.strip()]
by = collections.Counter(r.get("collected_on") for r in runs)
errs = sum(r.get("error", 0) or 0 for r in runs)
print(f"\nruns.jsonl: {len(runs)} runs, {runs[0].get('finished_at')} .. {runs[-1].get('finished_at')}; total errors {errs}; "
      f"non-ok statuses {collections.Counter(r.get('status') for r in runs if r.get('status'))}; runs per collection day {dict(sorted(by.items()))}")
raw_files = sum(1 for _ in (D / "raw").rglob("*.html.gz"))
raw_bytes = sum(p.stat().st_size for p in (D / "raw").rglob("*") if p.is_file())
print(f"data/raw: {raw_files:,} gzipped HTML captures, {raw_bytes / 1e6:.1f} MB; data/menus: {sum(p.stat().st_size for p in files) / 1e6:.1f} MB")

con = connect()
u = con.execute("select date, hall, meal, dish_key, provisional from d where source='own_collector'").df()
uset = set(zip(u.date, u.hall, u.meal, u.dish_key))
print(f"\nown_collector rows in dishes.parquet: {len(u):,} ({u.date.min()} .. {u.date.max()}), provisional {int(u.provisional.sum()):,}")
print(f"{'date':11s} {'in table':>8s} {'archive now':>11s} {'both':>5s} {'table only':>10s} {'archive only':>12s} {'services table/archive':>24s}")
for dte in sorted({r[0] for r in rows}):
    a = {x for x in uset if x[0] == dte}; b = {x for x in rows if x[0] == dte}
    print(f"{dte:11s} {len(a):8d} {len(b):11d} {len(a & b):5d} {len(a - b):10d} {len(b - a):12d} {len({x[:3] for x in a}):>12d}/{len({x[:3] for x in b})}")
