"""Lay out a diet annotation table for a reviewer model to read.

    uv run tools/pipeline/annotate/make_review_parts.py PASS VERSION --parts N
    e.g.  make_review_parts.py term_facts v1 --parts 4

Writes data/build/review/<PASS>.<VERSION>/part_01.jsonl, ...: every row of the table that a model
made, as one JSON object holding `input` (what the labeller was shown: the line of its batch
file) and `labels` (the row as it now stands, in the keys of a corrections file). The rows are
split into N parts of equal size in the table's order (most frequent first), so part 1 holds the
most frequent items.

Beside each part, part_01.short.jsonl has the same rows in a form short enough to read in one go:
the labels without their justification, how often the item occurs, and for a dish the start of
its two most frequent ingredient lists. A reviewer reads the short file from top to bottom and
looks an item up in the full file when it needs the labeller's reasoning or the whole input.

A reviewer reads one part and writes its corrections to data/annotations/diet/reviews/
(apply_review.py). Rows made by a person are left out: they are not reviewed by a model.
Nothing under data/annotations/diet/gold/ is read here.
"""
import argparse
import csv
import json

from pipeline import common
from pipeline.annotate import ingest_model_output as ingest


LIST_EXCERPT = 260  # characters of an ingredient list shown in the short form


def short_form(item: dict) -> dict:
    """One row for part_NN.short.jsonl."""
    shown, labels = item["input"], item["labels"]
    short = {name: value for name, value in labels.items() if name != "justification"}
    short["n"] = shown.get("n_occurrences", shown.get("n_offerings"))
    if "ingredient_lists" in shown:
        short["lists"] = [entry["text"][:LIST_EXCERPT] for entry in shown["ingredient_lists"][:2]]
    return short


def main(argv=None) -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("pass_name", metavar="PASS", choices=ingest.PASSES)
    parser.add_argument("version", help="e.g. v1")
    parser.add_argument("--parts", type=int, required=True, help="how many files to split the rows into")
    parser.add_argument("--runs", type=int, nargs="*", help="only the rows of these runs (default: every run)")
    args = parser.parse_args(argv)
    spec = ingest.PASSES[args.pass_name]
    key = spec["key"]

    # what the labeller was shown, from every run's batch files
    shown = {}
    for folder in sorted((common.annotations_dir() / "diet" / "runs").glob(f"{args.pass_name}.{args.version}.run*")):
        if args.runs and int(folder.name.rsplit("run", 1)[1]) not in args.runs:
            continue
        for path in sorted(folder.glob("batch_*.in.jsonl")):
            for text in path.read_text(encoding="utf-8").splitlines():
                if text.strip():
                    shown.setdefault(json.loads(text)[key], json.loads(text))

    with open(common.annotations_dir() / "diet" / f"{spec['table']}.{args.version}.csv", newline="", encoding="utf-8") as handle:
        rows = [row for row in csv.DictReader(handle) if row["method"] != "human" and row[key] in shown]
    list_fields = {"contains", "may_contain", "allergens"}  # ';'-joined in the table, lists in a corrections file
    items = []
    for row in rows:
        labels = {}
        for field in spec["keys"]:
            value = row[field]
            if field in list_fields:
                value = [part for part in value.split(";") if part]
            elif field == "is_ingredient":
                value = value == "true"
            elif field == "policy_class":
                value = value or None
            labels[field] = value
        items.append({"input": shown[row[key]], "labels": labels})


    size = -(-len(items) // args.parts)  # ceiling
    folder = common.build_dir() / "review" / f"{args.pass_name}.{args.version}"
    for number in range(args.parts):
        part = items[number * size:(number + 1) * size]
        common.write_text(folder / f"part_{number + 1:02d}.jsonl",
                          "".join(json.dumps(item, ensure_ascii=False) + "\n" for item in part))
        common.write_text(folder / f"part_{number + 1:02d}.short.jsonl",
                          "".join(json.dumps(short_form(item), ensure_ascii=False) + "\n" for item in part))
    print(f"wrote {len(items)} rows in {args.parts} parts of up to {size} to {folder}")


if __name__ == "__main__":
    main()
