"""Turn a worklist into numbered batch files for one model pass (agents/data-pipeline.md §6.9, step 2).

    uv run tools/pipeline/annotate/make_batches.py ingredient             run 1: every term on the worklist
    uv run tools/pipeline/annotate/make_batches.py dish_review            run 1: every dish on the worklist
    uv run tools/pipeline/annotate/make_batches.py ingredient --repeat    a second, independent run on 10% of run 1
    uv run tools/pipeline/annotate/make_batches.py term_facts             likewise term_facts and dish_facts, the
                                                                          passes behind public/data/all_dishes.csv

Reads   data/build/worklists/<worklist>.todo.jsonl (written by every build; PASSES below names each one)
Writes  data/annotations/diet/runs/<pass>.v1.run<N>/batch_001.in.jsonl, batch_002.in.jsonl, ...
        data/annotations/diet/runs/<pass>.v1.run<N>/run.json   what the run is: prompt and its hash, model, sizes

How a batch is presented to the model. One subagent call per batch file, and the message is exactly:
the text of data/annotations/diet/prompts/<pass>.v1.md as committed, then one empty line, then the lines of
batch_NNN.in.jsonl as written. Nothing is added, nothing is left out. The reply is saved, unedited,
as batch_NNN.out.jsonl in the same folder; then ingest_model_output.py checks and ingests it.

The batch lines are worklist lines, copied as they are: the worklists are made by the build from the
menu data alone. Nothing under data/annotations/diet/gold/ is read here (a check set that the labeller has
seen checks nothing), and a line with any field beyond the reviewer's view is refused.
"""
import argparse
import datetime
import hashlib
import json
import re

from pipeline import common

VERSION = "v1"  # the prompt version, which is also the version of the table the run fills
MODEL = "claude-haiku-5-5"
PASSES = {
    "ingredient": {"worklist": "ingredient_terms.todo.jsonl", "key": "term", "batch_size": 50,
                   "fields": ["term", "n_occurrences", "examples"]},
    "dish_review": {"worklist": "dish_review.todo.jsonl", "key": "dish_key", "batch_size": 25,
                    "fields": ["dish_key", "dish_name", "halls", "meals", "n_offerings", "first_date", "last_date",
                               "ingredient_lists", "allergen_sets"]},
    # The two passes behind public/data/all_dishes.csv (worklists written by tools/pipeline/all_dishes.py).
    # A dish's allergen codes are left out of its view on purpose: inferred_allergens must not be
    # the published codes repeated.
    "term_facts": {"worklist": "term_facts.todo.jsonl", "key": "term", "batch_size": 40,
                   "fields": ["term", "n_occurrences", "examples"]},
    "dish_facts": {"worklist": "dish_facts.todo.jsonl", "key": "dish_key", "batch_size": 25,
                   "fields": ["dish_key", "dish_name", "halls", "meals", "n_offerings", "first_date", "last_date",
                              "ingredient_lists"]},
}
# The second run (§6.10 item 4) labels a fixed random tenth of run 1 again: the keys with the smallest
# sha256("<seed>:<pass>:<key>"), so membership can be re-checked key by key.
REPEAT_SHARE = 0.10
SEED = 20261110


def runs_dir():
    return common.annotations_dir() / "diet" / "runs"


def prompt_path(pass_name: str, version: str):
    return common.annotations_dir() / "diet" / "prompts" / f"{pass_name}.{version}.md"


def read_jsonl(path) -> list[dict]:
    with open(path, encoding="utf-8") as handle:
        return [json.loads(line) for line in handle if line.strip()]


def existing_runs(pass_name: str, version: str) -> dict[int, object]:
    """{run number: folder} of the runs made so far for this pass and version."""
    found = {}
    for folder in runs_dir().glob(f"{pass_name}.{version}.run*"):
        if match := re.fullmatch(rf"{re.escape(pass_name)}\.{version}\.run(\d+)", folder.name):
            found[int(match[1])] = folder
    return found


def main(argv=None) -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("pass_name", metavar="PASS", choices=PASSES, help=" / ".join(PASSES))
    parser.add_argument("--repeat", action="store_true", help="a second run on 10%% of run 1's items")
    args = parser.parse_args(argv)
    spec, version = PASSES[args.pass_name], VERSION
    prompt = prompt_path(args.pass_name, version)
    if not prompt.exists():
        common.fail(f"no prompt file {prompt}")
    runs = existing_runs(args.pass_name, version)

    if args.repeat:
        if 1 not in runs:
            common.fail(f"--repeat needs run 1 of {args.pass_name}.{version}")
        items = [item for path in sorted(runs[1].glob("batch_*.in.jsonl")) for item in read_jsonl(path)]
        rank = lambda item: hashlib.sha256(f"{SEED}:{args.pass_name}:{item[spec['key']]}".encode()).hexdigest()  # noqa: E731
        items = sorted(items, key=rank)[:round(len(items) * REPEAT_SHARE)]
    else:
        unfinished = [path.name for folder in runs.values() for path in sorted(folder.glob("batch_*.in.jsonl"))
                      if not path.with_name(path.name.replace(".in.", ".out.")).exists()]
        if unfinished:
            common.fail(f"an earlier run of {args.pass_name} still has batches without output ({unfinished[:3]} ...); "
                        "finish and ingest it first, or delete that run's folder")
        items = read_jsonl(common.build_dir() / "worklists" / spec["worklist"])
    if not items:
        common.fail(f"nothing to send: the {args.pass_name} worklist is empty")
    for item in items:  # only the reviewer's view leaves the build (§6.6); never a tag, label, trigger or stratum
        if list(item) != spec["fields"]:
            common.fail(f"worklist line {item.get(spec['key'])!r} has fields {list(item)}; expected {spec['fields']}")

    run = max(runs, default=0) + 1
    folder = runs_dir() / f"{args.pass_name}.{version}.run{run}"
    batches = [items[i:i + spec["batch_size"]] for i in range(0, len(items), spec["batch_size"])]
    for number, batch in enumerate(batches, 1):
        common.write_text(folder / f"batch_{number:03d}.in.jsonl",
                          "".join(json.dumps(item, ensure_ascii=False) + "\n" for item in batch))
    common.write_text(folder / "run.json", json.dumps({
        "pass": args.pass_name, "version": version, "run": run, "model": MODEL,
        "prompt": prompt.relative_to(common.annotations_dir()).as_posix(),
        "prompt_sha256": hashlib.sha256(prompt.read_bytes()).hexdigest(),
        "repeat_of_run": 1 if args.repeat else None, "items": len(items), "batch_size": spec["batch_size"],
        "batches": len(batches), "made_on": datetime.date.today().isoformat()}, indent=2) + "\n")
    print(f"wrote {len(batches)} batches ({len(items)} items) to {folder}")
    print(f"for each batch_NNN.in.jsonl: send one {MODEL} call the text of {prompt.name}, one empty line, then the")
    print("batch's lines; save the whole reply, unedited, as batch_NNN.out.jsonl in the same folder. Then run")
    print(f"    uv run tools/pipeline/annotate/ingest_model_output.py {args.pass_name} {version} {run}")


if __name__ == "__main__":
    main()
