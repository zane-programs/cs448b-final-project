"""Label the gold samples with a model, and compare with the owner's hand labels.

    uv run tools/pipeline/annotate/gold_by_model.py prepare
    (write the *.out.jsonl beside each *.in.jsonl)
    uv run tools/pipeline/annotate/gold_by_model.py ingest
    uv run tools/pipeline/annotate/gold_by_model.py compare
    uv run tools/pipeline/annotate/gold_by_model.py merge [--apply]

Standard library only.
"""

import argparse
import csv
import json
import sys
from datetime import date
from pathlib import Path

GOLD = Path(__file__).resolve().parents[3] / "data" / "annotations" / "diet" / "gold"
RUN_NAME = "sonnet.v1"
ANNOTATOR = "llm:claude-sonnet-5-5"

CATEGORIES = ["beef", "pork", "other_red_meat", "meat_unspecified", "poultry",
              "fish", "shellfish", "dairy", "egg", "honey", "other_animal"]
VERDICTS = ["yes", "no", "cannot_tell", "varies"]

INGREDIENT_COLUMNS = ["term", "is_ingredient", "contains", "may_contain",
                      "unsure", "annotator", "date", "stratum", "note"]
DISH_COLUMNS = ["dish_key", "vegetarian", "vegan", "contains",
                "annotator", "date", "stratum", "note"]
DISAGREEMENT_COLUMNS = ["term", "field", "owner_value", "sonnet_value",
                        "owner_unsure", "sonnet_justification"]

# One entry per kind of item: everything that differs between terms and dishes.
KINDS = {
    "ingredients": {
        "key": "term",
        "sample": "ingredient_sample.v1.jsonl",
        "batch_size": 50,
        "input_fields": ["term", "n_occurrences", "examples"],
        "output_keys": ["term", "justification", "is_ingredient", "contains",
                        "may_contain", "unsure"],
        "columns": INGREDIENT_COLUMNS,
        "owner": "ingredient_gold.v1.csv",
        "model": "ingredient_gold.v1.sonnet.csv",
    },
    "dishes": {
        "key": "dish_key",
        "sample": "dish_sample.v1.jsonl",
        "batch_size": 20,
        "input_fields": None,  # everything except stratum
        "output_keys": ["dish_key", "justification", "contains", "vegetarian", "vegan"],
        "columns": DISH_COLUMNS,
        "owner": "dish_gold.v1.csv",
        "model": "dish_gold.v1.sonnet.csv",
    },
}


class BatchRejected(Exception):
    pass


# ---------- files ----------

def read_jsonl(path):
    with open(path, encoding="utf-8") as f:
        return [json.loads(line) for line in f if line.strip()]


def read_csv(path):
    with open(path, newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def run_dir(gold):
    return gold / "runs" / RUN_NAME


def batch_path(gold, kind, number, suffix):
    return run_dir(gold) / f"{kind}_{number:02d}.{suffix}.jsonl"


def input_line(kind, item):
    fields = KINDS[kind]["input_fields"]
    if fields is None:
        return {k: v for k, v in item.items() if k != "stratum"}
    return {k: item[k] for k in fields}


# ---------- prepare ----------

def prepare(gold):
    run_dir(gold).mkdir(parents=True, exist_ok=True)
    plans = []
    for kind, spec in KINDS.items():
        items = read_jsonl(gold / spec["sample"])
        size = spec["batch_size"]
        for n, start in enumerate(range(0, len(items), size), start=1):
            path = batch_path(gold, kind, n, "in")
            if path.exists():
                raise SystemExit(f"refusing to overwrite {path}")
            plans.append((path, [input_line(kind, i) for i in items[start:start + size]]))
    for path, lines in plans:
        with open(path, "w", encoding="utf-8") as f:
            for line in lines:
                f.write(json.dumps(line, ensure_ascii=False) + "\n")
        print(f"wrote {path} ({len(lines)} lines)")


# ---------- ingest ----------

def check_category_list(value, name):
    if not isinstance(value, list):
        raise BatchRejected(f"{name} is not a list")
    bad = [c for c in value if c not in CATEGORIES]
    if bad:
        raise BatchRejected(f"{name} has categories outside the vocabulary: {bad}")
    if len(set(value)) != len(value):
        raise BatchRejected(f"{name} repeats a category")


def check_justification(row):
    text = row["justification"]
    if not isinstance(text, str) or not text.strip():
        raise BatchRejected("justification is missing")
    if len(text) > 400:
        raise BatchRejected(f"justification is {len(text)} characters (limit 400)")


def check_ingredient_row(row):
    check_justification(row)
    for name in ("is_ingredient", "unsure"):
        if not isinstance(row[name], bool):
            raise BatchRejected(f"{name} is not true/false")
    check_category_list(row["contains"], "contains")
    check_category_list(row["may_contain"], "may_contain")
    both = set(row["contains"]) & set(row["may_contain"])
    if both:
        raise BatchRejected(f"contains and may_contain overlap: {sorted(both)}")
    if not row["is_ingredient"] and (row["contains"] or row["may_contain"]):
        raise BatchRejected("is_ingredient is false but categories are given")


def check_dish_row(row):
    check_justification(row)
    check_category_list(row["contains"], "contains")
    for name in ("vegetarian", "vegan"):
        if row[name] not in VERDICTS:
            raise BatchRejected(f"{name} must be one of {VERDICTS}, got {row[name]!r}")


def load_answers(kind, in_path, out_path):
    """Return the validated answer rows for one batch, or raise BatchRejected."""
    spec = KINDS[kind]
    key = spec["key"]
    expected = [line[key] for line in read_jsonl(in_path)]
    rows = []
    with open(out_path, encoding="utf-8") as f:
        for number, line in enumerate((l for l in f if l.strip()), start=1):
            try:
                row = json.loads(line)
            except json.JSONDecodeError as e:
                raise BatchRejected(f"line {number} is not valid JSON ({e})")
            if not isinstance(row, dict) or list(row) != spec["output_keys"]:
                raise BatchRejected(f"line {number} must be an object with keys {spec['output_keys']} in that order")
            rows.append(row)
    answered = [r[key] for r in rows]
    if answered != expected:
        missing = [k for k in expected if k not in answered]
        extra = [k for k in answered if k not in expected]
        raise BatchRejected(f"keys do not match the input in content and order "
                            f"(missing {missing[:3]}, extra {extra[:3]}, {len(answered)} answers for {len(expected)})")
    check = check_ingredient_row if kind == "ingredients" else check_dish_row
    for number, row in enumerate(rows, start=1):
        try:
            check(row)
        except BatchRejected as e:
            raise BatchRejected(f"line {number} ({row[key]!r}): {e}")
    return rows


def ordered(categories):
    return ";".join(c for c in CATEGORIES if c in categories)


def flag(value):
    return "true" if value else "false"


def csv_row(kind, row, stratum, today):
    common = {"annotator": ANNOTATOR, "date": today, "stratum": stratum,
              "note": row["justification"]}
    if kind == "ingredients":
        return {"term": row["term"], "is_ingredient": flag(row["is_ingredient"]),
                "contains": ordered(row["contains"]),
                "may_contain": ordered(row["may_contain"]),
                "unsure": flag(row["unsure"]), **common}
    return {"dish_key": row["dish_key"], "vegetarian": row["vegetarian"],
            "vegan": row["vegan"], "contains": ordered(row["contains"]), **common}


def write_csv(path, columns, rows):
    with open(path, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=columns, lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)


def ingest(gold, today=None):
    today = today or date.today().isoformat()
    failures = 0
    for kind, spec in KINDS.items():
        strata = {i[spec["key"]]: i["stratum"] for i in read_jsonl(gold / spec["sample"])}
        out_rows = []
        for in_path in sorted(run_dir(gold).glob(f"{kind}_*.in.jsonl")):
            out_path = in_path.with_name(in_path.name.replace(".in.", ".out."))
            if not out_path.exists():
                print(f"MISSING  {out_path.name}")
                failures += 1
                continue
            try:
                answers = load_answers(kind, in_path, out_path)
            except BatchRejected as e:
                print(f"REJECTED {out_path.name}: {e}")
                failures += 1
                continue
            out_rows += [csv_row(kind, r, strata[r[spec["key"]]], today) for r in answers]
            print(f"ok       {out_path.name} ({len(answers)} rows)")
        if out_rows:
            write_csv(gold / spec["model"], spec["columns"], out_rows)
            print(f"wrote {gold / spec['model']} ({len(out_rows)} rows)")
    return failures


# ---------- compare ----------

def as_set(text):
    return set(filter(None, text.split(";")))


def differences(owner, model):
    """Field-by-field differences on is_ingredient, contains, may_contain."""
    found = []
    if owner["is_ingredient"] != model["is_ingredient"]:
        found.append(("is_ingredient", owner["is_ingredient"], model["is_ingredient"]))
    for field in ("contains", "may_contain"):
        if as_set(owner[field]) != as_set(model[field]):
            found.append((field, owner[field], model[field]))
    return found


def compare_ingredients(gold):
    owner = {r["term"]: r for r in read_csv(gold / KINDS["ingredients"]["owner"])}
    model = {r["term"]: r for r in read_csv(gold / KINDS["ingredients"]["model"])}
    shared = [t for t in owner if t in model]
    rows, differing, by_field = [], 0, {"is_ingredient": 0, "contains": 0, "may_contain": 0}
    for term in shared:
        found = differences(owner[term], model[term])
        differing += bool(found)
        for field, o, m in found:
            by_field[field] += 1
            rows.append({"term": term, "field": field, "owner_value": o, "sonnet_value": m,
                         "owner_unsure": owner[term]["unsure"],
                         "sonnet_justification": model[term]["note"]})
    path = gold / "ingredient_gold.v1.disagreements.csv"
    write_csv(path, DISAGREEMENT_COLUMNS, rows)
    unsure = sum(owner[t]["unsure"] == "true" for t in shared)
    differing_settled = len({r["term"] for r in rows if r["owner_unsure"] != "true"})
    print(f"ingredients: compared {len(shared)}, identical {len(shared) - differing}, differing {differing}")
    print(f"  differing by field: {by_field}")
    print(f"  owner rows flagged unsure: {unsure}; differing on rows the owner was not unsure about: {differing_settled}")
    print(f"wrote {path}")


def compare_dishes(gold):
    spec = KINDS["dishes"]
    if not (gold / spec["owner"]).exists():
        print("dishes: no owner file yet, nothing to compare")
        return
    owner = {r["dish_key"]: r for r in read_csv(gold / spec["owner"])}
    model = {r["dish_key"]: r for r in read_csv(gold / spec["model"])}
    shared = [k for k in owner if k in model]
    rows = []
    for key in shared:
        for field in ("vegetarian", "vegan", "contains"):
            o, m = owner[key][field], model[key][field]
            if (as_set(o) != as_set(m)) if field == "contains" else (o != m):
                rows.append({"term": key, "field": field, "owner_value": o, "sonnet_value": m,
                             "owner_unsure": "", "sonnet_justification": model[key]["note"]})
    path = gold / "dish_gold.v1.disagreements.csv"
    write_csv(path, DISAGREEMENT_COLUMNS, rows)
    print(f"dishes: compared {len(shared)}, differing {len({r['term'] for r in rows})}")
    print(f"wrote {path}")


def compare(gold):
    compare_ingredients(gold)
    compare_dishes(gold)


# ---------- merge ----------

def append_rows(path, columns, rows):
    """Append rows without touching the bytes already in the file."""
    existing = path.read_bytes() if path.exists() else b""
    newline = "\r\n" if b"\r\n" in existing else "\n"
    with open(path, "ab") as f:
        if not existing:
            f.write(newline.join([",".join(columns)]).encode() + newline.encode())
        elif not existing.endswith(b"\n"):
            f.write(newline.encode())
    with open(path, "a", newline="", encoding="utf-8") as f:
        csv.DictWriter(f, fieldnames=columns, lineterminator=newline).writerows(rows)


def merge(gold, apply):
    for kind, spec in KINDS.items():
        model_path = gold / spec["model"]
        if not model_path.exists():
            print(f"{kind}: no model file, skipped")
            continue
        owner_path = gold / spec["owner"]
        have = {r[spec["key"]] for r in read_csv(owner_path)} if owner_path.exists() else set()
        new = [r for r in read_csv(model_path) if r[spec["key"]] not in have]
        verb = "appending" if apply else "would append"
        print(f"{kind}: {len(have)} keys already labelled; {verb} {len(new)} model rows to {owner_path.name}")
        if apply and new:
            append_rows(owner_path, spec["columns"], new)
    if not apply:
        print("dry run; pass --apply to write")


def main(argv=None, gold=GOLD):
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("command", choices=["prepare", "ingest", "compare", "merge"])
    parser.add_argument("--apply", action="store_true", help="merge: actually write")
    args = parser.parse_args(argv)
    if args.command == "prepare":
        prepare(gold)
    elif args.command == "ingest":
        return 1 if ingest(gold) else 0
    elif args.command == "compare":
        compare(gold)
    else:
        merge(gold, args.apply)
    return 0


if __name__ == "__main__":
    sys.exit(main())
