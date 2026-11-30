"""Stage 6: the browser's data files (agents/data-pipeline.md §8).

Each file in tools/pipeline/tables/ is one browser table: a header saying what a row is and what every
column means, then one SELECT over the views of common.connect(). Adding a table is adding a
file; nothing else changes. For each file this stage runs the query, checks the result against
the contract below and writes public/data/<name>.json. Then it writes

    public/data/catalog.json   what the data is: the snapshot it was built from, every source with
                               its credit line, the annotation files, and each table's columns with
                               type, nullability, provenance class and description
    src/data/data-types.ts          one TypeScript row interface per table, made from the same catalog,
                               so the article's types and the files cannot drift apart

A table file:

    -- grain: month x hall x source                  what one row is
    -- shape: rows                                   rows: [{col: value}, ...]; columns: {col: [values]}
    -- scope: every service                          optional: what the query filters out
    -- col month derived Calendar month, YYYY-MM     one line per result column: name, class, description
    SELECT ... ORDER BY ...

The stage stops, naming the table and the column, when: a result column has no `-- col` line or
a line names no result column; a class is not one of the four; a column with the name of a build
table column is given another class than schema.csv gives it (a column passed through keeps its
class, so a computed column needs a name of its own); a floating value is not rounded; a date is
not cast to text; the query does not end in ORDER BY; a column is named photo_url or any output
contains the Stanfood photo host (owner decision: photos never leave the build tables).

    uv run tools/pipeline/export.py           write the files
    uv run tools/pipeline/build.py --check    build them in memory; fail if any differs from the files on disk

Reads   the build tables through common.connect(), data/build/1_inputs.json, data/build/5_annotation_eval.json,
        tools/pipeline/reference/, data/annotations/, tools/pipeline/tables/*.sql
Writes  public/data/<table>.json, public/data/catalog.json, src/data/data-types.ts
"""
import csv
import hashlib
import itertools
import json
import math
import os
import re
from decimal import Decimal
from pathlib import Path

import duckdb

from pipeline import common

# Files in public/data/ that stage 7 (all_dishes.py) writes and checks; this stage leaves them alone.
STAGE_7_FILES = {"all_dishes.csv", "all_dishes.csv.gz", "ingredients.csv"}
# Stanfood serves its photos from this host. No exported string may contain it (§8.3).
PHOTO_HOST = "convex.cloud"
# One sentence per provenance class, for the site to show (§4.1).
PROVENANCE_CLASSES = {
    "observed": "Published by a source; at most format-normalized, or corrected by a named rule.",
    "derived": "Computed from observed values by a counting or lookup rule, with no judgment.",
    "inferred": "The output of a heuristic about meaning, a reference-database lookup, or a model.",
    "annotated": "A human decision: a curated reference row, a hand label, an owner confirmation.",
}
# DuckDB result types and the catalog type each becomes (§8.1). DATE is missing on purpose: a
# table casts dates to ISO text in its SQL, so the file shows exactly what the browser receives.
CATALOG_TYPES = {"VARCHAR": "string", "BOOLEAN": "boolean", "VARCHAR[]": "string[]", "DOUBLE": "number",
                 "FLOAT": "number", **{t: "number" for t in ["TINYINT", "SMALLINT", "INTEGER", "BIGINT", "HUGEINT",
                                                             "UTINYINT", "USMALLINT", "UINTEGER", "UBIGINT"]}}
# A floating value must be round()ed in the SQL to at most this many decimal places.
MAX_DECIMALS = 6
# The diet labels rest on the Open Food Facts taxonomy, whose licence asks for this line (§6.3).
OPEN_FOOD_FACTS_ATTRIBUTION = "Ingredient taxonomy © Open Food Facts contributors, ODbL 1.0"


def tables_dir() -> Path:
    return Path(os.environ.get("DINING_TABLES_DIR", common.REPO / "tools" / "pipeline" / "tables")).resolve()


def data_types_path() -> Path:
    return Path(os.environ.get("DINING_DATA_TYPES", common.REPO / "src" / "data" / "data-types.ts")).resolve()


def json_text(value) -> str:
    """The JSON format of §2.3, as common.write_json writes it: the text is needed for its hash."""
    return json.dumps(value, ensure_ascii=False, separators=(",", ":")) + "\n"


def sha256_of(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def has_view(con, name: str) -> bool:
    return con.execute("SELECT count(*) FROM information_schema.tables WHERE table_name = ?", [name]).fetchall()[0][0] > 0


# ---------------------------------------------------------------------------------------------
# One table: read its file, run its query, check the result, encode it.
# ---------------------------------------------------------------------------------------------
def read_table_file(path: Path) -> dict:
    """The header and the query of tools/pipeline/tables/<name>.sql."""
    name = path.stem
    if not re.fullmatch(r"[a-z][a-z0-9_]*", name):
        common.fail(f"{path.name}: a table name is lower-case letters, digits and _")
    lines = path.read_text(encoding="utf-8").splitlines()
    header = list(itertools.takewhile(lambda line: line.startswith("--"), lines))
    table = {"name": name, "grain": "", "shape": "", "scope": "", "columns": [], "sql": "\n".join(lines[len(header):])}
    for line in header:
        if keyed := re.fullmatch(r"--\s*(grain|shape|scope):\s*(.*)", line):
            table[keyed[1]] = keyed[2].strip()
        elif column := re.fullmatch(r"--\s*col\s+(\S+)\s+(\S+)\s+(\S.*)", line):
            table["columns"].append({"name": column[1], "provenance": column[2], "description": column[3].strip()})
        elif re.match(r"--\s*col\b", line):
            common.fail(f"table {name}: `{line}` needs a column name, a class and a description")
        # any other comment line in the header is free text
    if not table["grain"]:
        common.fail(f"table {name}: the header has no `-- grain:` line")
    if table["shape"] not in ("rows", "columns"):
        common.fail(f"table {name}: `-- shape:` must be rows or columns, not {table['shape']!r}")
    return table


def ends_in_order_by(sql: str) -> bool:
    """True if the query's last top-level clause is ORDER BY (not one inside a window or subquery)."""
    code = re.sub(r"--[^\n]*", "", sql)
    clauses = list(re.finditer(r"\border\s+by\b", code, re.I))
    before = code[:clauses[-1].start()] if clauses else ""
    return bool(clauses) and before.count("(") == before.count(")")


def schema_classes() -> dict[str, set[str]]:
    """Column name -> the provenance classes schema.csv gives columns of that name."""
    classes = {}
    for row in common.read_reference("schema"):
        classes.setdefault(row["column"], set()).add(row["provenance"])
    return classes


def check_header(table: dict, result_columns: list[str], classes: dict[str, set[str]]) -> None:
    name = table["name"]
    declared = [column["name"] for column in table["columns"]]
    for column in result_columns:
        if column not in declared:
            common.fail(f"table {name}, column {column}: the result has this column but the header has no `-- col {column}` line")
    for column in declared:
        if column not in result_columns:
            common.fail(f"table {name}, column {column}: the header's `-- col {column}` line names no column of the result")
    if len(set(result_columns)) != len(result_columns) or declared != result_columns:
        common.fail(f"table {name}: the `-- col` lines must list the result's columns once each, in its order: {result_columns}")
    for column in table["columns"]:
        where = f"table {name}, column {column['name']}"
        if not re.fullmatch(r"[a-z_][a-z0-9_]*", column["name"]):
            common.fail(f"{where}: a column name is lower-case letters, digits and _ (it becomes a TypeScript field)")
        if column["name"] == "photo_url":
            common.fail(f"{where}: photo URLs are never exported (owner decision, §8.3)")
        if column["provenance"] not in PROVENANCE_CLASSES:
            common.fail(f"{where}: class {column['provenance']!r} is not one of {list(PROVENANCE_CLASSES)}")
        known = classes.get(column["name"])
        if known and column["provenance"] not in known:
            common.fail(f"{where}: declared {column['provenance']}, but schema.csv gives columns named {column['name']} "
                        f"the class {' / '.join(sorted(known))}. A column passed through keeps its class; "
                        "a computed column needs a name of its own")


def json_value(value, where: str):
    """A result value as it goes into the JSON file, after the checks that apply to it."""
    if isinstance(value, Decimal):
        value = float(value)
    if isinstance(value, float) and (not math.isfinite(value) or value != round(value, MAX_DECIMALS)):
        common.fail(f"{where}: the value {value!r} is not rounded; round() floating columns in the SQL "
                    f"(at most {MAX_DECIMALS} decimal places), so the file is the same on every machine")
    strings = value if isinstance(value, list) else [value]
    if any(isinstance(text, str) and PHOTO_HOST in text for text in strings):
        common.fail(f"{where}: a value contains the Stanfood photo host ({PHOTO_HOST}); photos never leave the build tables")
    return value


def export_table(con, table: dict, classes: dict[str, set[str]]) -> tuple[str, dict]:
    """Run one table's query and return its file's text and its catalog entry."""
    name = table["name"]
    if not ends_in_order_by(table["sql"]):
        common.fail(f"table {name}: the query must end in ORDER BY; the order of the rows is part of the file")
    try:
        relation = con.sql(table["sql"])
    except duckdb.Error as error:
        common.fail(f"table {name}: the query fails: {error}")
    check_header(table, relation.columns, classes)
    rows = relation.fetchall()

    columns, values = [], {}
    for index, (spec, duckdb_type) in enumerate(zip(table["columns"], map(str, relation.types))):
        where = f"table {name}, column {spec['name']}"
        if duckdb_type not in CATALOG_TYPES:
            hint = "cast it to ISO text in the SQL, e.g. strftime(date, '%Y-%m-%d')" if duckdb_type.startswith(("DATE", "TIME")) \
                else "cast it to VARCHAR, a number, BOOLEAN or VARCHAR[]"
            common.fail(f"{where}: type {duckdb_type} has no JSON form here; {hint}")
        values[spec["name"]] = [json_value(row[index], where) for row in rows]
        columns.append({"name": spec["name"], "type": CATALOG_TYPES[duckdb_type],
                        "nullable": any(value is None for value in values[spec["name"]]),
                        "provenance": spec["provenance"], "description": spec["description"]})

    if table["shape"] == "rows":
        text = json_text([dict(zip(values, row)) for row in zip(*values.values())])
    else:
        text = json_text(values)
    # A table with a column named date or month says which dates it covers.
    dates = sorted(v for v in values.get("date", values.get("month", [])) if v is not None)
    entry = {"file": f"{name}.json", "sha256": hashlib.sha256(text.encode("utf-8")).hexdigest(),
             "bytes": len(text.encode("utf-8")), "grain": table["grain"], "scope": table["scope"],
             "shape": table["shape"], "row_count": len(rows),
             "first_date": dates[0] if dates else None, "last_date": dates[-1] if dates else None,
             "columns": columns}
    return text, entry


# ---------------------------------------------------------------------------------------------
# The catalog's snapshot: which inputs, sources and annotations the data was built from (§8.2).
# ---------------------------------------------------------------------------------------------
SOURCES = """
WITH ingested AS (SELECT source, min(date) AS first_date, max(date) AS last_date, count(*) AS n FROM source_rows GROUP BY source),
     unified AS (SELECT source, count(*) AS n FROM offerings GROUP BY source)
SELECT s.source, s.tier, s.kind, s.priority, strftime(i.first_date, '%Y-%m-%d'), strftime(i.last_date, '%Y-%m-%d'),
       coalesce(i.n, 0), coalesce(u.n, 0), s.name, s.author, s.url, s.attribution
FROM ref_sources s
LEFT JOIN ingested i USING (source)
LEFT JOIN unified u USING (source)
ORDER BY s.priority
"""
# Rows each named rule touched: corrections are marked on the source rows they changed (stage 1),
# exclusions are recorded per source and service in source_coverage (stage 2).
DEFECTS_APPLIED = """
SELECT id, sum(n)::BIGINT
FROM (SELECT id, count(*) AS n FROM (SELECT unnest(adjustments) AS id FROM source_rows) GROUP BY id
      UNION ALL
      SELECT defect_id, sum(n_rows) FROM source_coverage WHERE defect_id IS NOT NULL GROUP BY defect_id)
GROUP BY id
ORDER BY id
"""


def source_entries(con, inputs: dict) -> list[dict]:
    files = {}
    for record in inputs["files"]:
        count, size = files.get(record["source"], (0, 0))
        files[record["source"]] = (count + 1, size + record["bytes"])
    entries = []
    for source, tier, kind, priority, first, last, ingested, unified, name, author, url, attribution in con.execute(SOURCES).fetchall():
        n_files, n_bytes = files.get(source, (0, 0))
        entries.append({"source": source, "tier": tier, "kind": kind, "priority": priority,
                        "files": n_files, "bytes": n_bytes, "first_date": first, "last_date": last,
                        "rows_ingested": ingested, "rows_in_unified": unified,
                        "name": name, "author": author, "url": url, "attribution": attribution})
    return entries


def annotation_files(folder: Path, paths: list[Path]) -> list[dict]:
    entries = []
    for path in paths:
        with open(path, newline="", encoding="utf-8") as handle:
            rows = sum(1 for _ in csv.DictReader(handle))
        entries.append({"file": path.relative_to(folder).as_posix(), "sha256": sha256_of(path), "rows": rows})
    return entries


def annotation_entries(con) -> list[dict]:
    """One entry per annotation variable that reaches the menu view: the generic variables of
    stage 5, and the diet labels of stage 5b when they have been built."""
    entries = []
    if has_view(con, "annotations"):
        evaluation = {e["variable"]: e for e in json.loads((common.build_dir() / "5_annotation_eval.json").read_text())}
        for variable, version, all_reviewed in con.execute(
                "SELECT variable, any_value(version), bool_and(reviewed) FROM annotations GROUP BY variable ORDER BY variable").fetchall():
            folder = common.annotations_dir() / variable
            paths = [folder / f"{kind}.{version}.csv" for kind in ("taxonomy", "labels", "gold")]
            entries.append({"variable": variable, "files": annotation_files(folder, [p for p in paths if p.exists()]),
                            # annotated only if a person made or checked every label (§7)
                            "class": "annotated" if all_reviewed else "inferred",
                            "method_share_of_offerings": evaluation[variable]["method_share_of_offerings"],
                            "attribution": ""})
    if has_view(con, "diet_offerings"):
        folder = common.annotations_dir() / "diet"
        # the files the labels are built from; the gold sets and raw model runs are checks, not inputs
        paths = sorted([*folder.glob("*.csv"), *folder.glob("seed/*.csv")])
        # One entry per label: the precedence of §6.7 runs separately for vegetarian and vegan, so
        # each has its own basis column and its own mix of evidence.
        for label in ("vegetarian", "vegan"):
            shares = con.execute(f"""SELECT coalesce(final_{label}_basis, 'none'), round(count(*) / sum(count(*)) OVER (), 4)
                                     FROM diet_offerings GROUP BY 1 ORDER BY 1""").fetchall()
            entries.append({"variable": f"diet_{label}", "files": annotation_files(folder, paths),
                            # annotated only where the owner decided every label (§6.7)
                            "class": "annotated" if [basis for basis, _ in shares] == ["owner"] else "inferred",
                            "method_share_of_offerings": dict(shares),
                            "attribution": OPEN_FOOD_FACTS_ATTRIBUTION if (folder / "seed" / "off_terms.csv").exists() else ""})
    return sorted(entries, key=lambda entry: entry["variable"])


def snapshot(con) -> dict:
    inputs_path = common.build_dir() / "1_inputs.json"
    if not inputs_path.exists():
        common.fail(f"{inputs_path} is missing; run stage 1 first")
    inputs = json.loads(inputs_path.read_text(encoding="utf-8"))
    # The reference files, hashed one by one and then together, in name order.
    reference = "\n".join(f"{sha256_of(path)}  {path.name}" for path in sorted(common.reference_dir().glob("*.csv")))
    offerings, services, dishes, first, last = con.execute("""
        SELECT (SELECT count(*) FROM offerings), (SELECT count(*) FROM services), (SELECT count(*) FROM dishes),
               (SELECT strftime(min(date), '%Y-%m-%d') FROM offerings), (SELECT strftime(max(date), '%Y-%m-%d') FROM offerings)
        """).fetchall()[0]
    return {
        "id": inputs["inputs_sha256"][:12],
        "inputs_sha256": inputs["inputs_sha256"],
        "reference_sha256": hashlib.sha256(reference.encode("utf-8")).hexdigest(),
        "sources": source_entries(con, inputs),
        "annotations": annotation_entries(con),
        "unified": {"offerings": offerings, "services": services, "dishes": dishes, "first_date": first, "last_date": last,
                    "defects_applied": dict(con.execute(DEFECTS_APPLIED).fetchall())},
    }


# ---------------------------------------------------------------------------------------------
# src/data/data-types.ts: one row interface per table.
# ---------------------------------------------------------------------------------------------
def typescript(catalog: dict) -> str:
    def doc(text: str) -> str:  # text inside /** ... */
        return text.replace("*/", "*\\/")

    lines = ["// GENERATED by `uv run pipeline/build.py`. Do not edit by hand.", f"// Snapshot {catalog['snapshot']['id']}", ""]
    row_types = {}
    for name, table in catalog["tables"].items():
        row_types[name] = "".join(part.capitalize() for part in name.split("_")) + "Row"
        scope = f" Scope: {table['scope'].rstrip('.')}." if table["scope"] else ""
        lines += [f"/** {doc(table['grain'].rstrip('.'))}.{doc(scope)} */", f"export interface {row_types[name]} {{"]
        for column in table["columns"]:
            nullable = " | null" if column["nullable"] else ""
            lines += [f"  /** {doc(column['description'])} [{column['provenance']}] */",
                      f"  {column['name']}: {column['type']}{nullable};"]
        lines += ["}", ""]
    lines.append("/** Table name → row type. */")
    if row_types:
        lines += ["export interface Tables {", *[f"  {name}: {row_type};" for name, row_type in row_types.items()], "}"]
    else:
        lines.append("export interface Tables {}")
    return "\n".join(lines) + "\n"


# ---------------------------------------------------------------------------------------------
# The stage.
# ---------------------------------------------------------------------------------------------
def report_contract_changes(previous: dict, catalog: dict) -> None:
    """A table, column or type is never changed silently (§8.3): say what the article will lose."""
    for name, table in previous.get("tables", {}).items():
        if name not in catalog["tables"]:
            print(f"  table removed: {name}")
            continue
        now = {column["name"]: column["type"] for column in catalog["tables"][name]["columns"]}
        for column in table["columns"]:
            if column["name"] not in now:
                print(f"  column removed: {name}.{column['name']}")
            elif now[column["name"]] != column["type"]:
                print(f"  column retyped: {name}.{column['name']} {column['type']} -> {now[column['name']]}")


def shown(path: Path) -> str:
    return path.relative_to(common.REPO).as_posix() if common.REPO in path.parents else str(path)


def run(check: bool = False) -> None:
    print("stage 6: export" + (" --check" if check else ""))
    con = common.connect(before_stage=6)
    if not has_view(con, "menu"):
        common.fail("the tables of stages 1-4 are missing from data/build/; run `uv run tools/pipeline/build.py` first")
    if "photo_url" in [column for column, *_ in con.execute("DESCRIBE menu").fetchall()]:
        common.fail("the menu view has a photo_url column; photos never leave the build tables (§8.3)")

    # Every output, as text, before anything is written: the browser tables, then the catalog
    # that describes them, then the TypeScript types made from the catalog.
    public = common.public_dir()
    outputs, tables = {}, {}
    classes = schema_classes()
    for path in sorted(tables_dir().glob("*.sql")):
        table = read_table_file(path)
        outputs[public / f"{table['name']}.json"], tables[table["name"]] = export_table(con, table, classes)
    catalog = {"catalog_version": 1, "snapshot": snapshot(con), "provenance_classes": PROVENANCE_CLASSES, "tables": tables}
    outputs[public / "catalog.json"] = json_text(catalog)
    outputs[data_types_path()] = typescript(catalog)
    con.close()
    for path, text in outputs.items():  # the photo rule, once more over everything, keys included
        if PHOTO_HOST in text:
            common.fail(f"{path.name} would contain the Stanfood photo host ({PHOTO_HOST}); photos never leave the build tables")

    previous = public / "catalog.json"
    if previous.exists():
        report_contract_changes(json.loads(previous.read_text(encoding="utf-8")), catalog)
    # public/data/ holds the catalog, the files it lists and stage 7's files, nothing else.
    stale = sorted(path for path in public.glob("*") if path.is_file() and not path.name.startswith(".")
                   and path not in outputs and path.name not in STAGE_7_FILES) if public.is_dir() else []

    if check:
        differences = [f"{shown(path)} is missing" for path in outputs if not path.exists()]
        differences += [f"{shown(path)} differs" for path, text in outputs.items()
                        if path.exists() and path.read_bytes() != text.encode("utf-8")]
        differences += [f"{shown(path)} is not a file this build writes" for path in stale]
        if differences:
            common.fail("--check: the files on disk are not what data/build/ produces:\n  " + "\n  ".join(differences)
                        + "\n(`uv run tools/pipeline/build.py --from 6` rewrites them)")
        print(f"  {len(outputs)} files match what data/build/ produces (snapshot {catalog['snapshot']['id']})")
        return

    for path, text in outputs.items():
        common.write_text(path, text)
    for path in stale:
        print(f"  removed {shown(path)}: no table file produces it")
        path.unlink()
    for name, entry in tables.items():
        print(f"  {name:<24} {entry['row_count']:>7,} rows {entry['bytes']:>10,} bytes")
    print(f"  catalog.json and {shown(data_types_path())}, snapshot {catalog['snapshot']['id']}")


if __name__ == "__main__":
    run()
