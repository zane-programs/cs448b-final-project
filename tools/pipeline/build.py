"""Build everything: run the stages in order (agents/data-pipeline.md §2.2).

    uv run tools/pipeline/build.py             all stages
    uv run tools/pipeline/build.py --from 3    start at stage 3, reusing the files stages 1-2 wrote
    uv run tools/pipeline/build.py --to 4      stop after stage 4 (the unified tables)
    uv run tools/pipeline/build.py --check     run stages 6 and 7 in memory; non-zero exit if public/data/ differs

    #   module                 writes (data/build/)
    1   tools/pipeline/ingest/       1_source_rows/<source>.parquet, 1_collector_slots.parquet, 1_inputs.json
    2   tools/pipeline/reconcile.py  2_offerings.parquet, 2_source_coverage.parquet
    3   tools/pipeline/services.py   3_services.parquet, 3_source_runs.parquet
    4   tools/pipeline/dishes.py     4_dishes.parquet, 4_dish_presence.parquet
    5   tools/pipeline/annotations.py  generic annotation tables
    5b  tools/pipeline/diet.py       ingredient parsing and diet labels
    6   tools/pipeline/export.py     public/data/*.json and catalog.json
    7   tools/pipeline/all_dishes.py public/data/all_dishes.csv (docs/all-dishes-csv.md)

Each stage is a module with a run() function that reads the files of the stages before it, so
any stage can also be run by itself: `uv run tools/pipeline/services.py`.
"""
import argparse
import importlib
import importlib.util

STAGES = [("1", "pipeline.ingest"), ("2", "pipeline.reconcile"), ("3", "pipeline.services"), ("4", "pipeline.dishes"),
          ("5", "pipeline.annotations"), ("5b", "pipeline.diet"), ("6", "pipeline.export"), ("7", "pipeline.all_dishes")]


NUMBERS = [number for number, _ in STAGES]


def run(first: str = "1", last: str = "7") -> None:
    """Run stages `first` through `last`, in order."""
    for number, module in STAGES[NUMBERS.index(first):NUMBERS.index(last) + 1]:
        # Stages 5, 5b and 6 are built by other lanes; until their module exists the stage is
        # reported and skipped. Stages 1-4 never depend on them.
        if importlib.util.find_spec(module) is None:
            print(f"stage {number}: {module} is not in this checkout yet, skipped")
            continue
        importlib.import_module(module).run()


def main() -> None:
    parser = argparse.ArgumentParser(description="Build the unified dining tables and the browser's data files.")
    parser.add_argument("--from", dest="first", default="1", choices=NUMBERS, help="first stage to run (default 1)")
    parser.add_argument("--to", dest="last", default="7", choices=NUMBERS, help="last stage to run (default 7)")
    parser.add_argument("--check", action="store_true", help="run stages 6 and 7 in memory and compare with public/data/")
    args = parser.parse_args()
    if args.check:
        importlib.import_module("pipeline.export").run(check=True)
        importlib.import_module("pipeline.all_dishes").run(check=True)
    else:
        run(args.first, args.last)


if __name__ == "__main__":
    main()
