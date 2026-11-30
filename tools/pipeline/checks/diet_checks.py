"""How far the diet labels can be trusted (agents/data-pipeline.md §6.10). Not part of the build.

    uv run tools/pipeline/checks/diet_checks.py               writes data/build/checks/diet.md and diet_old_disagreements.csv
    uv run tools/pipeline/checks/diet_checks.py --draw-gold   appends the remaining dish strata to the reference sample

Reads the built tables (common.connect()), data/annotations/diet/gold/, data/annotations/diet/runs/, and,
read-only, the old pipeline's data/unified/dishes.parquet in the data directory.

The report, in order:
1. The old gold set (267 dishes) as a regression check: no gold "no" should become "yes".
2. Agreement with the old classifier, offering by offering; every disagreeing dish is listed.
3. The reference sample, as three separate figures that are never pooled: the owner's blind hand
   labels (the only human-accuracy figure), Sonnet's reference labels (agreement between two
   models), and rows the owner reviewed in the labelling app (a person who could see the model's
   label). Sampled terms that a prompt quotes as an example are reported apart: the model has
   been shown how to label them.
4. Run-to-run agreement of each model pass (raw and Cohen's kappa) on the repeated 10%.
5. Coverage: the share of offerings by the rule behind the final label, and by its value, per term.
6. The ten dishes the old pipeline's review confirmed as mislabeled: each must be in the owner's file.
"""
import argparse
import csv
import hashlib
import json
import math
import re
from collections import Counter

import pyarrow as pa

from pipeline import common, diet

GOLD = "gold"
# Annotators whose name contains one of these are models (the labelling app uses the same rule).
MODEL_WORDS = ("sonnet", "haiku", "opus", "claude", "model", "llm", "gpt")
# The old pipeline's diet_conflict_review.csv, category label_error_confirmed (§6.8 acceptance).
KNOWN_MISLABELED = ["Chicken Tinga Tostada", "Char Siu Jackfruit Bowl", "Creamy Tofu Tarragon", "Crispy Korean-Style Tempeh",
                    "Crispy Korean-Style Tofu", "Fish & Chips", "Matzo Ball Soup", "Plant-Forward Picadillo Burrito",
                    "Roasted Chicken with Bravas Sauce", "Smoked Mushrooms & Tofu"]
# --draw-gold: the dish strata still to draw (§6.10 item 3), drawn like draw_early_samples.py:
# the k keys with the smallest sha256("<seed>:<stratum>:<key>").
SEED = 20261110
DISH_STRATA = [("untriggered_with_lists", 60), ("triggered_with_lists", 50), ("conflict", 30)]


def gold_dir():
    return common.annotations_dir() / "diet" / GOLD


def read_csv(path) -> list[dict]:
    if not path.exists():
        return []
    with open(path, newline="", encoding="utf-8") as handle:
        return list(csv.DictReader(handle))


def read_jsonl(path) -> list[dict]:
    if not path.exists():
        return []
    with open(path, encoding="utf-8") as handle:
        return [json.loads(line) for line in handle if line.strip()]


def is_model(annotator: str) -> bool:
    return any(word in (annotator or "").lower() for word in MODEL_WORDS)


# The prompts of the two passes the reference sample measures. The prompts of term_facts and
# dish_facts (tools/pipeline/all_dishes.py) ask other questions (names, alcohol, roots, gluten,
# allergens), have no reference sample, and so are not read here.
MEASURED_PROMPTS = ["ingredient.v1.md", "dish_review.v1.md"]


def prompt_quoted_terms() -> set[str]:
    """Sampled terms and dish keys that a measured prompt names as a whole word (the model has seen them labelled)."""
    text = " ".join((common.annotations_dir() / "diet" / "prompts" / name).read_text(encoding="utf-8").lower()
                    for name in MEASURED_PROMPTS)
    keys = [item["term"] for item in read_jsonl(gold_dir() / "ingredient_sample.v1.jsonl")] + \
           [item["dish_key"] for item in read_jsonl(gold_dir() / "dish_sample.v1.jsonl")]
    return {key for key in keys if re.search(r"(?<![a-z])" + re.escape(key) + r"(?![a-z])", text)}


# ---------------------------------------------------------------------------------------------
# Small statistics
# ---------------------------------------------------------------------------------------------
def wilson(k: int, n: int) -> str:
    """k/n with its 95% Wilson interval."""
    if n == 0:
        return "–"
    z, p = 1.96, k / n
    centre = (p + z * z / (2 * n)) / (1 + z * z / n)
    half = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / (1 + z * z / n)
    return f"{k}/{n} = {p:.1%} ({centre - half:.1%}–{centre + half:.1%})"


def kappa(pairs: list[tuple]) -> str:
    """Raw agreement and Cohen's kappa of two labellings of the same items."""
    n = len(pairs)
    if n == 0:
        return "–"
    observed = sum(a == b for a, b in pairs) / n
    first, second = Counter(a for a, _ in pairs), Counter(b for _, b in pairs)
    expected = sum(first[c] * second[c] for c in first) / (n * n)
    k = (observed - expected) / (1 - expected) if expected < 1 else 1.0
    return f"{observed:.1%} raw, κ = {k:.2f} (n = {n})"


def table(header: list[str], rows: list[list]) -> str:
    lines = ["| " + " | ".join(header) + " |", "|" + "---|" * len(header)]
    lines += ["| " + " | ".join("" if v is None else str(v) for v in row) + " |" for row in rows]
    return "\n".join(lines) + "\n"


def as_set(text) -> tuple:
    return tuple(sorted(c for c in (text or "").split(";") if c))


# ---------------------------------------------------------------------------------------------
# 1. The old gold set
# ---------------------------------------------------------------------------------------------
OLD_VALUES = {"consistent_yes": "yes", "no": "no", "unknown": "unknown"}


def old_gold_section(con) -> str:
    gold = read_csv(gold_dir() / "old_gold_267.csv")
    if not gold:
        return "## 1. Old gold set\n\nNo `gold/old_gold_267.csv`.\n"
    con.register("old_gold", pa.Table.from_pylist(gold, schema=pa.schema([(c, pa.string()) for c in gold[0]])))
    matched = con.execute("""
        SELECT g.gold_id, g.stratum, g.dish_key, g.gold_vegetarian, g.gold_vegan,
               m.det_vegetarian, m.det_vegan, m.final_vegetarian, m.final_vegan
        FROM old_gold g JOIN menu m ON m.date = g.date::DATE AND m.hall = g.hall AND m.dish_key = g.dish_key
        QUALIFY row_number() OVER (PARTITION BY g.gold_id ORDER BY meal_order(m.meal)) = 1
        ORDER BY g.gold_id""").fetchall()
    out = ["## 1. Old gold set (267 dishes): a regression check\n",
           "Labelled by an agent for the old pipeline, and four of its disagreements tuned the old lexicon: a "
           f"regression check, not an accuracy claim. {len(matched)} of {len(gold)} items match an offering "
           "(date, hall, name; the first meal of the day where several do).\n"]
    rows, flips = [], []
    for label, column in [("det_vegetarian", 5), ("det_vegan", 6), ("final_vegetarian", 7), ("final_vegan", 8)]:
        gold_column = 3 if "vegetarian" in label else 4
        pairs = [(OLD_VALUES[r[gold_column]], r[column]) for r in matched]
        said_no = [p for p in pairs if p[1] == "no"]
        gold_no = [p for p in pairs if p[0] == "no"]
        rows.append([label, wilson(sum(a == b for a, b in pairs), len(pairs)),
                     wilson(sum(a == "no" for a, _ in said_no), len(said_no)),
                     wilson(sum(b == "no" for _, b in gold_no), len(gold_no)),
                     sum(1 for a, b in pairs if a == "no" and b == "yes")])
        flips += [(label, r[0], r[2]) for r in matched if OLD_VALUES[r[gold_column]] == "no" and r[column] == "yes"]
    out.append(table(["label", "exact agreement", "precision of no", "recall of no", "gold no → yes"], rows))
    by_stratum = Counter((r[1], OLD_VALUES[r[3]] == r[7]) for r in matched)
    out.append("\nfinal_vegetarian, exact agreement by stratum:\n\n" + table(
        ["stratum", "agree"], [[s, wilson(by_stratum[(s, True)], by_stratum[(s, True)] + by_stratum[(s, False)])]
                               for s in sorted({s for s, _ in by_stratum})]))
    out.append("\n**Gold \"no\" that became \"yes\"** (expected: none): "
               + (", ".join(f"{gid} {key} ({label})" for label, gid, key in flips) or "none") + "\n")
    return "\n".join(out)


# ---------------------------------------------------------------------------------------------
# 2. The old classifier
# ---------------------------------------------------------------------------------------------
def old_classifier_section(con) -> str:
    old = common.old_pipeline_dir() / "dishes.parquet"
    if not old.exists():
        return "## 2. Agreement with the old classifier\n\nThe old pipeline's table was not found (common.old_pipeline_dir()).\n"
    con.execute(f"""CREATE TEMP VIEW old AS
        SELECT date::DATE AS date, hall, meal, dish_key,
               replace(inferred_vegetarian, 'consistent_yes', 'yes') AS old_vegetarian,
               replace(inferred_vegan, 'consistent_yes', 'yes') AS old_vegan,
               vegetarian_basis AS old_vegetarian_basis, vegan_basis AS old_vegan_basis
        FROM read_parquet('{old}') WHERE NOT provisional""")
    out = ["## 2. Agreement with the old classifier\n",
           "Offerings in both tables, by evidence level. Disagreements are read, not assumed to be errors on either side; "
           "every disagreeing dish is in `data/build/checks/diet_old_disagreements.csv`.\n"]
    for label in ["vegetarian", "vegan"]:
        crosstab = con.execute(f"""
            SELECT m.diet_evidence_level, o.old_{label}, m.final_{label}, count(*)
            FROM menu m JOIN old o USING (date, hall, meal, dish_key) GROUP BY ALL ORDER BY ALL""").fetchall()
        out.append(f"\n{label}: old × new final\n\n" + table(["evidence level", "old", "new", "offerings"], crosstab))
    disagreements = con.execute("""
        WITH both_sides AS (SELECT * FROM menu JOIN old USING (date, hall, meal, dish_key)),
        pairs AS (
            SELECT dish_key, 'vegetarian' AS label, old_vegetarian AS old_label, final_vegetarian AS new_label,
                   old_vegetarian_basis AS old_basis, final_vegetarian_basis AS new_basis FROM both_sides
            UNION ALL
            SELECT dish_key, 'vegan', old_vegan, final_vegan, old_vegan_basis, final_vegan_basis FROM both_sides)
        SELECT dish_key, label, old_label, new_label,
               string_agg(DISTINCT old_basis, ';' ORDER BY old_basis) AS old_basis,
               string_agg(DISTINCT new_basis, ';' ORDER BY new_basis) AS new_basis, count(*) AS offerings
        FROM pairs
        WHERE old_label IN ('yes', 'no') AND new_label IN ('yes', 'no') AND old_label <> new_label
        GROUP BY dish_key, label, old_label, new_label
        ORDER BY offerings DESC, dish_key, label""")
    columns = [c[0] for c in disagreements.description]
    found = disagreements.fetchall()
    with open(common.output_path(common.build_dir() / "checks" / "diet_old_disagreements.csv"), "w",
              newline="", encoding="utf-8") as handle:
        writer = csv.writer(handle, lineterminator="\n")
        writer.writerow(columns)
        writer.writerows(found)
    out.append(f"\n{len({r[0] for r in found})} dishes where one side says yes and the other no.\n")
    return "\n".join(out)


# ---------------------------------------------------------------------------------------------
# 3. The reference sample
# ---------------------------------------------------------------------------------------------
def term_agreement(labelled: list[dict], pipeline: dict, strata: dict, quoted: set) -> str:
    """Agreement of the pipeline's term labels with one set of reference labels, per stratum."""
    rows, by_stratum = [], {}
    for row in labelled:
        term = row["term"]
        if term in quoted or term not in pipeline or not pipeline[term]["method"]:
            continue
        mine = pipeline[term]
        same = (row["is_ingredient"] == mine["is_ingredient"] and as_set(row["contains"]) == as_set(mine["contains"])
                and as_set(row["may_contain"]) == as_set(mine["may_contain"]))
        by_stratum.setdefault(strata.get(term, "?"), []).append(same)
    for stratum, results in sorted(by_stratum.items()):
        rows.append([stratum, wilson(sum(results), len(results))])
    every = [r for results in by_stratum.values() for r in results]
    rows.append(["**all**", wilson(sum(every), len(every))])
    waiting = sum(1 for row in labelled if row["term"] not in quoted and not (pipeline.get(row["term"]) or {}).get("method"))
    return table(["stratum", "is_ingredient, contains and may_contain all equal"], rows) + \
        f"\n{waiting} labelled terms have no pipeline label yet (not in the table and not settled by the lookup).\n"


def dish_agreement(labelled: list[dict], pipeline: dict, strata: dict, quoted: set) -> str:
    rows, by_stratum = [], {}
    for row in labelled:
        key = row["dish_key"]
        if key in quoted or key not in pipeline:
            continue
        mine = pipeline[key]
        by_stratum.setdefault(strata.get(key, "?"), []).append(
            (row["vegetarian"] == mine["vegetarian"], row["vegan"] == mine["vegan"]))
    for stratum, results in sorted(by_stratum.items()):
        rows.append([stratum, wilson(sum(v for v, _ in results), len(results)), wilson(sum(g for _, g in results), len(results))])
    return table(["stratum", "vegetarian", "vegan"], rows) if rows else "None to compare.\n"


def reference_sample_section(con) -> str:
    quoted = prompt_quoted_terms()
    samples = read_jsonl(gold_dir() / "ingredient_sample.v1.jsonl")
    strata = {item["term"]: item["stratum"] for item in samples}
    terms_file = common.build_dir() / "diet_terms.csv"
    pipeline = {row["term"]: row for row in read_csv(terms_file)}
    owner_blind = [r for r in read_csv(gold_dir() / "ingredient_gold.v1.csv") if not is_model(r["annotator"])]
    sonnet = read_csv(gold_dir() / "ingredient_gold.v1.sonnet.csv")
    reviewed = read_csv(gold_dir() / "ingredient_review.v1.csv")
    out = ["## 3. The reference sample\n",
           "Three figures, never pooled. Sampled items that a prompt quotes as an example are left out of all of them: "
           f"{', '.join(sorted(quoted)) or 'none'}.\n",
           f"\n### Ingredient terms ({len(samples)} sampled)\n",
           f"\n**(a) The owner's blind hand labels** ({len(owner_blind)} terms; the only human-accuracy figure):\n\n",
           term_agreement(owner_blind, pipeline, strata, quoted),
           f"\n**(b) Sonnet's reference labels** ({len(sonnet)} terms; agreement between two models, not accuracy):\n\n",
           term_agreement(sonnet, pipeline, strata, quoted),
           f"\n**(c) Rows the owner reviewed in the app** ({len(reviewed)} terms; the reviewer could see a proposal):\n\n",
           term_agreement(reviewed, pipeline, strata, quoted) if reviewed else "None yet.\n"]

    # A dish's pipeline label: its final label if all its offerings share one, else "mixed".
    dish_labels = {}
    for key, vegetarian, vegan in con.execute("""
            SELECT dish_key,
                   CASE WHEN count(DISTINCT final_vegetarian) = 1 THEN any_value(final_vegetarian) ELSE 'mixed' END,
                   CASE WHEN count(DISTINCT final_vegan) = 1 THEN any_value(final_vegan) ELSE 'mixed' END
            FROM diet_offerings GROUP BY dish_key""").fetchall():
        to_gold = {"unknown": "cannot_tell"}
        dish_labels[key] = {"vegetarian": to_gold.get(vegetarian, vegetarian), "vegan": to_gold.get(vegan, vegan)}
    dish_samples = read_jsonl(gold_dir() / "dish_sample.v1.jsonl")
    dish_strata = {item["dish_key"]: item["stratum"] for item in dish_samples}
    dish_owner = [r for r in read_csv(gold_dir() / "dish_gold.v1.csv") if not is_model(r["annotator"])]
    dish_sonnet = read_csv(gold_dir() / "dish_gold.v1.sonnet.csv")
    dish_reviewed = read_csv(gold_dir() / "dish_review.v1.csv")
    out += [f"\n### Dishes ({len(dish_samples)} sampled; the pipeline's label is the final label shared by all the "
            "dish's offerings, `unknown` read as `cannot_tell`, `mixed` where offerings differ)\n",
            f"\n**(a) The owner's blind hand labels** ({len(dish_owner)} dishes):\n\n",
            dish_agreement(dish_owner, dish_labels, dish_strata, quoted),
            f"\n**(b) Sonnet's reference labels** ({len(dish_sonnet)} dishes):\n\n",
            dish_agreement(dish_sonnet, dish_labels, dish_strata, quoted),
            f"\n**(c) Rows the owner reviewed in the app** ({len(dish_reviewed)} dishes):\n\n",
            dish_agreement(dish_reviewed, dish_labels, dish_strata, quoted) if dish_reviewed else "None yet.\n"]
    return "".join(out)


# ---------------------------------------------------------------------------------------------
# 4. Run-to-run agreement
# ---------------------------------------------------------------------------------------------
FIELDS = {"ingredient": ("term", ["is_ingredient", "contains", "may_contain"]),
          "dish_review": ("dish_key", ["vegetarian", "vegan", "contains"])}


def run_outputs(folder) -> dict:
    lines = {}
    for path in sorted(folder.glob("batch_*.out.jsonl")):
        for line in read_jsonl(path):
            lines[line[FIELDS[folder.name.split(".")[0]][0]]] = line
    return lines


def reliability_section() -> str:
    out = ["## 4. Run-to-run agreement of the model passes\n"]
    runs = common.annotations_dir() / "diet" / "runs"
    for record in sorted(runs.glob("*/run.json")) if runs.exists() else []:
        run = json.loads(record.read_text(encoding="utf-8"))
        if not run.get("repeat_of_run"):
            continue
        first = run_outputs(runs / f"{run['pass']}.{run['version']}.run{run['repeat_of_run']}")
        second = run_outputs(record.parent)
        shared = sorted(set(first) & set(second))
        key, fields = FIELDS[run["pass"]]
        value = lambda line, field: tuple(sorted(line[field])) if isinstance(line[field], list) else line[field]  # noqa: E731
        out.append(f"\n{run['pass']} {run['version']}: run {run['repeat_of_run']} against run {run['run']}\n\n" + table(
            ["field", "agreement"], [[f, kappa([(value(first[k], f), value(second[k], f)) for k in shared])] for f in fields]))
        differing = [k for k in shared if any(value(first[k], f) != value(second[k], f) for f in fields)]
        out.append(f"\nDiffering ({len(differing)}; natural additions to the owner's sample): {', '.join(differing) or 'none'}\n")
    return "\n".join(out) if len(out) > 1 else out[0] + "\nNo repeat run yet.\n"


# ---------------------------------------------------------------------------------------------
# 5. Coverage, and 6. the known mislabeled dishes
# ---------------------------------------------------------------------------------------------
def coverage_section(con) -> str:
    out = ["## 5. Coverage: what the final label rests on, per term\n"]
    for label in ["vegetarian", "vegan"]:
        for column, what in [(f"final_{label}_basis", "basis"), (f"final_{label}", "value")]:
            rows = con.execute(f"""
                PIVOT (SELECT term, term_start, {column} AS k,
                              round(100.0 * count(*) / sum(count(*)) OVER (PARTITION BY term), 1) AS share
                       FROM menu GROUP BY term, term_start, {column})
                ON k USING first(share) GROUP BY term, term_start ORDER BY term_start""")
            header = [c[0] for c in rows.description]
            out.append(f"\nfinal_{label}: share of offerings (%) by {what}\n\n" + table(header, rows.fetchall()))
    return "\n".join(out)


def known_mislabeled_section() -> str:
    in_file = {row["dish_key"] for row in read_csv(common.build_dir() / "conflicts_for_owner.csv")}
    rows = [[name, "yes" if common.dish_key(name) in in_file else "**no**"] for name in KNOWN_MISLABELED]
    found = sum(row[1] == "yes" for row in rows)
    return (f"## 6. The ten dishes the old review confirmed as mislabeled\n\n{found} of 10 are in "
            "`conflicts_for_owner.csv` (acceptance: all ten, once the annotation passes have run).\n\n"
            + table(["dish", "in the owner's file"], rows))


# ---------------------------------------------------------------------------------------------
# --draw-gold
# ---------------------------------------------------------------------------------------------
def rank(stratum: str, key: str) -> str:
    return hashlib.sha256(f"{SEED}:{stratum}:{key}".encode()).hexdigest()


def draw_gold(con) -> None:
    """Append the remaining dish strata to dish_sample.v1.jsonl, leaving the lines already there as they are."""
    worklists = common.build_dir() / "worklists"
    for name in ["ingredient_terms.todo.jsonl", "dish_review.todo.jsonl"]:
        if (worklists / name).read_text(encoding="utf-8").strip():
            common.fail(f"{name} is not empty: the strata depend on the finished tables, so draw after both passes")
    path = gold_dir() / "dish_sample.v1.jsonl"
    existing = read_jsonl(path)
    if {item["stratum"] for item in existing} & {stratum for stratum, _ in DISH_STRATA}:
        common.fail(f"{path.name} already has these strata; it is never re-drawn")
    taken = {item["dish_key"] for item in existing}
    conflicts = {row["dish_key"] for row in read_csv(common.build_dir() / "conflicts_for_owner.csv")}
    pools = {
        "untriggered_with_lists": [k for (k,) in con.execute(
            "SELECT dish_key FROM diet_dishes WHERE evidence = 'has_lists' AND len(triggers) = 0").fetchall()],
        "triggered_with_lists": [k for (k,) in con.execute(
            "SELECT dish_key FROM diet_dishes WHERE evidence = 'has_lists' AND len(triggers) > 0").fetchall()],
        "conflict": sorted(conflicts),
    }
    con.execute("CREATE TEMP VIEW lists AS SELECT * FROM diet_lists")  # the name the reviewer's view uses
    view = {row["dish_key"]: row for row in diet.query_dicts(con, diet.REVIEWER_VIEW)}
    drawn = []
    for stratum, k in DISH_STRATA:
        keys = sorted((key for key in pools[stratum] if key not in taken), key=lambda key: rank(stratum, key))[:k]
        taken |= set(keys)
        drawn += [{**view[key], "stratum": stratum} for key in keys]
    drawn.sort(key=lambda item: rank("order", item["dish_key"]))
    with open(common.output_path(path), "a", encoding="utf-8") as handle:
        for item in drawn:
            handle.write(json.dumps(item, ensure_ascii=False) + "\n")
    print(f"appended {len(drawn)} dishes to {path}: " + ", ".join(
        f"{stratum} {sum(1 for d in drawn if d['stratum'] == stratum)}" for stratum, _ in DISH_STRATA))


def main(argv=None) -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--draw-gold", action="store_true", help="append the remaining dish strata to the reference sample")
    args = parser.parse_args(argv)
    con = common.connect()
    if args.draw_gold:
        draw_gold(con)
        return
    report = "\n".join(["# Diet label checks\n",
                        "Generated by `tools/pipeline/checks/diet_checks.py` from the current build. See agents/data-pipeline.md §6.10.\n",
                        old_gold_section(con), old_classifier_section(con), reference_sample_section(con),
                        reliability_section(), coverage_section(con), known_mislabeled_section()])
    common.write_text(common.build_dir() / "checks" / "diet.md", report)
    print(f"wrote {common.build_dir() / 'checks' / 'diet.md'}")


if __name__ == "__main__":
    main()
