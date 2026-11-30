"""Apply a reviewer's corrections to a diet annotation table.

    uv run tools/pipeline/annotate/apply_review.py PASS VERSION FILE --model MODEL
    e.g.  apply_review.py term_facts v1 term_facts.v1.sonnet_1.jsonl --model claude-sonnet-5-5
    add --check to check the file and write nothing (a reviewer runs this on its own file)

The labels in the tables are first written by one model (ingest_model_output.py). A second,
stronger model then reads them looking for mistakes, and a third does a final check. A reviewer
never edits a table. It writes a corrections file, data/annotations/diet/reviews/FILE: one JSON
object per corrected key, with exactly the keys of that pass's model output (so a correction is a
whole replacement line, and its justification says what was wrong). This script checks every line
with the same rules as the ingest and replaces those rows.

A replaced row gets method llm:MODEL, and its method_detail names the corrections file and what
it replaced, so the table always says who decided each row. Rules:
  - a key that is not in the table is refused (a reviewer corrects, it does not add);
  - a row made by a person (method human) is never replaced;
  - a line that changes nothing is skipped;
  - on any refused line nothing is written.
Applying the same file twice changes nothing the second time.
"""
import argparse
import csv
import datetime
import json
import sys

from pipeline import common
from pipeline.annotate import ingest_model_output as ingest

LABEL_COLUMNS_END = "method"  # the columns before `method` are the key and the labels


def reviews_dir():
    return common.annotations_dir() / "diet" / "reviews"


def main(argv=None, today: str | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("pass_name", metavar="PASS", choices=ingest.PASSES)
    parser.add_argument("version", help="e.g. v1")
    parser.add_argument("file", help="name of a corrections file in data/annotations/diet/reviews/")
    parser.add_argument("--model", required=True, help="the reviewing model, e.g. claude-sonnet-5-5")
    parser.add_argument("--check", action="store_true", help="check the corrections file; write nothing")
    args = parser.parse_args(argv)
    spec = ingest.PASSES[args.pass_name]
    today = today or datetime.date.today().isoformat()
    review_path = reviews_dir() / args.file
    if not review_path.exists():
        common.fail(f"no corrections file {review_path}")

    _, columns, _ = ingest.FILES[spec["table"]]
    labels = columns[:columns.index(LABEL_COLUMNS_END)]
    table_path = common.annotations_dir() / "diet" / f"{spec['table']}.{args.version}.csv"
    with open(table_path, newline="", encoding="utf-8") as handle:
        reader = csv.DictReader(handle)
        if reader.fieldnames != columns:
            common.fail(f"{table_path}: columns {reader.fieldnames} differ from {columns}")
        rows = list(reader)
    by_key = {row[spec["key"]]: row for row in rows}

    replaced, unchanged, refused, seen = 0, 0, [], set()
    with open(review_path, encoding="utf-8") as handle:
        texts = [text for text in handle if text.strip()]
    corrections = []
    for number, text in enumerate(texts, 1):
        try:
            line = json.loads(text)
            if not isinstance(line, dict) or list(line) != spec["keys"]:
                raise ingest.Refused(f"keys must be exactly {spec['keys']} in that order")
            key = line[spec["key"]]
            if key not in by_key:
                raise ingest.Refused(f"{key!r} has no row in {table_path.name}")
            if key in seen:
                raise ingest.Refused(f"{key!r} is corrected twice in this file")
            seen.add(key)
            if by_key[key]["method"] == "human":
                raise ingest.Refused(f"{key!r} was labelled by a person and is not replaced")
            ingest.check_line(args.pass_name, line)
            corrections.append(line)
        except (json.JSONDecodeError, ingest.Refused) as problem:
            refused.append(f"line {number}: {problem}")
    if refused:
        for message in refused:
            print(f"REFUSED   {message}")
        print(f"{len(refused)} of {len(texts)} lines refused; nothing was written")
        return 1

    for line in corrections:
        old = by_key[line[spec["key"]]]
        # where the row first came from: kept through any number of reviews
        origin = old["method_detail"].split("; replaced ", 1)[-1] if "; replaced " in old["method_detail"] \
            else f"{old['method']} ({old['method_detail']})"
        new = ingest.table_row(args.pass_name, line, f"llm:{args.model}", f"review {args.file}; replaced {origin}", today)
        if all(new[column] == old[column] for column in labels):
            unchanged += 1
            continue
        old.update(new)
        replaced += 1
    if args.check:
        print(f"{args.file}: {len(corrections)} lines are well formed; {replaced} would replace a row, "
              f"{unchanged} change no label. Nothing was written")
        return 0

    with open(common.output_path(table_path), "w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=columns, lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)
    print(f"{table_path.name}: {replaced} rows replaced; {unchanged} corrections changed no label and were skipped")
    return 0


if __name__ == "__main__":
    sys.exit(main())
