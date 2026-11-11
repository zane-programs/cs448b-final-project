"""Stage 1: read every source's raw files into one common row schema (agents/data-pipeline.md §3.2).

One module per source. Each reads its files in place, normalizes formats (dates, hall and meal
labels, allergen codes, diet tags), applies the corrections that known_defects.csv lists for
stage 1, and writes data/build/1_source_rows/<source>.parquet. No row is dropped for quality here:
choosing between sources is stage 2's job.

This file runs the seven adapters and writes data/build/1_inputs.json, the list of every raw file
that was opened (path, size, SHA-256), so a build can say exactly what it was made from.
"""
import hashlib

from pipeline import common
from pipeline.ingest import collector, deanbarrow, entree_today, flammingfrost, kevintran, neilmin, stanfood

# In priority order (sources.csv).
ADAPTERS = [collector, neilmin, flammingfrost, kevintran, deanbarrow, entree_today, stanfood]


def run() -> None:
    print("stage 1: ingest")
    files = []
    for adapter in ADAPTERS:
        for record in adapter.run():
            files.append({"source": adapter.SOURCE, **record})
    common.check_schema("source_rows")
    common.check_schema("collector_slots")

    files.sort(key=lambda f: (f["path"], f["source"]))
    lines = sorted(f"{f['sha256']}  {f['bytes']}  {f['path']}" for f in files)
    inputs_sha256 = hashlib.sha256("\n".join(lines).encode("utf-8")).hexdigest()
    common.write_json(common.build_dir() / "1_inputs.json", {"inputs_sha256": inputs_sha256, "files": files})
    print(f"  {len(files):,} input files, inputs_sha256 {inputs_sha256[:12]}")


if __name__ == "__main__":
    run()
