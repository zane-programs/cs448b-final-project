"""The browser's data files and the annotation scaffold (spec tests 14 and 15; §7, §8).

Each test builds the fixture tree in a private workspace. The table files and src/data/data-types.ts
are redirected into it as well, so no test ever writes to the repository's own files.
"""
import csv
import hashlib
import json
import re
import shutil
from pathlib import Path

import pytest

from conftest import make_workspace, point_pipeline_at
from test_diet import add_diet_annotations
from pipeline import annotations, build, common, export

PIPELINE = Path(__file__).parents[1]

# The key order of catalog.json, exactly as agents/data-pipeline.md §8.2 prints it.
CATALOG_KEYS = ["catalog_version", "snapshot", "provenance_classes", "tables"]
SNAPSHOT_KEYS = ["id", "inputs_sha256", "reference_sha256", "sources", "annotations", "unified"]
SOURCE_KEYS = ["source", "tier", "kind", "priority", "files", "bytes", "first_date", "last_date", "rows_ingested",
               "rows_in_unified", "name", "author", "url", "attribution"]
ANNOTATION_KEYS = ["variable", "files", "class", "method_share_of_offerings", "attribution"]
UNIFIED_KEYS = ["offerings", "services", "dishes", "first_date", "last_date", "defects_applied"]
TABLE_KEYS = ["file", "sha256", "bytes", "grain", "scope", "shape", "row_count", "first_date", "last_date", "columns"]
COLUMN_KEYS = ["name", "type", "nullable", "provenance", "description"]


@pytest.fixture
def site(tmp_path, monkeypatch):
    """A workspace built through stage 5, with its own copy of tools/pipeline/tables/ and its own data-types.ts."""
    workspace = make_workspace(tmp_path)
    point_pipeline_at(workspace, monkeypatch)
    workspace.tables = tmp_path / "tables"
    workspace.data_types = tmp_path / "data-types.ts"
    shutil.copytree(PIPELINE / "tables", workspace.tables)
    monkeypatch.setenv("DINING_TABLES_DIR", str(workspace.tables))
    monkeypatch.setenv("DINING_DATA_TYPES", str(workspace.data_types))
    build.run(last="5")
    return workspace


def catalog(site) -> dict:
    return json.loads((site.public / "catalog.json").read_text())


def output_hashes(site) -> dict[str, str]:
    files = [*sorted(site.public.iterdir()), site.data_types]
    return {path.name: hashlib.sha256(path.read_bytes()).hexdigest() for path in files}


def add_table(site, name: str, text: str) -> None:
    (site.tables / f"{name}.sql").write_text(text)


# ---------------------------------------------------------------- the catalog (spec test 14)

def test_catalog_row_counts_and_hashes_match_the_files(site):
    export.run()
    tables = catalog(site)["tables"]
    assert sorted(tables) == ["coverage_by_month", "listing_eras"]
    for name, entry in tables.items():
        content = (site.public / entry["file"]).read_bytes()
        assert entry["sha256"] == hashlib.sha256(content).hexdigest(), name
        assert entry["bytes"] == len(content), name
        rows = json.loads(content)
        assert entry["row_count"] == (len(rows) if entry["shape"] == "rows" else len(next(iter(rows.values())))), name


def test_catalog_has_the_shape_of_the_contract(site):
    export.run()
    found = catalog(site)
    assert list(found) == CATALOG_KEYS
    assert list(found["snapshot"]) == SNAPSHOT_KEYS
    assert list(found["snapshot"]["unified"]) == UNIFIED_KEYS
    assert list(found["provenance_classes"]) == common.PROVENANCE_CLASSES
    sources = found["snapshot"]["sources"]
    assert [list(source) for source in sources] == [SOURCE_KEYS] * len(sources)
    assert [source["priority"] for source in sources] == sorted(source["priority"] for source in sources)
    stanfood = next(source for source in sources if source["source"] == "stanfood")
    assert (stanfood["name"], stanfood["author"], stanfood["url"]) == ("Stanfood", "Alexander Yue", "https://stanfood.live")
    assert found["snapshot"]["id"] == found["snapshot"]["inputs_sha256"][:12]
    assert list(found["tables"]) == sorted(found["tables"])
    for name, table in found["tables"].items():
        assert list(table) == TABLE_KEYS, name
        for column in table["columns"]:
            assert list(column) == COLUMN_KEYS, (name, column)
            assert column["type"] in ["string", "number", "boolean", "string[]"], (name, column)
            assert column["provenance"] in common.PROVENANCE_CLASSES, (name, column)
            assert isinstance(column["nullable"], bool) and column["description"], (name, column)
    coverage = found["tables"]["coverage_by_month"]
    assert (coverage["first_date"], coverage["last_date"]) == ("2024-11", "2026-11")  # from its month column
    assert found["tables"]["listing_eras"]["first_date"] is None  # no date or month column


def test_catalog_has_no_timestamp_and_no_machine_path(site):
    export.run()
    text = (site.public / "catalog.json").read_text()

    def keys(value):
        if isinstance(value, dict):
            for key, inner in value.items():
                yield key
                yield from keys(inner)
        elif isinstance(value, list):
            for inner in value:
                yield from keys(inner)

    assert not [key for key in keys(json.loads(text)) if re.search(r"time|stamp|generated|built|_at$", key)]
    assert str(site.public.parent) not in text and str(Path.home()) not in text


def test_no_exported_string_contains_the_photo_host(site):
    export.run()
    assert "photo_url" not in [column for column, *_ in common.connect().execute("DESCRIBE menu").fetchall()]
    for path in [*site.public.iterdir(), site.data_types]:
        assert export.PHOTO_HOST not in path.read_text(), path.name


def test_every_file_in_public_data_is_listed_and_stale_files_are_removed(site):
    site.public.mkdir(parents=True)
    (site.public / "dropped_table.json").write_text("[]\n")  # as if its .sql file had been deleted
    export.run()
    listed = {entry["file"] for entry in catalog(site)["tables"].values()}
    assert {path.name for path in site.public.iterdir()} == listed | {"catalog.json"}


def test_adding_a_table_file_adds_a_json_file_a_catalog_entry_and_a_row_type(site):
    add_table(site, "meals_by_hall", """-- grain: hall x meal
-- shape: columns
-- scope: services in the default scope
-- col hall observed Canonical hall name
-- col meal observed Breakfast / Lunch / Dinner
-- col n_services derived Services in the default scope
-- col mean_dishes derived Mean dishes per service, rounded to 2 places
-- col sources derived Sources of those services
SELECT hall, meal, count(*) AS n_services, round(avg(n_offerings), 2) AS mean_dishes,
       list(DISTINCT source ORDER BY source) AS sources
FROM services
WHERE in_default_scope
GROUP BY hall, meal
ORDER BY hall_order(hall), meal_order(meal)
""")
    export.run()
    columns = json.loads((site.public / "meals_by_hall.json").read_text())
    assert list(columns) == ["hall", "meal", "n_services", "mean_dishes", "sources"]
    entry = catalog(site)["tables"]["meals_by_hall"]
    assert (entry["shape"], entry["scope"], entry["row_count"]) == ("columns", "services in the default scope", len(columns["hall"]))
    assert [(c["name"], c["type"]) for c in entry["columns"]] == [
        ("hall", "string"), ("meal", "string"), ("n_services", "number"), ("mean_dishes", "number"), ("sources", "string[]")]
    types = site.data_types.read_text()
    assert "/** hall x meal. Scope: services in the default scope. */\nexport interface MealsByHallRow {" in types
    assert "  /** Mean dishes per service, rounded to 2 places [derived] */\n  mean_dishes: number;" in types
    assert "  meals_by_hall: MealsByHallRow;" in types


def test_two_builds_write_identical_browser_files(tmp_path, monkeypatch):
    hashes = []
    for name in ["first", "second"]:
        workspace = make_workspace(tmp_path / name)
        add_diet_annotations(workspace)  # a full build includes the diet stage, which needs its definitions
        point_pipeline_at(workspace, monkeypatch)
        monkeypatch.setenv("DINING_DATA_TYPES", str(tmp_path / name / "data-types.ts"))
        workspace.data_types = tmp_path / name / "data-types.ts"
        build.run()
        hashes.append(output_hashes(workspace))
    assert len(hashes[0]) == 7  # two tables, the catalog, the types, all_dishes.csv, its .gz, ingredients.csv
    assert hashes[0] == hashes[1]


def test_check_passes_on_the_written_files_and_detects_any_change(site):
    export.run()
    export.run(check=True)
    table = site.public / "listing_eras.json"
    original = table.read_text()
    table.write_text(original.replace("E1", "E9"))  # a hand edit
    with pytest.raises(SystemExit, match="public_data/listing_eras.json differs"):
        export.run(check=True)
    table.write_text(original)
    site.data_types.write_text(site.data_types.read_text() + "// note\n")
    with pytest.raises(SystemExit, match="data-types.ts differs"):
        export.run(check=True)
    export.run()
    (site.public / "extra.json").write_text("{}\n")
    with pytest.raises(SystemExit, match="extra.json is not a file this build writes"):
        export.run(check=True)
    (site.public / "extra.json").unlink()
    table.unlink()
    with pytest.raises(SystemExit, match="listing_eras.json is missing"):
        export.run(check=True)


# ---------------------------------------------------------------- photos never leave the build (§8.3)

@pytest.mark.parametrize("column, select, message", [
    ("photo_url", "SELECT dish_key, photo_url FROM dishes ORDER BY dish_key",
     "table pictures, column photo_url: photo URLs are never exported"),
    ("picture", "SELECT dish_key, photo_url AS picture FROM dishes WHERE photo_url IS NOT NULL ORDER BY dish_key",
     r"table pictures, column picture: a value contains the Stanfood photo host \(convex.cloud\)"),
    ("picture", "SELECT dish_key, [photo_url] AS picture FROM dishes WHERE photo_url IS NOT NULL ORDER BY dish_key",
     "table pictures, column picture: a value contains the Stanfood photo host"),
    ("picture", "SELECT dish_key, photo_url AS picture FROM source_rows WHERE photo_url IS NOT NULL ORDER BY ALL",
     "table pictures, column picture: a value contains the Stanfood photo host"),
])
def test_a_photo_url_cannot_be_exported(site, column, select, message):
    add_table(site, "pictures", f"-- grain: dish\n-- shape: rows\n-- col dish_key derived Dish\n-- col {column} observed Photo\n{select}\n")
    with pytest.raises(SystemExit, match=message):
        export.run()
    assert not site.public.exists()  # nothing is written when any table fails


def test_the_photo_host_cannot_reach_the_catalog_either(site):
    add_table(site, "eras", "-- grain: era\n-- shape: rows\n-- col era annotated See https://x.convex.cloud/a.jpg\n"
                            "SELECT era FROM ref_listing_eras ORDER BY era\n")
    with pytest.raises(SystemExit, match=r"catalog.json would contain the Stanfood photo host"):
        export.run()


# ---------------------------------------------------------------- the table contract (§8.1)

HEADER = "-- grain: hall\n-- shape: rows\n"


@pytest.mark.parametrize("text, message", [
    (HEADER + "-- col hall observed Hall\nSELECT hall, count(*) AS n FROM services GROUP BY hall ORDER BY hall",
     "table t, column n: the result has this column but the header has no `-- col n` line"),
    (HEADER + "-- col hall observed Hall\n-- col n derived Count\nSELECT hall FROM services GROUP BY hall ORDER BY hall",
     "table t, column n: the header's `-- col n` line names no column of the result"),
    (HEADER + "-- col n derived Count\n-- col hall observed Hall\nSELECT hall, count(*) AS n FROM services GROUP BY hall ORDER BY hall",
     "table t: the `-- col` lines must list the result's columns once each, in its order"),
    (HEADER + "-- col hall measured Hall\nSELECT DISTINCT hall FROM services ORDER BY hall",
     "table t, column hall: class 'measured' is not one of"),
    (HEADER + "-- col hall derived Hall\nSELECT DISTINCT hall FROM services ORDER BY hall",
     "table t, column hall: declared derived, but schema.csv gives columns named hall the class observed"),
    (HEADER + "-- col hall observed Hall\n-- col mean derived Mean\nSELECT hall, avg(n_offerings) AS mean FROM services GROUP BY hall ORDER BY hall",
     "table t, column mean: the value .* is not rounded"),
    (HEADER + "-- col hall observed Hall\n-- col date observed Date\nSELECT hall, min(date) AS date FROM services GROUP BY hall ORDER BY hall",
     r"table t, column date: type DATE has no JSON form here; cast it to ISO text"),
    (HEADER + "-- col hall observed Hall\nSELECT DISTINCT hall FROM services",
     "table t: the query must end in ORDER BY"),
    (HEADER + "-- col hall observed Hall\n-- col r derived Rank\nSELECT hall, row_number() OVER (ORDER BY hall) AS r FROM services",
     "table t: the query must end in ORDER BY"),
    (HEADER + "-- col Hall observed Hall\nSELECT DISTINCT hall AS Hall FROM services ORDER BY 1",
     "table t, column Hall: a column name is lower-case letters"),
    ("-- shape: rows\n-- col hall observed Hall\nSELECT DISTINCT hall FROM services ORDER BY hall",
     "table t: the header has no `-- grain:` line"),
    ("-- grain: hall\n-- shape: table\n-- col hall observed Hall\nSELECT DISTINCT hall FROM services ORDER BY hall",
     "table t: `-- shape:` must be rows or columns"),
    (HEADER + "-- col hall observed\nSELECT DISTINCT hall FROM services ORDER BY hall",
     "table t: `-- col hall observed` needs a column name, a class and a description"),
])
def test_a_table_that_breaks_the_contract_stops_the_stage(site, text, message):
    add_table(site, "t", text)
    with pytest.raises(SystemExit, match=message):
        export.run()


# ---------------------------------------------------------------- generic annotations (spec test 15)

def registry_row(variable: str, labels: Path, status: str = "active") -> str:
    return f"{variable},dish_key,v1,{status},{hashlib.sha256(labels.read_bytes()).hexdigest()},Test variable\n"


def write_variable(site, labels: list[str], taxonomy=("unknown", "not_applicable", "soup", "salad"), gold=()) -> Path:
    """annotations/course/ with a taxonomy, the given label lines, an optional gold set, and its registry row."""
    folder = site.annotations / "course"
    folder.mkdir(parents=True, exist_ok=True)
    (folder / "taxonomy.v1.csv").write_text("value,definition,notes\n" + "".join(f"{v},{v},\n" for v in taxonomy))
    (folder / "labels.v1.csv").write_text(
        "key,value,method,method_detail,inputs_seen,justification,reviewed_by,review_date,date\n" + "".join(labels))
    if gold:
        (folder / "gold.v1.csv").write_text("key,value,annotator,date,stratum,rationale,second_value\n" + "".join(gold))
    (site.annotations / "variables.csv").write_text(
        "".join(open(common.REPO / "data" / "annotations" / "variables.csv").readlines()) + registry_row("course", folder / "labels.v1.csv"))
    return folder


def two_dish_keys() -> list[str]:
    con = common.connect()
    keys = [key for (key,) in con.execute("SELECT dish_key FROM dishes ORDER BY n_offerings DESC, dish_key LIMIT 2").fetchall()]
    con.close()
    return keys


def label(key: str, value: str, method: str = "human", reviewed_by: str = "") -> str:
    return f'"{key}",{value},{method},zs,name,One sentence.,{reviewed_by},,2026-11-10\n'


def test_empty_annotations_pass_and_write_empty_outputs(site):
    export.run()
    con = common.connect()
    assert con.execute("SELECT count(*) FROM annotations").fetchall() == [(0,)]
    common.check_schema("annotations")
    assert json.loads((site.build / "5_annotation_eval.json").read_text()) == []
    assert catalog(site)["snapshot"]["annotations"] == []


def test_the_repository_registry_passes_as_it_is(site):
    site.annotations.mkdir()
    shutil.copy(common.REPO / "data" / "annotations" / "variables.csv", site.annotations / "variables.csv")
    annotations.run()
    assert json.loads((site.build / "5_annotation_eval.json").read_text()) == []


def test_an_active_variable_reaches_the_menu_the_evaluation_and_the_catalog(site):
    first, second = two_dish_keys()
    write_variable(site, [label(first, "soup"), label(second, "unknown", method="llm:claude-haiku-5-5")],
                   gold=[f'"{first}",soup,zs,2026-11-10,frequent,,soup\n', f'"{second}",salad,zs,2026-11-10,frequent,,soup\n'])
    annotations.run()
    con = common.connect()
    assert con.execute("SELECT DISTINCT course, course_method FROM menu WHERE dish_key = ?", [first]).fetchall() == [("soup", "human")]
    assert con.execute("SELECT count(*) FROM menu WHERE course IS NULL").fetchall()[0][0] > 0  # unlabelled dishes
    [evaluation] = json.loads((site.build / "5_annotation_eval.json").read_text())
    assert (evaluation["variable"], evaluation["keys"]) == ("course", 2)
    assert set(evaluation["method_share_of_offerings"]) == {"human", "llm:claude-haiku-5-5", "none"}
    assert evaluation["gold"]["accuracy"] == 0.5  # first is right, second is labelled unknown, gold says salad
    assert evaluation["gold"]["second_annotator"] == {"keys": 2, "agreement": 0.5}
    export.run()
    [entry] = catalog(site)["snapshot"]["annotations"]
    assert list(entry) == ANNOTATION_KEYS
    assert [f["file"] for f in entry["files"]] == ["taxonomy.v1.csv", "labels.v1.csv", "gold.v1.csv"]
    assert entry["class"] == "inferred"  # one label came from a model and nobody reviewed it


def test_diet_labels_reach_the_menu_and_the_catalog_once_stage_5b_has_built_them(site):
    # A stand-in for stage 5b's per-offering table (§6.7), so that this lane's code is tested
    # against the diet tables' contract without depending on that stage.
    con = common.connect()
    con.execute(f"""COPY (SELECT date, hall, meal, dish_key, 'yes' AS final_vegetarian, 'unknown' AS final_vegan,
                                 CASE WHEN position = 1 THEN 'own_list' ELSE 'none' END AS final_vegetarian_basis,
                                 'none' AS final_vegan_basis
                          FROM offerings) TO '{site.build / "5_diet_offerings.parquet"}' (FORMAT parquet)""")
    con.close()
    (site.annotations / "diet" / "seed").mkdir(parents=True)
    (site.annotations / "diet" / "policy.csv").write_text("key,value,options,meaning\nhoney_is_vegan,no,yes|no,Honey is not vegan\n")
    (site.annotations / "diet" / "seed" / "off_terms.csv").write_text("name_norm,off_id\nbutter,en:butter\negg,en:egg\n")
    export.run()
    assert "final_vegetarian" in [column for column, *_ in common.connect().execute("DESCRIBE menu").fetchall()]
    vegan, diet = catalog(site)["snapshot"]["annotations"]  # one entry per label, in name order
    assert (vegan["variable"], diet["variable"]) == ("diet_vegan", "diet_vegetarian")
    assert set(vegan["method_share_of_offerings"]) == {"none"}
    assert list(diet) == ANNOTATION_KEYS
    assert [(f["file"], f["rows"]) for f in diet["files"]] == [("policy.csv", 1), ("seed/off_terms.csv", 2)]
    assert set(diet["method_share_of_offerings"]) == {"own_list", "none"}
    assert sum(diet["method_share_of_offerings"].values()) == pytest.approx(1)
    assert (diet["class"], diet["attribution"]) == ("inferred", export.OPEN_FOOD_FACTS_ATTRIBUTION)


@pytest.mark.parametrize("change, message", [
    (lambda key: [label(key, "stew")], "a label whose value is not in its variable's taxonomy"),
    (lambda key: [label(key, "soup"), label(key, "salad")], "a key labelled twice in one labels file"),
    (lambda key: [label(key, "soup", method="guess")], "a label with an unknown method"),
])
def test_a_bad_labels_file_stops_stage_5(site, change, message):
    write_variable(site, change(two_dish_keys()[0]))
    with pytest.raises(SystemExit, match=message):
        annotations.run()


def test_a_taxonomy_without_unknown_and_not_applicable_stops_stage_5(site):
    write_variable(site, [label(two_dish_keys()[0], "soup")], taxonomy=("soup", "salad"))
    with pytest.raises(SystemExit, match=r"a taxonomy that does not list unknown and not_applicable.*'course', 'unknown'"):
        annotations.run()


def test_an_edited_active_version_stops_stage_5(site):
    folder = write_variable(site, [label(two_dish_keys()[0], "soup")])
    annotations.run()  # as registered, it passes
    with open(folder / "labels.v1.csv", "a") as handle:
        handle.write(label("another dish", "salad"))
    with pytest.raises(SystemExit, match=r"labels.v1.csv: its SHA-256 is .* An active version is never edited"):
        annotations.run()


def test_a_draft_variable_is_checked_but_stays_off_the_menu(site):
    folder = write_variable(site, [label(two_dish_keys()[0], "soup")])
    registry = site.annotations / "variables.csv"
    registry.write_text(registry.read_text().replace("course,dish_key,v1,active", "course,dish_key,v1,draft"))
    with open(folder / "labels.v1.csv", "a") as handle:  # a draft may still change
        handle.write(label("another dish", "salad"))
    annotations.run()
    assert "course" not in [column for column, *_ in common.connect().execute("DESCRIBE menu").fetchall()]
    assert [e["status"] for e in json.loads((site.build / "5_annotation_eval.json").read_text())] == ["draft"]


def test_registry_rows_are_checked(site):
    write_variable(site, [label(two_dish_keys()[0], "soup")])
    registry = site.annotations / "variables.csv"
    registry.write_text(registry.read_text().replace("course,dish_key", "course,dish_name"))
    with pytest.raises(SystemExit, match="variable 'course': key_type 'dish_name' is not one of"):
        annotations.run()
    with open(registry) as handle:
        assert list(csv.DictReader(handle))[0]["variable"] == "diet"
