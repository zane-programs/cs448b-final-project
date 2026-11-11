"""Stage 5: generic annotation variables (agents/data-pipeline.md §7).

An annotation variable is a judgment about dishes that no source publishes: a cuisine, a dish's
role on the menu, a reviewed merge of two names. Each one lives in versioned, committed files:

    data/annotations/variables.csv                 the registry, one row per variable
    data/annotations/<variable>/taxonomy.v1.csv    the allowed values: value, definition, notes
    data/annotations/<variable>/labels.v1.csv      one label per key, with how it was produced and why
    data/annotations/<variable>/gold.v1.csv        optional: hand labels to measure the labels against

This stage checks those files and turns the labels of the active variables into one table; the
`menu` view then carries a column <variable> and <variable>_method for each of them. Nothing is
annotated yet, so today it writes an empty table and an empty evaluation, and passes.

A version is immutable once active: variables.csv records the SHA-256 of its labels file, and a
file that no longer matches stops the build. A change is a new version (labels.v2.csv).

The diet labels follow the same conventions with tables of their own shape (§6). They are listed
in the registry so that it names every variable, and built by stage 5b, not here.

Reads   data/annotations/variables.csv and the files it names; the menu view (stages 2-4)
Writes  data/build/5_annotations.parquet     one row per active variable and key
        data/build/5_annotation_eval.json    per variable: coverage, method mix, accuracy against gold
"""
import csv
import hashlib
import re
from pathlib import Path

import pyarrow as pa

from pipeline import common

REGISTRY_COLUMNS = ["variable", "key_type", "active_version", "status", "labels_sha256", "description"]
FILE_COLUMNS = {
    "taxonomy": ["value", "definition", "notes"],
    "labels": ["key", "value", "method", "method_detail", "inputs_seen", "justification", "reviewed_by",
               "review_date", "date"],
    "gold": ["key", "value", "annotator", "date", "stratum", "rationale", "second_value"],
}
KEY_TYPES = ["dish_key", "dish_base_key", "recipe_code", "ingredient"]
STATUSES = ["draft", "active", "retired"]
INPUTS_SEEN = ["name", "name+ingredients", "name+allergens"]
# observed_from_source, rule, human, lookup:<database>, llm:<model id>
METHOD_PATTERN = r"^(observed_from_source|rule|human|lookup:\S+|llm:\S+)$"
# Variables built by a stage of their own.
OWN_STAGE = {"diet": "stage 5b (tools/pipeline/diet.py)"}

STATEMENTS = [
    # 1. The labels of the active variables. This is the table the menu view joins.
    #    A label counts as reviewed when a person made it or checked it.
    ("annotations", """
        SELECT l.variable, v.active_version AS version, l.key, l.value, l.method,
               l.method = 'human' OR l.reviewed_by IS NOT NULL AS reviewed
        FROM labels l
        JOIN variables v USING (variable)
        WHERE v.status = 'active'"""),

    # 2. Every offering with the key each variable would label it by. An ingredient-keyed
    #    variable labels terms, not offerings, so it has no row here.
    ("offering_keys", """
        SELECT v.variable, o.dish_key,
               CASE v.key_type WHEN 'dish_key' THEN o.dish_key
                               WHEN 'dish_base_key' THEN o.dish_base_key
                               WHEN 'recipe_code' THEN o.recipe_code END AS key
        FROM menu o
        CROSS JOIN variables v
        WHERE v.key_type <> 'ingredient'"""),

    # 3. ... and the label it gets (NULL where its key has none).
    ("labelled_offerings", """
        SELECT k.variable, k.dish_key, k.key, l.value, l.method
        FROM offering_keys k
        LEFT JOIN labels l USING (variable, key)"""),
]

# Things that must not happen. Each query lists violations; any row stops the build.
CHECKS = [
    ("a taxonomy that does not list unknown and not_applicable (both are always allowed)",
     """SELECT v.variable, x.value FROM variables v CROSS JOIN (VALUES ('unknown'), ('not_applicable')) x(value)
        WHERE NOT EXISTS (SELECT 1 FROM taxonomy t WHERE t.variable = v.variable AND t.value = x.value)"""),
    ("a taxonomy value listed twice",
     "SELECT variable, value FROM taxonomy GROUP BY ALL HAVING count(*) > 1"),
    ("a label without a key or a value",
     "SELECT variable, key, value FROM labels WHERE key IS NULL OR value IS NULL"),
    ("a key labelled twice in one labels file",
     "SELECT variable, key FROM labels GROUP BY ALL HAVING count(*) > 1"),
    ("a label whose value is not in its variable's taxonomy",
     """SELECT l.variable, l.key, l.value FROM labels l
        WHERE NOT EXISTS (SELECT 1 FROM taxonomy t WHERE t.variable = l.variable AND t.value = l.value)"""),
    ("a label with an unknown method (observed_from_source, rule, human, lookup:<database>, llm:<model id>)",
     f"SELECT variable, key, method FROM labels WHERE method IS NULL OR NOT regexp_matches(method, '{METHOD_PATTERN}')"),
    (f"a label whose inputs_seen is not one of {', '.join(INPUTS_SEEN)}",
     f"SELECT variable, key, inputs_seen FROM labels WHERE inputs_seen IS NULL OR inputs_seen NOT IN {tuple(INPUTS_SEEN)}"),
    ("a gold key listed twice",
     "SELECT variable, key FROM gold GROUP BY ALL HAVING count(*) > 1"),
    ("a gold value or second_value that is not in its variable's taxonomy",
     """SELECT g.variable, g.key, v.value FROM gold g, unnest([g.value, g.second_value]) v(value)
        WHERE v.value IS NOT NULL
          AND NOT EXISTS (SELECT 1 FROM taxonomy t WHERE t.variable = g.variable AND t.value = v.value)"""),
]


def read_annotation_csv(path: Path, columns: list[str]) -> list[dict]:
    """Rows of an annotation file, blank cells as None. The header must be exactly `columns`."""
    if not path.exists():
        common.fail(f"annotation file not found: {path}")
    with open(path, newline="", encoding="utf-8") as handle:
        reader = csv.DictReader(handle)
        if reader.fieldnames != columns:
            common.fail(f"{path}: columns are {reader.fieldnames}, expected {columns}")
        rows = list(reader)
    for number, row in enumerate(rows, start=2):
        if None in row or None in row.values():
            common.fail(f"{path}, line {number}: {len(columns)} cells expected")
    return [{column: row[column].strip() or None for column in columns} for row in rows]


def check_registry(registry: list[dict], menu_columns: set[str]) -> None:
    """The registry's own rules, checked before any file it names is opened."""
    seen = set()
    for entry in registry:
        name = entry["variable"] or ""
        where = f"data/annotations/variables.csv, variable {name!r}"
        if not re.fullmatch(r"[a-z][a-z0-9_]*", name):
            common.fail(f"{where}: a variable name is lower-case letters, digits and _ (it becomes a menu column)")
        if name in seen:
            common.fail(f"{where}: listed twice")
        seen.add(name)
        if name in menu_columns:
            common.fail(f"{where}: the menu view already has a column of that name")
        if entry["key_type"] not in KEY_TYPES:
            common.fail(f"{where}: key_type {entry['key_type']!r} is not one of {KEY_TYPES}")
        if entry["status"] not in STATUSES:
            common.fail(f"{where}: status {entry['status']!r} is not one of {STATUSES}")
        if not re.fullmatch(r"v[0-9]+", entry["active_version"] or ""):
            common.fail(f"{where}: active_version {entry['active_version']!r} is not of the form v1, v2, ...")


def check_active_version_unchanged(entry: dict) -> None:
    """An active version is immutable: its labels file must still have the SHA-256 the registry recorded."""
    path = common.annotations_dir() / entry["variable"] / f"labels.{entry['active_version']}.csv"
    digest = hashlib.sha256(path.read_bytes()).hexdigest()
    if entry["labels_sha256"] != digest:
        common.fail(f"{path}: its SHA-256 is {digest}, but data/annotations/variables.csv records "
                    f"{entry['labels_sha256']} for active version {entry['active_version']} of {entry['variable']!r}. "
                    "An active version is never edited; put the change in a new version")


def evaluate(con, entry: dict) -> dict:
    """How much of the menu a variable labels, by which methods, and how well, against its gold set."""
    name = entry["variable"]

    def one(query):
        return con.execute(query, [name]).fetchall()

    keys = one("SELECT count(*) FROM labels WHERE variable = ?")[0][0]
    known_names, known_offerings = one("""
        SELECT round(count(DISTINCT dish_key) FILTER (WHERE value <> 'unknown') / count(DISTINCT dish_key), 4),
               round(count(*) FILTER (WHERE value <> 'unknown') / count(*), 4)
        FROM labelled_offerings WHERE variable = ?""")[0] if entry["key_type"] != "ingredient" else (None, None)
    method_shares = one("""
        SELECT coalesce(method, 'none'), round(count(*) / sum(count(*)) OVER (), 4)
        FROM labelled_offerings WHERE variable = ? GROUP BY 1 ORDER BY 1""")

    # Each gold key with its label and its number of offerings (the weight of a mistake on it).
    gold = one("""
        SELECT g.value, l.value, g.second_value, (SELECT count(*) FROM labelled_offerings o
                                                  WHERE o.variable = g.variable AND o.key = g.key)
        FROM gold g LEFT JOIN labels l USING (variable, key)
        WHERE g.variable = ? ORDER BY g.key""")
    labelled = [(truth, label, weight) for truth, label, _, weight in gold if label is not None]
    second = [(truth, other) for truth, _, other, _ in gold if other is not None]

    def share(hits, total):
        return round(hits / total, 4) if total else None

    per_class = {}
    for value in sorted({truth for truth, _, _ in labelled} | {label for _, label, _ in labelled}):
        both = sum(1 for truth, label, _ in labelled if truth == value and label == value)
        per_class[value] = {"precision": share(both, sum(1 for _, label, _ in labelled if label == value)),
                            "recall": share(both, sum(1 for truth, _, _ in labelled if truth == value))}
    return {
        "variable": name, "version": entry["active_version"], "status": entry["status"], "key_type": entry["key_type"],
        "keys": keys,
        "share_of_dish_names_known": known_names,
        "share_of_offerings_known": known_offerings,
        "method_share_of_offerings": dict(method_shares),
        "gold": None if not gold else {
            "keys": len(gold),
            "labelled": len(labelled),
            "accuracy": share(sum(1 for truth, label, _ in labelled if truth == label), len(labelled)),
            "accuracy_by_offerings": share(sum(w for truth, label, w in labelled if truth == label),
                                           sum(w for _, _, w in labelled)),
            "per_class": per_class,
            "second_annotator": {"keys": len(second), "agreement": share(sum(1 for a, b in second if a == b), len(second))},
        },
    }


def run() -> None:
    print("stage 5: annotations")
    con = common.connect(before_stage=5)

    # The registry. No registry, or one that lists only diet, means no generic variable.
    registry_path = common.annotations_dir() / "variables.csv"
    registry = read_annotation_csv(registry_path, REGISTRY_COLUMNS) if registry_path.exists() else []
    check_registry(registry, {column for column, *_ in con.execute("DESCRIBE menu").fetchall()})
    variables = [entry for entry in registry if entry["variable"] not in OWN_STAGE and entry["status"] != "retired"]

    # Each variable's files at its active version, stacked into one table per kind of file.
    files = {kind: [] for kind in FILE_COLUMNS}
    for entry in variables:
        folder = common.annotations_dir() / entry["variable"]
        for kind, columns in FILE_COLUMNS.items():
            path = folder / f"{kind}.{entry['active_version']}.csv"
            if kind == "gold" and not path.exists():
                continue  # a gold set is optional
            files[kind] += [{"variable": entry["variable"], **row} for row in read_annotation_csv(path, columns)]
        if entry["status"] == "active":
            check_active_version_unchanged(entry)
    for kind, columns in [("variables", REGISTRY_COLUMNS), *[(kind, ["variable", *c]) for kind, c in FILE_COLUMNS.items()]]:
        rows = variables if kind == "variables" else files[kind]
        con.register(kind, pa.Table.from_pylist(rows, schema=pa.schema([(c, pa.string()) for c in columns])))

    for message, query in CHECKS:
        common.must_be_empty(con, query, f"annotations: {message}")
    common.run_statements(con, STATEMENTS)
    common.write_table(con, "annotations", "SELECT * FROM annotations ORDER BY variable, key")
    evaluation = [evaluate(con, entry) for entry in sorted(variables, key=lambda entry: entry["variable"])]
    common.write_json(common.build_dir() / "5_annotation_eval.json", evaluation)
    print(f"  {len(variables)} generic variables, {common.count(con, 'annotations'):,} active labels")
    con.close()


if __name__ == "__main__":
    run()
