"""Shared helpers for every stage of the pipeline (agents/data-pipeline.md §2).

In reading order: where things live, the read-only guard, reading inputs, the vocabulary of
halls / meals / allergens / diet tags, dish-name keys, academic terms, the table schema and
writers, and the DuckDB connection with its views.
"""
import csv
import datetime
import hashlib
import json
import os
import re
import unicodedata
from pathlib import Path

import duckdb
import pyarrow as pa
import pyarrow.parquet as pq

REPO = Path(__file__).resolve().parents[2]


# ---------------------------------------------------------------------------------------------
# Paths. Each one can be redirected with an environment variable; the tests use that to run the
# whole build on the fixture tree with outputs in a temporary directory.
# ---------------------------------------------------------------------------------------------
def _dir(variable: str, default: Path) -> Path:
    return Path(os.environ.get(variable, default)).expanduser().resolve()


def data_dir() -> Path:
    """The raw inputs: the mirrors of other people's scrapes and the laptop collector's menus.
    A tracked copy of the files the adapters read, made by sync_sources.py from the folder the
    collector writes to (~/stanford-dining-data-exploration). The build never writes here."""
    return _dir("DINING_DATA_DIR", REPO / "data" / "sources")


def collected_dir() -> Path:
    """Menus this repository's own scripts collected (tracked): the archive a GitHub Action
    gathered on 2026-11-10 and 11-11 before it was retired, and the Stanfood days fetched with
    tools/collector/collect_stanfood.py. Optional: when it is absent the build reads the data
    directory alone."""
    return _dir("DINING_COLLECTED_DIR", REPO / "data" / "collected")


def old_pipeline_dir() -> Path:
    """The tables of the pipeline this one replaced (dishes.parquet, all_source_rows.parquet).
    They are not in the repository; only the comparison scripts in checks/ read them, and each
    says so when the folder is absent."""
    return _dir("DINING_OLD_PIPELINE_DIR", Path("~/stanford-dining-data-exploration/data/unified"))


def build_dir() -> Path:
    """Intermediate tables (git-ignored)."""
    return _dir("DINING_BUILD_DIR", REPO / "data" / "build")


def reference_dir() -> Path:
    """Curated CSV inputs; every row has a reason."""
    return _dir("DINING_REFERENCE_DIR", REPO / "tools" / "pipeline" / "reference")


def annotations_dir() -> Path:
    return _dir("DINING_ANNOTATIONS_DIR", REPO / "data" / "annotations")


def public_dir() -> Path:
    """The browser's data files (committed)."""
    return _dir("DINING_PUBLIC_DIR", REPO / "public" / "data")


def out_dir() -> Path:
    """Where the EDA scripts write figures and CSVs: data/build/eda/, or the folder EDA_OUT_DIR names."""
    directory = _dir("EDA_OUT_DIR", build_dir() / "eda")
    output_path(directory).mkdir(exist_ok=True)
    return directory


def fail(message: str):
    """Stop the build. Anything unexpected ends here rather than being skipped."""
    raise SystemExit(f"BUILD FAILED: {message}")


# ---------------------------------------------------------------------------------------------
# Read-only guard. Every file the pipeline writes goes through output_path(), which refuses a
# location inside the data directory: the raw inputs are only ever changed by sync_sources.py.
# ---------------------------------------------------------------------------------------------
def output_path(path) -> Path:
    path = Path(path).expanduser().resolve()
    data = data_dir()
    if path == data or data in path.parents:
        fail(f"refusing to write inside the data directory: {path}")
    path.parent.mkdir(parents=True, exist_ok=True)
    return path


# ---------------------------------------------------------------------------------------------
# Reading inputs. Adapters pass a list that collects one record per file opened; stage 1 writes
# those records to 1_inputs.json so a build can say exactly which bytes it was made from.
# ---------------------------------------------------------------------------------------------
def relative_to_data(path: Path) -> str:
    """How a source_file and 1_inputs.json name an input: relative to the data directory, or
    'collected/...' for a file of data/collected/."""
    path = Path(path).resolve()
    if collected_dir() in path.parents:
        return "collected/" + path.relative_to(collected_dir()).as_posix()
    return path.relative_to(data_dir()).as_posix()


def read_bytes(path: Path, inputs: list) -> bytes:
    try:
        content = Path(path).read_bytes()
    except OSError as error:
        fail(f"cannot read input file {path}: {error}")
    inputs.append({"path": relative_to_data(path), "bytes": len(content),
                   "sha256": hashlib.sha256(content).hexdigest()})
    return content


def read_json(path: Path, inputs: list):
    """A raw file that does not parse stops the build: re-run it, do not skip the file."""
    content = read_bytes(path, inputs)
    try:
        return json.loads(content)
    except ValueError as error:
        fail(f"{relative_to_data(path)}: not valid JSON ({error})")


def read_reference(name: str) -> list[dict]:
    """Rows of tools/pipeline/reference/<name>.csv as dicts of strings."""
    with open(reference_dir() / f"{name}.csv", newline="", encoding="utf-8") as handle:
        return list(csv.DictReader(handle))


def sorted_files(directory: Path, pattern: str) -> list[Path]:
    """Input files in a fixed order. A missing directory is an error, not an empty source."""
    if not directory.is_dir():
        fail(f"input directory not found: {directory}")
    return sorted(directory.glob(pattern))


# ---------------------------------------------------------------------------------------------
# Halls and meals. Lookup is exact: a label nobody has listed stops the build, so that a new
# hall or a typo in a source is noticed instead of being guessed at.
# ---------------------------------------------------------------------------------------------
MEALS = ["Breakfast", "Lunch", "Dinner"]
# R&DE files weekend brunch under "Lunch" (its own "Brunch" slot is always empty), so a source
# that says Brunch means the same service. The source's label is kept in meal_label_raw.
MEAL_LABELS = {"breakfast": "Breakfast", "brunch": "Lunch", "lunch": "Lunch", "dinner": "Dinner"}


def hall_aliases() -> dict[str, str]:
    """Lower-cased label -> canonical hall, from reference/halls.csv."""
    aliases = {}
    for row in read_reference("halls"):
        for alias in [row["hall"], *row["aliases"].split("|")]:
            aliases[alias.strip().lower()] = row["hall"]
    return aliases


def canonical_hall(label: str, aliases: dict[str, str], where: str) -> str:
    hall = aliases.get(str(label).strip().lower())
    if hall is None:
        fail(f"{where}: unknown hall label {label!r} (add it to reference/halls.csv if it is real)")
    return hall


def canonical_meal(label: str, where: str) -> str:
    meal = MEAL_LABELS.get(str(label).strip().lower())
    if meal is None:
        fail(f"{where}: unknown meal label {label!r}")
    return meal


# ---------------------------------------------------------------------------------------------
# Allergen codes and diet tags. Any token outside these sets stops the build so that a new code
# is added on purpose.
# ---------------------------------------------------------------------------------------------
ALLERGEN_CODES = {"COCONUT", "EGG", "FISH", "MILK", "PEANUTS", "SESAME", "SHELLFISH", "SOY", "TREENUTS", "WHEAT"}
ALLERGEN_ALIASES = {"TREENUT": "TREENUTS", "NUTS": "TREENUTS", "PEANUT": "PEANUTS"}
DIET_TAGS = {"vegetarian", "vegan", "gluten-free", "halal"}
# Tokens that carry no information: placeholders for "nothing", a stray label the site puts in
# its allergen list, and kosher (6 tagged rows in all sources; the column was dropped, §4.8).
IGNORED_TOKENS = {"kosher", "none", "none mentioned", "traceallergens", ""}


def allergen_codes(tokens, where: str) -> list[str]:
    """Sorted allergen codes from a source's list of tokens."""
    codes = set()
    for token in tokens:
        if token.strip().lower() in IGNORED_TOKENS:
            continue
        code = token.strip().upper()
        code = ALLERGEN_ALIASES.get(code, code)
        if code not in ALLERGEN_CODES:
            fail(f"{where}: unknown allergen token {token!r}")
        codes.add(code)
    return sorted(codes)


def diet_tags(tokens, where: str) -> set[str]:
    """Diet tags from a source's list of tokens ('Gluten Free', 'gluten_free' and 'gluten-free' are one tag)."""
    tags = set()
    for token in tokens:
        tag = re.sub(r"[ _-]+", "-", token.strip().lower())
        if tag in IGNORED_TOKENS:
            continue
        if tag not in DIET_TAGS:
            fail(f"{where}: unknown diet tag {token!r}")
        tags.add(tag)
    return tags


def tag_columns(tags: set[str], if_absent) -> dict:
    """The four published-tag columns for one dish.

    `if_absent` is what a tag that is not listed means for this source: False for a source that
    shows every tag the official site has, None for one that only records positives (Stanfood).
    R&DE tags a vegan dish only "vegan", so vegan implies vegetarian here.
    """
    return {
        "is_vegetarian": True if tags & {"vegetarian", "vegan"} else if_absent,
        "is_vegan": True if "vegan" in tags else if_absent,
        "is_gluten_free": True if "gluten-free" in tags else if_absent,
        "is_halal": True if "halal" in tags else if_absent,
    }


def split_list(text: str) -> list[str]:
    """A comma-separated field as a list of trimmed tokens ('' -> [])."""
    return [token.strip() for token in text.split(",") if token.strip()]


def collapse_spaces(text) -> str | None:
    """Whitespace collapsed and trimmed; None when there is no text."""
    if text is None:
        return None
    return re.sub(r"\s+", " ", str(text)).strip() or None


# ---------------------------------------------------------------------------------------------
# Dish names (§4.2).
# ---------------------------------------------------------------------------------------------
def dish_key(name: str) -> str:
    """'The same published name': the identity of a dish across days, halls and sources.

    Folds Unicode compatibility forms, curly quotes, whitespace and case, nothing else. This is
    the old pipeline's key, kept unchanged so the regression join against its table is exact.
    """
    name = unicodedata.normalize("NFKC", str(name)).replace("“", '"').replace("”", '"').replace("’", "'")
    return re.sub(r"\s+", " ", name).strip().lower()


# The hall words R&DE puts in a "(Branner)"-style suffix to name a hall's variant of a dish.
HALL_WORDS_IN_NAMES = "branner|ricker|evgr|stern|wilbur|flomo|lakeside|casper|afdc|arrillaga"
_STARRED = re.compile(r"\*+[^*]*\*+")
_HALL_SUFFIX = re.compile(rf"\(({HALL_WORDS_IN_NAMES})[^)]*\)", re.I)
_NOT_HALAL_SUFFIX = re.compile(r"\(not halal[^)]*\)", re.I)
_NOT_HALAL = re.compile(r"\b(not|non)[ -]halal\b", re.I)


def _plain(text: str) -> str:
    """Accents stripped, '&' spelled out, every run of punctuation turned into one space."""
    text = "".join(c for c in unicodedata.normalize("NFKD", text) if not unicodedata.combining(c))
    return re.sub(r"[^a-z0-9]+", " ", text.replace("&", " and ").lower()).strip()


def dish_base_key(key: str) -> str:
    """A looser key that groups variants of one dish: 'panini station (branner)' with
    'panini station', 'beef stew *not halal*' with 'beef stew', 'gluten-free waffles' with
    'gluten free waffles'. Used for grouping only; it never replaces dish_key."""
    stripped = _NOT_HALAL_SUFFIX.sub(" ", _HALL_SUFFIX.sub(" ", _STARRED.sub(" ", key)))
    base = re.sub(r"\b(not halal|non halal|halal)\b", " ", _plain(stripped))
    return re.sub(r"\s+", " ", base).strip() or _plain(key)


def name_marker(key: str) -> str | None:
    """What a suffix in the name says: 'not_halal', 'hall_variant' (the "(Branner)" items are
    that hall's allergen-free variants), or None."""
    if _NOT_HALAL.search(key):
        return "not_halal"
    if _HALL_SUFFIX.search(key):
        return "hall_variant"
    return None


# Names that stand for "whatever the kitchen chose", not for a dish. The old pipeline's pattern,
# unchanged; it is used through the SQL macro is_placeholder(), which stages apply to dish_key
# so that "Chef's" spelled with a curly apostrophe is treated like the straight one. On the real
# data this gives the old pipeline's flag on every row (checked by checks/compare_to_old.py).
PLACEHOLDER = (r"(?i)^\s*(?:chef'?s'?\s+choice|assorted\b|seasonal fruit\b|allergy[- ]friendly items|"
               r"please refer|to be announced|tba\b|menu coming soon)")


# ---------------------------------------------------------------------------------------------
# Academic terms. Fixed approximations of Stanford's calendar, the same ones the EDA used, so a
# term label means the same date range in every year.
# ---------------------------------------------------------------------------------------------
TERM_STARTS = [("Winter", 1, 1), ("Spring", 3, 26), ("Summer", 6, 16), ("Fall", 9, 15)]


def term(date: datetime.date) -> tuple[str, datetime.date]:
    """('2025 Fall', date(2025, 9, 15)) for any day from 2025-09-15 to 2025-12-31."""
    name, month, day = [t for t in TERM_STARTS if (t[1], t[2]) <= (date.month, date.day)][-1]
    return f"{date.year} {name}", datetime.date(date.year, month, day)


def _term_macros() -> list[str]:
    """SQL macros term(d) and term_start(d), generated from TERM_STARTS so there is one definition."""
    latest_first = TERM_STARTS[::-1]
    label = " ".join(f"WHEN strftime(d, '%m-%d') >= '{m:02d}-{day:02d}' THEN '{name}'" for name, m, day in latest_first)
    start = " ".join(f"WHEN strftime(d, '%m-%d') >= '{m:02d}-{day:02d}' THEN make_date(year(d), {m}, {day})"
                     for name, m, day in latest_first)
    return [f"CREATE OR REPLACE MACRO term(d) AS year(d)::VARCHAR || ' ' || CASE {label} END",
            f"CREATE OR REPLACE MACRO term_start(d) AS CASE {start} END"]


# ---------------------------------------------------------------------------------------------
# Stage 1 helpers: the common row (§3.2) and the one correction shared by several adapters.
# ---------------------------------------------------------------------------------------------
NO_TAGS = {"is_vegetarian": None, "is_vegan": None, "is_gluten_free": None, "is_halal": None}


def source_row(halls: dict, *, source, source_file, date, hall_label, meal_label, position, dish_name,
               ingredients=None, allergens=None, trace_allergens=None, tags=NO_TAGS, recipe_code=None,
               stanfood_food_id=None, photo_url=None, captured_on=None, adjustments=()) -> dict:
    """One dish listed in one service by one source. Adapters pass what their source has; the
    rest stays NULL. Keys are in schema.csv order."""
    name = str(dish_name).strip()
    if not name:
        fail(f"{source_file}: a dish with an empty name ({date}, {hall_label}, {meal_label})")
    return {
        "source": source, "source_file": source_file, "date": date,
        "hall": canonical_hall(hall_label, halls, source_file), "meal": canonical_meal(meal_label, source_file),
        "hall_label_raw": str(hall_label), "meal_label_raw": str(meal_label),
        "position": position, "dish_name": name, "dish_key": dish_key(name),
        "ingredients": collapse_spaces(ingredients), "allergens": allergens, "trace_allergens": trace_allergens,
        **tags, "recipe_code": recipe_code or None, "stanfood_food_id": stanfood_food_id, "photo_url": photo_url,
        "captured_on": captured_on, "adjustments": sorted(adjustments),
    }


HALAL_MIN_ROWS = 20


def halal_not_emitted(rows: list[dict]) -> None:
    """Defect halal_not_emitted, applied by every adapter of an official-site scrape.

    R&DE stopped emitting the halal icon on 2026-10-20 (and one scraper never captured it). A
    full day of menus with not one halal dish therefore means "the tag was not published", not
    "nothing was halal": is_halal becomes NULL on every row of that source-date.
    """
    by_date = {}
    for row in rows:
        by_date.setdefault(row["date"], []).append(row)
    for day_rows in by_date.values():
        if len(day_rows) >= HALAL_MIN_ROWS and not any(row["is_halal"] for row in day_rows):
            for row in day_rows:
                row["is_halal"] = None
                row["adjustments"] = sorted([*row["adjustments"], "halal_not_emitted"])


def write_source_rows(source: str, rows: list[dict]) -> None:
    """Write one adapter's rows to data/build/1_source_rows/<source>.parquet in a fixed order."""
    hall_order = {row["hall"]: int(row["sort_order"]) for row in read_reference("halls")}
    rows.sort(key=lambda r: (r["date"], hall_order[r["hall"]], MEALS.index(r["meal"]), r["position"], r["dish_key"]))
    write_rows("source_rows", f"1_source_rows/{source}.parquet", rows)
    print(f"  {source:<14} {len(rows):>7,} rows")


# ---------------------------------------------------------------------------------------------
# Tables. reference/schema.csv is the one place column names, order, types, provenance classes
# and descriptions live. TABLES maps each table to its file under data/build/.
# ---------------------------------------------------------------------------------------------
TABLES = {
    "source_rows": "1_source_rows/*.parquet",
    "collector_slots": "1_collector_slots.parquet",
    "offerings": "2_offerings.parquet",
    "source_coverage": "2_source_coverage.parquet",
    "services": "3_services.parquet",
    "source_runs": "3_source_runs.parquet",
    "dishes": "4_dishes.parquet",
    "dish_presence": "4_dish_presence.parquet",
    "annotations": "5_annotations.parquet",
    "diet_lists": "5_diet_lists.parquet",
    "diet_dishes": "5_diet_dishes.parquet",
    "diet_offerings": "5_diet_offerings.parquet",
}
ARROW_TYPES = {"VARCHAR": pa.string(), "DATE": pa.date32(), "INTEGER": pa.int32(), "BIGINT": pa.int64(),
               "DOUBLE": pa.float64(), "BOOLEAN": pa.bool_(), "VARCHAR[]": pa.list_(pa.string())}
PROVENANCE_CLASSES = ["observed", "derived", "inferred", "annotated"]


def table_columns(table: str) -> list[tuple[str, str]]:
    """[(column, type)] of a table, in order, from schema.csv."""
    columns = [(row["column"], row["type"]) for row in read_reference("schema") if row["table"] == table]
    if not columns:
        fail(f"table {table!r} is not described in reference/schema.csv")
    return columns


def _write_parquet(arrow_table: pa.Table, path: Path) -> None:
    # One row group layout whatever the chunking of the input, so equal rows give equal bytes.
    pq.write_table(arrow_table.combine_chunks(), output_path(path), compression="zstd")


def write_rows(table: str, relative_path: str, rows: list[dict]) -> None:
    """Write a list of dicts (stage 1) under the table's schema from schema.csv."""
    columns = table_columns(table)
    names = [name for name, _ in columns]
    for row in rows:
        if list(row) != names:
            fail(f"{relative_path}: a row's columns {list(row)} differ from schema.csv's {names}")
    schema = pa.schema([(name, ARROW_TYPES[kind]) for name, kind in columns])
    _write_parquet(pa.Table.from_pylist(rows, schema=schema), build_dir() / relative_path)


def write_table(con: duckdb.DuckDBPyConnection, table: str, query: str) -> None:
    """Write the result of a query (stages 2-4) to the table's file, then check it against schema.csv.

    The query must end in a total ORDER BY: the row order is part of the output.
    """
    if "ORDER BY" not in query.upper():
        fail(f"the query that writes {table} has no ORDER BY")
    _write_parquet(con.sql(query).to_arrow_table(), build_dir() / TABLES[table])
    check_schema(table)


def check_schema(table: str) -> None:
    """Fail unless the written file(s) of a table have exactly schema.csv's columns, order and types."""
    expected = table_columns(table)
    files = sorted(build_dir().glob(TABLES[table]))
    if not files:
        fail(f"{table}: no file matches {TABLES[table]} in {build_dir()}")
    con = duckdb.connect(":memory:")
    for file in files:
        written = [(name, kind) for name, kind, *_ in con.execute(f"DESCRIBE SELECT * FROM read_parquet('{file}')").fetchall()]
        if written != expected:
            differences = [f"{w} (schema.csv: {e})" for w, e in zip(written, expected) if w != e]
            fail(f"{file.name} does not match reference/schema.csv for table {table!r}: "
                 f"{len(written)} columns written, {len(expected)} expected; first differences: {differences[:5]}")
    con.close()


def write_json(path: Path, value) -> None:
    """Deterministic JSON (§2.3): UTF-8, no ASCII escaping, compact separators, one trailing newline."""
    text = json.dumps(value, ensure_ascii=False, separators=(",", ":")) + "\n"
    output_path(path).write_text(text, encoding="utf-8")


def write_text(path: Path, text: str) -> None:
    output_path(path).write_text(text, encoding="utf-8")


# ---------------------------------------------------------------------------------------------
# The DuckDB connection (§4.7): in-memory, with read-only views over data/build/ and reference/.
# Stages, checks, exports and EDA scripts all start from here.
# ---------------------------------------------------------------------------------------------
# Gentle mode: DuckDB is held to GENTLE_THREADS so a build does not take over a laptop someone is
# using (the tables are small, so it costs little). It is on by default and whenever the GENTLE
# environment variable is non-empty, which is what the root justfile exports; an empty GENTLE
# (`just fast=1 ...`, or `GENTLE= uv run ...`) lifts the cap. Results do not depend on it.
GENTLE_THREADS = 2

# Reference columns that are not text. Everything else is read as VARCHAR, blank = NULL.
REFERENCE_TYPES = {
    "sources": {"tier": "INTEGER", "priority": "INTEGER", "reports_false_tags": "BOOLEAN",
                "attributes_snapshot_date": "DATE", "capture_date_known": "BOOLEAN"},
    "halls": {"sort_order": "INTEGER"},
    "known_defects": {},
    "hall_schedule": {"valid_from": "DATE", "valid_to": "DATE"},
    "calendar_periods": {"start": "DATE", "end": "DATE"},
    "listing_eras": {"start": "DATE", "end": "DATE"},
}

# Every offering with the facts of its service and its dish. Exports and EDA scripts query this.
# photo_url is deliberately not here: photos never leave the build tables (§8.3).
MENU_VIEW = """
CREATE VIEW menu AS
SELECT o.*,
       s.source_tier, s.source_run_length, s.weekday, s.is_weekend, s.term, s.term_start, s.listing_era,
       s.schedule_period, s.schedule_status, s.schedule_basis, s.schedule_confidence,
       s.meal_label_suspect, s.is_fragment, s.in_default_scope,
       d.dish_base_key, d.name_marker, d.is_placeholder, d.seen_in_official,
       coalesce(p.is_always_on, false) AS is_always_on
       {extra_columns}
FROM offerings o
JOIN services s USING (date, hall, meal)
JOIN dishes d USING (dish_key)
LEFT JOIN dish_presence p ON p.dish_key = o.dish_key AND p.hall = o.hall AND p.term = s.term AND p.meal = o.meal
{extra_joins}
"""


def connect(before_stage: int | None = None) -> duckdb.DuckDBPyConnection:
    """In-memory DuckDB with a view per build table and per reference CSV.

    A stage passes its own number as `before_stage` and gets views of earlier stages' tables
    only, so that it can never read what a previous run of itself (or of a later stage) left on
    disk. Checks, exports and EDA scripts pass nothing and see everything that has been built.
    """
    con = duckdb.connect(":memory:")
    if os.environ.get("GENTLE", "1"):
        con.execute(f"SET threads = {GENTLE_THREADS}")
    for macro in _term_macros():
        con.execute(macro)
    con.execute(f"CREATE MACRO is_placeholder(name) AS regexp_matches(name, '{PLACEHOLDER.replace(chr(39), chr(39) * 2)}')")
    # Sort keys, so that every table can be written in the same order: halls as in halls.csv,
    # meals in the order of the day.
    hall_names = [row["hall"] for row in sorted(read_reference("halls"), key=lambda row: int(row["sort_order"]))]
    con.execute(f"CREATE MACRO hall_order(hall) AS list_position({hall_names}, hall)")
    con.execute(f"CREATE MACRO meal_order(meal) AS list_position({MEALS}, meal)")

    # ref_halls, ref_sources, ...: the curated CSVs, typed.
    for name, types in REFERENCE_TYPES.items():
        casts = ", ".join(f'CAST("{column}" AS {kind}) AS "{column}"' for column, kind in types.items())
        replace = f"REPLACE ({casts})" if casts else ""
        con.execute(f"CREATE VIEW ref_{name} AS SELECT * {replace} "
                    f"FROM read_csv('{reference_dir() / (name + '.csv')}', header = true, all_varchar = true)")

    # One view per build table that exists (file names start with the number of their stage).
    built = set()
    for table, pattern in TABLES.items():
        if before_stage is not None and int(pattern[0]) >= before_stage:
            continue
        if sorted(build_dir().glob(pattern)):
            con.execute(f"CREATE VIEW {table} AS SELECT * FROM read_parquet('{build_dir() / pattern}')")
            built.add(table)

    if {"offerings", "services", "dishes", "dish_presence"} <= built:
        extra_columns, extra_joins = "", ""
        if "diet_offerings" in built:  # the diet columns of §6.7, one row per offering
            extra_columns += ", diet.* EXCLUDE (date, hall, meal, dish_key)"
            extra_joins += "LEFT JOIN diet_offerings diet USING (date, hall, meal, dish_key)\n"
        if "annotations" in built:  # <variable> and <variable>_method for each generic variable (§7)
            for variable, key in _menu_annotation_variables(con):
                extra_columns += f', a_{variable}.value AS "{variable}", a_{variable}.method AS "{variable}_method"'
                extra_joins += (f"LEFT JOIN annotations a_{variable} "
                                f"ON a_{variable}.variable = '{variable}' AND a_{variable}.key = {key}\n")
        con.execute(MENU_VIEW.format(extra_columns=extra_columns, extra_joins=extra_joins))
    return con


def _menu_annotation_variables(con) -> list[tuple[str, str]]:
    """(variable, the menu column its key joins to) for annotation variables that can sit on `menu`.

    5_annotations holds active versions only; variables.csv says what each one is keyed by.
    A variable keyed by ingredient has no column on `menu` to join to and is left off.
    """
    registry = annotations_dir() / "variables.csv"
    if not registry.exists():
        return []
    with open(registry, newline="", encoding="utf-8") as handle:
        key_type = {row["variable"]: row["key_type"] for row in csv.DictReader(handle)}
    join_column = {"dish_key": "o.dish_key", "dish_base_key": "d.dish_base_key", "recipe_code": "o.recipe_code"}
    present = [v for (v,) in con.execute("SELECT DISTINCT variable FROM annotations ORDER BY 1").fetchall()]
    return [(v, join_column[key_type[v]]) for v in present if key_type.get(v) in join_column]


def run_statements(con: duckdb.DuckDBPyConnection, statements: list[tuple[str, str]]) -> None:
    """Run a stage's ordered list of (table name, SELECT) pairs, each creating one named table."""
    for name, select in statements:
        con.execute(f"CREATE OR REPLACE TABLE {name} AS {select}")


def must_be_empty(con: duckdb.DuckDBPyConnection, query: str, message: str) -> None:
    """Fail, showing the first rows, if a query that lists violations of a rule returns any."""
    rows = con.execute(f"SELECT * FROM ({query}) ORDER BY ALL LIMIT 10").fetchall()
    if rows:
        fail(f"{message}: " + "; ".join(str(row) for row in rows))


def count(con: duckdb.DuckDBPyConnection, table: str) -> int:
    return con.execute(f"SELECT count(*) FROM {table}").fetchall()[0][0]
