"""What is in public/data/all_dishes.csv: how much is missing, and how labels and inferred values agree.

    uv run tools/pipeline/checks/all_dishes_report.py        (or: just data-dishes-report)

Writes data/build/checks/all_dishes.md and prints it. It reads only the CSV, the way the article
will, so it also checks that the file can be read back. Sections:

  1. Rows by source, and for every column the share of each source's rows that are missing
  2. Ingredient lists that are not usable, by reason
  3. Each label against its inferred value, on the rows that have both, with the dishes that
     disagree most often (these are either wrong inferences or wrong labels: the report cannot
     tell which, a person or a reviewer has to look)
  4. Published allergens against inferred allergens, code by code
  5. Checks that must hold in every row (a failure here is a bug in all_dishes.py)
"""
import collections
import csv
import datetime
import json

from pipeline import all_dishes, common

MISSING = all_dishes.MISSING
PAIRS = [("labeled_veg", "inferred_veg"), ("labeled_vgn", "inferred_vgn"),
         ("labeled_glf", "inferred_glf"), ("labeled_hal", "inferred_hal")]
TOP = 15  # dishes listed per disagreement


def share(part: int, whole: int) -> str:
    return f"{100 * part / whole:.1f}%" if whole else "-"


def table(header: list[str], rows: list[list]) -> list[str]:
    return ["| " + " | ".join(header) + " |", "|" + "---|" * len(header),
            *("| " + " | ".join(str(cell) for cell in row) + " |" for row in rows), ""]


def main() -> None:
    with open(all_dishes.path(), newline="", encoding="utf-8") as handle:
        reader = csv.DictReader(handle)
        if reader.fieldnames != all_dishes.COLUMNS:
            common.fail(f"{all_dishes.path()}: columns differ from all_dishes.COLUMNS")
        rows = list(reader)
    sources = sorted({row["source"] for row in rows})
    by_source = {source: [row for row in rows if row["source"] == source] for source in sources}
    out = ["# all_dishes.csv: what is in it", "",
           f"{len(rows):,} rows, {rows[0]['date']} to {rows[-1]['date']}; "
           f"{sum(row['service_trusted'] == 'true' for row in rows):,} on trusted services.", ""]

    out += ["## 1. Missing values, by source", "", "Share of each source's rows whose cell is the missing-data marker.", ""]
    columns = [c for c in all_dishes.COLUMNS if any(row[c] == MISSING for row in rows)]
    out += table(["column", *[f"{s} ({len(by_source[s]):,})" for s in sources], "all"],
                 [[f"`{c}`", *[share(sum(row[c] == MISSING for row in by_source[s]), len(by_source[s])) for s in sources],
                   share(sum(row[c] == MISSING for row in rows), len(rows))] for c in columns])
    basis = collections.Counter((row["source"], row["inference_basis"]) for row in rows)
    values = sorted({row["inference_basis"] for row in rows})
    out += ["Rows by `inference_basis`:", ""]
    out += table(["inference_basis", *sources, "all"],
                 [[f"`{v}`", *[f"{basis[(s, v)]:,}" for s in sources], f"{sum(basis[(s, v)] for s in sources):,}"] for v in values])

    out += ["## 2. Ingredient lists", ""]
    con = common.connect()
    term_facts = all_dishes.read_table("term_facts")
    with open(common.build_dir() / "diet_terms.csv", newline="", encoding="utf-8") as handle:
        is_ingredient = {r["term"]: r["is_ingredient"] == "true" for r in csv.DictReader(handle) if r["is_ingredient"]}
    problems = collections.defaultdict(lambda: [0, 0, ""])
    for text, terms, n_rows in con.execute("""
            SELECT m.ingredients, any_value(l.terms), count(*) FROM menu m
            JOIN (SELECT DISTINCT ingredients, terms FROM diet_lists) l USING (ingredients) GROUP BY 1 ORDER BY 3 DESC""").fetchall():
        result = all_dishes.read_list(text, terms, is_ingredient, term_facts)
        entry = problems[result["problem"] or "usable"]
        entry[0] += 1
        entry[1] += n_rows
        entry[2] = entry[2] or text[:90]
    out += table(["check", "distinct lists", "menu rows", "most frequent example"],
                 [[name, f"{lists:,}", f"{n:,}", f"`{example}`"] for name, (lists, n, example) in sorted(problems.items())])
    names = collections.Counter(name for row in rows if row["ingredients"] != MISSING for name in json.loads(row["ingredients"]))
    out += [f"{len(names):,} distinct ingredient names in the file. The 25 most frequent: "
            + ", ".join(f"{name} ({n:,})" for name, n in names.most_common(25)) + ".", ""]

    out += ["## 3. Labels against inferred values", "",
            "Only rows where both cells have a value. A disagreement is a published label and an inferred value that differ.", ""]
    summary, details = [], []
    for labeled, inferred in PAIRS:
        both = [row for row in rows if MISSING not in (row[labeled], row[inferred])]
        cells = collections.Counter((row[labeled], row[inferred]) for row in both)
        differ = [row for row in both if row[labeled] != row[inferred]]
        summary.append([f"`{labeled}`", f"{len(both):,}", share(len(both) - len(differ), len(both)),
                        f"{cells[('true', 'false')]:,}", f"{cells[('false', 'true')]:,}"])
        for label_value in ("true", "false"):
            dishes = collections.Counter((row["dish_name"], row["inference_basis"]) for row in differ if row[labeled] == label_value)
            if dishes:
                details += [f"`{labeled}` = {label_value}, `{inferred}` = {'false' if label_value == 'true' else 'true'}: "
                            + "; ".join(f"{name} [{basis}] ({n})" for (name, basis), n in dishes.most_common(TOP)) + ".", ""]
    out += table(["label", "rows with both", "agree", "label true, inferred false", "label false, inferred true"], summary)
    out += ["The dishes behind most of the disagreeing rows (rows in brackets):", "", *details]

    out += ["## 4. Published allergens against inferred allergens", "",
            "Rows where both lists have a value, code by code.", ""]
    both = [(set(json.loads(row["labeled_allergens"])), set(json.loads(row["inferred_allergens"])), row) for row in rows
            if MISSING not in (row["labeled_allergens"], row["inferred_allergens"])]
    code_rows = []
    for code in all_dishes.ALLERGENS:
        published = sum(code in a for a, _, _ in both)
        inferred = sum(code in b for _, b, _ in both)
        shared = sum(code in a and code in b for a, b, _ in both)
        code_rows.append([code, f"{published:,}", f"{inferred:,}", f"{shared:,}",
                          share(shared, published), share(shared, inferred)])
    out += [f"{len(both):,} rows.", ""]
    out += table(["code", "published", "inferred", "both", "of published, also inferred", "of inferred, also published"], code_rows)

    out += ["## 5. Checks that must hold", ""]
    checks = {
        "inferred_meat is the opposite of inferred_veg": lambda r: (r["inferred_veg"], r["inferred_meat"]) in
            {("true", "false"), ("false", "true"), (MISSING, MISSING)},
        "inferred_animal_products is the opposite of inferred_vgn": lambda r: (r["inferred_vgn"], r["inferred_animal_products"]) in
            {("true", "false"), ("false", "true"), (MISSING, MISSING)},
        "a vegan row is vegetarian": lambda r: not (r["inferred_vgn"] == "true" and r["inferred_veg"] != "true"),
        "a vegetarian row has no FISH or SHELLFISH among its inferred allergens": lambda r: not (
            r["inferred_veg"] == "true" and any(code in r["inferred_allergens"] for code in ("FISH", "SHELLFISH"))),
        "a vegan row has no MILK, EGG, FISH or SHELLFISH among its inferred allergens": lambda r: not (
            r["inferred_vgn"] == "true" and any(code in r["inferred_allergens"] for code in ("MILK", "EGG", "FISH", "SHELLFISH"))),
        "a row inferred gluten-free has no WHEAT among its inferred allergens": lambda r: not (
            r["inferred_glf"] == "true" and "WHEAT" in r["inferred_allergens"]),
        "a row with pork has meat": lambda r: not (r["inferred_pork"] == "true" and r["inferred_meat"] == "false"),
        "a row with pork or alcohol is not inferred halal": lambda r: not (r["inferred_hal"] == "true" and "true" in (r["inferred_pork"], r["inferred_alcohol"])),
        "weekends have brunch and dinner, weekdays have no brunch": lambda r: r["meal"] in (
            ("brunch", "dinner") if datetime.date.fromisoformat(r["date"]).weekday() >= 5 else ("breakfast", "lunch", "dinner")),
        "ingredients is a JSON list or the marker": lambda r: r["ingredients"] == MISSING or isinstance(json.loads(r["ingredients"]), list),
        "an own_ingredients row has ingredients": lambda r: (r["inference_basis"] == "own_ingredients") == (r["ingredients"] not in (MISSING, "[]")),
        "data_via is set exactly on rde rows": lambda r: (r["source"] == "rde") == (r["data_via"] != ""),
    }
    failed = False
    for name, holds in checks.items():
        bad = [row for row in rows if not holds(row)]
        failed = failed or bool(bad)
        out.append(f"- {'ok' if not bad else 'FAILED'}: {name}" + (f" ({len(bad):,} rows, e.g. {bad[0]['date']} {bad[0]['dining_hall']} {bad[0]['dish_name']})" if bad else ""))
    keys = collections.Counter((row["date"], row["meal"], row["dining_hall"], row["dish_name"]) for row in rows)
    repeated = [key for key, n in keys.items() if n > 1]
    out.append(f"- {'ok' if not repeated else 'NOTE'}: one row per date, meal, hall and dish name"
               + (f" ({len(repeated):,} repeated, e.g. {repeated[0]})" if repeated else ""))
    order = [(row["date"], all_dishes.MEAL_ORDER.index(row["meal"]), row["dining_hall"], row["dish_name"]) for row in rows]
    out.append(f"- {'ok' if order == sorted(order) else 'FAILED'}: sorted by date, meal of the day, hall, dish name")
    out.append("")

    text = "\n".join(out)
    common.write_text(common.build_dir() / "checks" / "all_dishes.md", text)
    print(text)
    if failed or order != sorted(order):
        common.fail("a check that must hold failed (section 5)")


if __name__ == "__main__":
    main()
