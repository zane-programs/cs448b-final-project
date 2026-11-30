"""Check one run's model output and append it to the diet annotation table (agents/data-pipeline.md §6.9, step 3).

    uv run tools/pipeline/annotate/ingest_model_output.py PASS VERSION RUN      e.g.  ingredient v1 1

For every batch_NNN.in.jsonl in data/annotations/diet/runs/<PASS>.<VERSION>.run<RUN>/ that has its
batch_NNN.out.jsonl beside it, the output is checked against the input, and the WHOLE batch is
refused on any failure:
  - every non-blank line is valid JSON: one object with exactly the expected keys, in order
    (the justification comes before the labels, so that it is written first);
  - every input key is answered exactly once, and nothing else is answered;
  - every category, policy class and verdict is in the vocabulary; contains and may_contain do not
    overlap (a note that is not an ingredient may still name a category); a dish called vegetarian contains
    no meat category, and one called vegan contains no category at all;
  - for term_facts and dish_facts: every fact is in its vocabulary (yes / no / maybe for a term,
    yes / no / cannot_tell for a dish), the allergen codes are the ten known ones, and a
    canonical name is lower case with single spaces;
  - the justification is present and at most 400 characters.
A refused batch is re-run (delete its .out.jsonl and ask again); nothing in runs/ is edited by hand.

Accepted lines are appended to data/annotations/diet/ingredient_terms.<VERSION>.csv or
dish_review.<VERSION>.csv, with method llm:<model>, the run and batch in method_detail, and today's
date. A key that already has a row in the table is left alone: a person's row is never replaced, and
within one version the first run's row stands. (The repeat run therefore adds nothing to the table;
its output stays in runs/ for the run-to-run agreement of tools/pipeline/checks/diet_checks.py.)

Exit status 0 if every batch was accepted, 1 if any was refused or is still missing its output.
"""
import argparse
import csv
import datetime
import hashlib
import json
import sys

from pipeline import all_dishes, common, diet

FILES = {**diet.FILES, **all_dishes.FILES}  # table: (file, columns, must exist)
PASSES = {
    "ingredient": {"key": "term", "table": "ingredient_terms",
                   "keys": ["term", "justification", "is_ingredient", "contains", "may_contain", "policy_class"]},
    "dish_review": {"key": "dish_key", "table": "dish_review",
                    "keys": ["dish_key", "justification", "contains", "vegetarian", "vegan", "list_problem"]},
    "term_facts": {"key": "term", "table": "term_facts",
                   "keys": ["term", "justification", "canonical", "alcohol", "root", "gluten", "allergens"]},
    "dish_facts": {"key": "dish_key", "table": "dish_facts",
                   "keys": ["dish_key", "justification", "pork", "alcohol", "root", "gluten", "allergens"]},
}
MEAT = ["beef", "pork", "other_red_meat", "meat_unspecified", "poultry", "fish", "shellfish", "other_animal"]


class Refused(Exception):
    pass


def check_categories(line: dict, field: str) -> None:
    value = line[field]
    if not isinstance(value, list) or not all(isinstance(c, str) for c in value):
        raise Refused(f"{field} is not a list of category names")
    if outside := [c for c in value if c not in diet.CATEGORIES]:
        raise Refused(f"{field} has categories outside the vocabulary: {outside}")
    if len(set(value)) != len(value):
        raise Refused(f"{field} repeats a category")


def check_facts(pass_name: str, line: dict) -> None:
    """The rules for a term_facts or dish_facts line (vocabularies in tools/pipeline/all_dishes.py)."""
    values = all_dishes.TERM_VALUES if pass_name == "term_facts" else all_dishes.DISH_VALUES
    for field in (all_dishes.FACTS if pass_name == "term_facts" else ["pork", *all_dishes.FACTS]):
        if line[field] not in values:
            raise Refused(f"{field} {line[field]!r} is not one of {values}")
    codes = line["allergens"]
    if not isinstance(codes, list) or not all(isinstance(code, str) for code in codes):
        raise Refused("allergens is not a list of codes")
    if outside := [code for code in codes if code not in all_dishes.ALLERGENS]:
        raise Refused(f"allergens has codes outside the vocabulary: {outside}")
    if len(set(codes)) != len(codes):
        raise Refused("allergens repeats a code")
    if pass_name == "term_facts":
        name = line["canonical"]
        if not isinstance(name, str) or name != " ".join(name.lower().split()):
            raise Refused(f"canonical {name!r} is not lower case with single spaces")
        if len(name) > 120:
            raise Refused(f"canonical is {len(name)} characters (at most 120)")


def check_line(pass_name: str, line: dict) -> None:
    """Raise Refused if one output line breaks a rule (its keys are already checked)."""
    text = line["justification"]
    if not isinstance(text, str) or not text.strip():
        raise Refused("justification is missing")
    if len(text) > 400:
        raise Refused(f"justification is {len(text)} characters (at most 400)")
    if pass_name in ("term_facts", "dish_facts"):
        check_facts(pass_name, line)
        return
    check_categories(line, "contains")
    if pass_name == "ingredient":
        check_categories(line, "may_contain")
        if not isinstance(line["is_ingredient"], bool):
            raise Refused("is_ingredient is not true or false")
        if both := sorted(set(line["contains"]) & set(line["may_contain"])):
            raise Refused(f"contains and may_contain overlap: {both}")
        # A note may carry a category (owner's decision, 2026-11-10): "served with fried egg" is not
        # an ingredient term, yet it does say egg.
        if line["policy_class"] is not None and line["policy_class"] not in diet.POLICY_CLASSES:
            raise Refused(f"policy_class {line['policy_class']!r} is not null or one of {diet.POLICY_CLASSES}")
    else:
        for field in ("vegetarian", "vegan"):
            if line[field] not in diet.REVIEW_VALUES:
                raise Refused(f"{field} {line[field]!r} is not one of {diet.REVIEW_VALUES}")
        if line["list_problem"] not in diet.LIST_PROBLEMS:
            raise Refused(f"list_problem {line['list_problem']!r} is not one of {diet.LIST_PROBLEMS}")
        if line["vegetarian"] == "yes" and set(line["contains"]) & set(MEAT):
            raise Refused(f"vegetarian is yes but contains lists {sorted(set(line['contains']) & set(MEAT))}")
        if line["vegan"] == "yes" and line["contains"]:
            raise Refused(f"vegan is yes but contains lists {line['contains']}")


def read_batch(pass_name: str, in_path, out_path) -> list[dict]:
    """The checked output lines of one batch, or Refused naming the first problem."""
    spec = PASSES[pass_name]
    with open(in_path, encoding="utf-8") as handle:
        expected = [json.loads(line)[spec["key"]] for line in handle if line.strip()]
    lines = []
    with open(out_path, encoding="utf-8") as handle:
        for number, text in enumerate((t for t in handle if t.strip()), 1):
            try:
                line = json.loads(text)
            except json.JSONDecodeError as error:
                raise Refused(f"line {number} is not valid JSON ({error})")
            if not isinstance(line, dict) or list(line) != spec["keys"]:
                found = list(line) if isinstance(line, dict) else type(line).__name__
                raise Refused(f"line {number} has keys {found}; expected exactly {spec['keys']} in that order")
            lines.append(line)
    answered = [line[spec["key"]] for line in lines]
    if sorted(answered, key=str) != sorted(expected, key=str):
        missing = [k for k in expected if k not in answered]
        extra = [k for k in answered if k not in expected or answered.count(k) > 1]
        raise Refused(f"{len(answered)} answers for {len(expected)} inputs; unanswered {missing[:5]}, "
                      f"not asked or answered twice {extra[:5]}")
    for line in lines:
        try:
            check_line(pass_name, line)
        except Refused as problem:
            raise Refused(f"{spec['key']} {line[spec['key']]!r}: {problem}")
    return lines


def table_row(pass_name: str, line: dict, method: str, detail: str, today: str) -> dict:
    categories = lambda values: ";".join(c for c in diet.CATEGORIES if c in values)  # noqa: E731
    common_part = {"method": method, "method_detail": detail, "justification": line["justification"],
                   "date": today, "reviewed_by": ""}
    if pass_name in ("term_facts", "dish_facts"):
        fields = ["term", "canonical", *all_dishes.FACTS] if pass_name == "term_facts" else ["dish_key", "pork", *all_dishes.FACTS]
        return {**{field: line[field] for field in fields},
                "allergens": ";".join(code for code in all_dishes.ALLERGENS if code in line["allergens"]), **common_part}
    if pass_name == "ingredient":
        return {"term": line["term"], "is_ingredient": "true" if line["is_ingredient"] else "false",
                "contains": categories(line["contains"]), "may_contain": categories(line["may_contain"]),
                "policy_class": line["policy_class"] or "", **common_part}
    return {"dish_key": line["dish_key"], "vegetarian": line["vegetarian"], "vegan": line["vegan"],
            "contains": categories(line["contains"]), "list_problem": line["list_problem"], **common_part}


def main(argv=None, today: str | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("pass_name", metavar="PASS", choices=PASSES)
    parser.add_argument("version", help="e.g. v1")
    parser.add_argument("run", type=int, help="e.g. 1")
    args = parser.parse_args(argv)
    spec = PASSES[args.pass_name]
    today = today or datetime.date.today().isoformat()
    folder = common.annotations_dir() / "diet" / "runs" / f"{args.pass_name}.{args.version}.run{args.run}"
    if not (folder / "run.json").exists():
        common.fail(f"{folder} has no run.json; make batches with tools/pipeline/annotate/make_batches.py")
    run = json.loads((folder / "run.json").read_text(encoding="utf-8"))
    prompt = common.annotations_dir() / run["prompt"]
    if hashlib.sha256(prompt.read_bytes()).hexdigest() != run["prompt_sha256"]:
        common.fail(f"{prompt} changed after the batches were made; a changed prompt is a new version and a new run")

    _, columns, _ = FILES[spec["table"]]
    table_path = common.annotations_dir() / "diet" / f"{spec['table']}.{args.version}.csv"
    if not table_path.exists():
        common.write_text(table_path, ",".join(columns) + "\n")
    with open(table_path, newline="", encoding="utf-8") as handle:
        reader = csv.DictReader(handle)
        if reader.fieldnames != columns:
            common.fail(f"{table_path}: columns {reader.fieldnames} differ from {columns}")
        have = {row[spec["key"]]: row["method"] for row in reader}

    failures, appended, kept = 0, [], []
    for in_path in sorted(folder.glob("batch_*.in.jsonl")):
        out_path = in_path.with_name(in_path.name.replace(".in.", ".out."))
        if not out_path.exists():
            print(f"MISSING   {out_path.name}")
            failures += 1
            continue
        try:
            lines = read_batch(args.pass_name, in_path, out_path)
        except Refused as problem:
            print(f"REFUSED   {out_path.name}: {problem}")
            failures += 1
            continue
        detail = f"{args.pass_name}.{args.version}.run{args.run} {in_path.name.split('.')[0]}"
        for line in lines:
            key = line[spec["key"]]
            if key in have:
                kept.append((key, have[key]))
            else:
                appended.append(table_row(args.pass_name, line, f"llm:{run['model']}", detail, today))
                have[key] = "llm"
        print(f"accepted  {out_path.name} ({len(lines)} lines)")

    with open(common.output_path(table_path), "a", newline="", encoding="utf-8") as handle:
        if not table_path.read_bytes().endswith(b"\n"):  # a hand-saved file may lack its last newline
            handle.write("\n")
        csv.DictWriter(handle, fieldnames=columns, lineterminator="\n").writerows(appended)
    print(f"appended {len(appended)} rows to {table_path.name}; {len(kept)} keys already had a row and were left alone"
          + (f" (of them, {sum(1 for _, m in kept if m == 'human')} by a person)" if kept else ""))
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
