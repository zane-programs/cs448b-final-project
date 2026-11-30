"""Regression report: the new unified tables against the old pipeline's table (agents/data-pipeline.md §9.1).

    uv run tools/pipeline/checks/compare_to_old.py      writes data/build/checks/compare_to_old.md

The old table (data/unified/dishes.parquet in the data directory, read in place) is a reference
to diff against, not ground truth. Every row of either table is placed in a category; the
categories the spec predicts are listed with their expected sizes, and a row that fits none of
them is printed in an `unexplained` list. The report has five parts:

  (a) counts by source, hall and term, old and new side by side
  (b) every row in one category
  (c) field agreement on rows that both tables take from the same source
  (d) flags: schedule status against the old validity flag, placeholders, the counts of §3.3 and §4
  (e) the size of the step at a source switch (§3.5), and the source runs (§4.4)

Not part of the build: it needs the old table, and it only reads data/build/.
"""
from pipeline import common

# The old table was built on 2026-11-02 00:10. Its rows after 2026-11-01 were captured before
# their day (forecasts), so only dates up to here are compared row by row.
WINDOW_END = "2026-11-01"
OLD_SOURCE_NAMES = {"own_collector": "collector", "deanbarrow_savor": "deanbarrow"}

# (side, old source, new source) -> (expected rows, why). Measured for the spec (§9.1 b).
EXPECTED_CATEGORIES = {
    ("both", "stanfood", "stanfood"): (169_540, "same source"),
    ("both", "entree_today", "entree_today"): (21_959, "same source"),
    ("both", "neilmin", "neilmin"): (16_141, "same source"),
    ("both", "flammingfrost", "flammingfrost"): (2_349, "same source"),
    ("both", "kevintran", "kevintran"): (1_468, "same source"),
    ("both", "collector", "collector"): (303, "same source"),
    ("both", "deanbarrow", "deanbarrow"): (19, "same source"),
    ("both", "kevintran", "stanfood"): (2_373, "D1 kevintran forecast dates: Stanfood now supplies the service"),
    ("both", "maleeka_sql", "stanfood"): (1_538, "D2 maleeka is not adapted: Stanfood supplies the service"),
    ("new only", "-", "stanfood"): (379, "D1, D2: Stanfood dishes in those services that the scrape did not list"),
    ("old only", "kevintran", "-"): (235, "D1: forecast dish not in Stanfood's service, or in a forecast service Stanfood lacks"),
    ("old only", "maleeka_sql", "-"): (113, "D2: maleeka dish not in Stanfood's service"),
    ("old only", "stanfood", "-"): (36, "D3 stanfood_evgr_artifacts"),
}

# §3.5 as measured for the spec: source -> shared services, items per service (source / Stanfood),
# % of the source's rows also in Stanfood's service, % of Stanfood's rows also in the source's.
EXPECTED_STEPS = {
    "flammingfrost": "202 · 11.0 / 10.8 · 96.5 · 98.4",
    "kevintran, same-day": "140 · 10.4 / 10.3 · 97.7 · 98.1",
    "kevintran, forecast (excluded)": "242 · 10.7 / 10.3 · 91.9 · 95.0",
    "deanbarrow": "1 · 19 / 19 · 100 · 100",
    "neilmin": "1,012 · 15.9 / 16.0 · 90.8 · 90.8",
    "entree_today": "726 · 8.2 / 9.6 · 97.9 · 83.4",
    "maleeka (not adapted)": "133 · 12.4 / 13.5 · 93.2 · 85.8",
}

# (b) One row per offering key of either table inside the window, with the category it falls in.
# A row is explained when the spec predicts its pair of sources AND the reason holds for that
# row: a D1 row must come from a kevintran forecast, a D3 row must be an EVGR artifact, and a
# new-only Stanfood row must be in a service the old table took from maleeka or a kevintran forecast.
COMPARED = f"""
CREATE TABLE compared AS
WITH old_services AS (
    SELECT date, hall, meal, any_value(source) AS source, bool_or(provisional) AS is_forecast
    FROM old GROUP BY date, hall, meal)
SELECT coalesce(o.date, n.date) AS date, coalesce(o.hall, n.hall) AS hall, coalesce(o.meal, n.meal) AS meal,
       coalesce(o.dish_key, n.dish_key) AS dish_key,
       CASE WHEN o.date IS NULL THEN 'new only' WHEN n.date IS NULL THEN 'old only' ELSE 'both' END AS side,
       coalesce(o.source, '-') AS old_source, coalesce(n.source, '-') AS new_source,
       CASE WHEN o.source = n.source THEN true
            WHEN o.source = 'kevintran' AND o.provisional AND (n.source = 'stanfood' OR n.date IS NULL) THEN true
            WHEN o.source = 'maleeka_sql' AND (n.source = 'stanfood' OR n.date IS NULL) THEN true
            WHEN o.source = 'stanfood' AND n.date IS NULL AND o.hall = 'EVGR' AND o.date >= DATE '2026-02-01' THEN true
            WHEN o.date IS NULL AND n.source = 'stanfood'
                 AND (s.source = 'maleeka_sql' OR (s.source = 'kevintran' AND s.is_forecast)) THEN true
            ELSE false
       END AS reason_holds
FROM (SELECT * FROM old WHERE date <= DATE '{WINDOW_END}') o
FULL JOIN (SELECT * FROM offerings WHERE date <= DATE '{WINDOW_END}') n USING (date, hall, meal, dish_key)
LEFT JOIN old_services s ON (s.date, s.hall, s.meal) = (n.date, n.hall, n.meal)
"""

# (c) Rows both tables take from the same source: is each field equal? The NULL pattern counts
# (NULL against False is a difference). The old table stores allergens as a ';'-joined string,
# '' meaning that the source declares none.
SAME_SOURCE = f"""
CREATE TABLE same_source AS
SELECT o.source, o.enriched_from IS NOT NULL AS old_enriched,
       o.dish = n.dish_name AS dish_name,
       o.is_vegetarian IS NOT DISTINCT FROM n.is_vegetarian AS is_vegetarian,
       o.is_vegan IS NOT DISTINCT FROM n.is_vegan AS is_vegan,
       o.is_gluten_free IS NOT DISTINCT FROM n.is_gluten_free AS is_gluten_free,
       o.is_halal IS NOT DISTINCT FROM n.is_halal AS is_halal,
       CASE WHEN o.allergens = '' THEN [] ELSE list_sort(string_split(o.allergens, ';')) END IS NOT DISTINCT FROM n.allergens AS allergens,
       CASE WHEN o.trace_allergens = '' THEN [] ELSE list_sort(string_split(o.trace_allergens, ';')) END IS NOT DISTINCT FROM n.trace_allergens AS trace_allergens,
       o.ingredients IS NOT DISTINCT FROM n.ingredients AS ingredients,
       o.recipe_id IS NOT DISTINCT FROM n.recipe_code AS recipe_code
FROM old o
JOIN offerings n USING (date, hall, meal, dish_key, source)
WHERE o.date <= DATE '{WINDOW_END}'
"""
FIELDS = ["dish_name", "is_vegetarian", "is_vegan", "is_gluten_free", "is_halal", "allergens", "trace_allergens",
          "ingredients", "recipe_code"]

# (e) §3.5: one row per source, service and dish name for every official source (kevintran split
# into same-day and forecast captures; maleeka read from the old pipeline's source rows) ...
STEP_ROWS = """
CREATE TABLE step_rows AS
SELECT DISTINCT CASE WHEN r.source <> 'kevintran' THEN r.source
                     WHEN c.outcome = 'forecast' THEN 'kevintran, forecast (excluded)'
                     ELSE 'kevintran, same-day' END AS label,
       r.date, r.hall, r.meal, r.dish_key, r.ingredients IS NOT NULL AS has_ingredients
FROM source_rows r
JOIN source_coverage c USING (date, hall, meal, source)
WHERE r.source <> 'stanfood' AND NOT (r.source = 'collector' AND c.outcome = 'forecast')
UNION ALL
SELECT DISTINCT 'maleeka (not adapted)', date, hall, meal, dish_key, ingredients IS NOT NULL
FROM old_source_rows WHERE source = 'maleeka_sql'
"""
# ... compared with Stanfood's listing of the same services.
STEPS = """
WITH stanfood AS (SELECT DISTINCT date, hall, meal, dish_key FROM source_rows WHERE source = 'stanfood'),
     shared AS (SELECT DISTINCT label, date, hall, meal FROM step_rows JOIN stanfood USING (date, hall, meal)),
     source_side AS (
        SELECT s.label, count(DISTINCT (s.date, s.hall, s.meal)) AS services, count(*) AS n_rows,
               count(*) FILTER (WHERE f.dish_key IS NOT NULL) AS also_in_stanfood,
               count(*) FILTER (WHERE s.has_ingredients) AS with_ingredients
        FROM step_rows s
        JOIN shared USING (label, date, hall, meal)
        LEFT JOIN stanfood f USING (date, hall, meal, dish_key)
        GROUP BY s.label),
     stanfood_side AS (
        SELECT shared.label, count(*) AS n_rows, count(*) FILTER (WHERE s.dish_key IS NOT NULL) AS also_in_source
        FROM shared
        JOIN stanfood f USING (date, hall, meal)
        LEFT JOIN step_rows s ON (s.label, s.date, s.hall, s.meal, s.dish_key) = (shared.label, f.date, f.hall, f.meal, f.dish_key)
        GROUP BY shared.label)
SELECT a.label AS source, a.services AS shared_services,
       printf('%.1f / %.1f', a.n_rows / a.services, b.n_rows / a.services) AS "items per service: source / Stanfood",
       printf('%+.1f%%', 100.0 * (a.n_rows - b.n_rows) / b.n_rows) AS difference,
       round(100.0 * a.also_in_stanfood / a.n_rows, 1) AS "source rows also in Stanfood's service, %",
       round(100.0 * b.also_in_source / b.n_rows, 1) AS "Stanfood rows also in the source, %",
       round(100.0 * a.with_ingredients / a.n_rows)::INTEGER AS "source rows with ingredients, %"
FROM source_side a JOIN stanfood_side b USING (label)
ORDER BY a.label
"""

# (d) Quantities the spec states (§3.3, §4): (what, the spec's value, a query that measures it).
SPEC_COUNTS = [
    ("fragment services, in the window", "319",
     f"SELECT count(*) FROM services WHERE is_fragment AND date <= DATE '{WINDOW_END}'"),
    ("services with meal_label_suspect, in the window", "about 1,250",
     f"SELECT count(*) FROM services WHERE meal_label_suspect AND date <= DATE '{WINDOW_END}'"),
    ("suspect hall-days: all / weekdays / weekends / first weekday", "about 490 / 403 / 87 / 2025-04-07",
     f"""SELECT concat_ws(' / ', count(*), count(*) FILTER (WHERE isodow(date) < 6), count(*) FILTER (WHERE isodow(date) >= 6),
                          min(date) FILTER (WHERE isodow(date) < 6))
         FROM (SELECT DISTINCT date, hall FROM services WHERE meal_label_suspect AND date <= DATE '{WINDOW_END}')"""),
    ("placeholder names / offerings, in the window", "21 / about 15,800",
     "SELECT concat_ws(' / ', count(DISTINCT dish_key), count(*)) FROM new_in_window WHERE is_placeholder"),
    ("always-on offerings, % of the window", "41.8",
     "SELECT round(100.0 * count(*) FILTER (WHERE is_always_on) / count(*), 1) FROM new_in_window"),
    ("always-on cells / names, all dates", "about 1,490 / 55",
     "SELECT concat_ws(' / ', count(*), count(DISTINCT dish_key)) FROM dish_presence WHERE is_always_on"),
    ("entree_date_minus_1, offerings", "888",
     "SELECT count(*) FROM offerings WHERE list_contains(adjustments, 'entree_date_minus_1')"),
    ("entree_repeated_ingredients, offerings", "340",
     "SELECT count(*) FROM offerings WHERE list_contains(adjustments, 'entree_repeated_ingredients')"),
    ("entree_index_collision, services", "7",
     "SELECT count(DISTINCT (date, meal)) FROM offerings WHERE list_contains(adjustments, 'entree_index_collision')"),
    ("stanfood_flomo_conference, offerings", "233",
     "SELECT count(*) FROM offerings WHERE list_contains(adjustments, 'stanfood_flomo_conference')"),
    ("stanfood_duplicate_rows, source rows that had repeats", "about 5.5k raw rows",
     "SELECT count(*) FROM source_rows WHERE list_contains(adjustments, 'stanfood_duplicate_rows')"),
    ("stanfood foodIds first seen from 2025-01-25 / all", "1,724 / 3,069",
     """SELECT concat_ws(' / ', count(*) FILTER (WHERE first_seen >= DATE '2025-01-25'), count(*))
        FROM (SELECT min(date) AS first_seen FROM source_rows WHERE source = 'stanfood' GROUP BY stanfood_food_id)"""),
    ("stanfood_evgr_artifacts, rows / services", "36 / 20",
     "SELECT concat_ws(' / ', sum(n_rows), count(*)) FROM source_coverage WHERE defect_id = 'stanfood_evgr_artifacts'"),
    ("kevintran forecast, rows / dates", "2,608 / 14",
     "SELECT concat_ws(' / ', sum(n_rows), count(DISTINCT date)) FROM source_coverage WHERE source = 'kevintran' AND outcome = 'forecast'"),
    ("source runs: all / shorter than 28 services / services in those, in the window", "258 / 164 / 699",
     f"""SELECT concat_ws(' / ', count(*), count(*) FILTER (WHERE n_services < 28), sum(n_services) FILTER (WHERE n_services < 28))
         FROM source_runs WHERE first_date <= DATE '{WINDOW_END}'"""),
]


def markdown(columns: list[str], rows: list[tuple]) -> str:
    def cell(value):
        if isinstance(value, int) and not isinstance(value, bool):
            return f"{value:,}"
        return "" if value is None else str(value)
    lines = ["| " + " | ".join(columns) + " |", "|" + "---|" * len(columns)]
    lines += ["| " + " | ".join(cell(value) for value in row) + " |" for row in rows]
    return "\n".join(lines) + "\n"


def table(con, query: str) -> str:
    relation = con.sql(query)
    return markdown(relation.columns, relation.fetchall())


def side_by_side(con, column: str, order: str) -> str:
    """Offerings, services and dates per value of `column`, old next to new."""
    counts = "count(*) AS offerings, count(DISTINCT (date, hall, meal)) AS services, count(DISTINCT date) AS dates, min(date) AS first_date"
    return table(con, f"""
        WITH o AS (SELECT {column} AS k, {counts} FROM old_in_window GROUP BY 1),
             n AS (SELECT {column} AS k, {counts} FROM new_in_window GROUP BY 1)
        SELECT coalesce(o.k, n.k) AS "{column}", o.offerings AS old_offerings, n.offerings AS new_offerings,
               o.services AS old_services, n.services AS new_services, o.dates AS old_dates, n.dates AS new_dates
        FROM o FULL JOIN n USING (k)
        ORDER BY {order}""")


def run() -> None:
    con = common.connect()
    unified = common.old_pipeline_dir()
    if not (unified / "dishes.parquet").exists():
        common.fail(f"the old pipeline's tables were not found in {unified} (set DINING_OLD_PIPELINE_DIR)")
    renamed = " ".join(f"WHEN '{old}' THEN '{new}'" for old, new in OLD_SOURCE_NAMES.items())
    for view, file in [("old", "dishes.parquet"), ("old_source_rows", "all_source_rows.parquet")]:
        # the old tables store the date as text and use two other source names
        con.execute(f"""CREATE VIEW {view} AS
                        SELECT * REPLACE (CAST(date AS DATE) AS date, CASE source {renamed} ELSE source END AS source)
                        FROM read_parquet('{unified / file}')""")
    con.execute(f"CREATE VIEW old_in_window AS SELECT *, term(date) AS term FROM old WHERE date <= DATE '{WINDOW_END}'")
    con.execute(f"CREATE VIEW new_in_window AS SELECT * FROM menu WHERE date <= DATE '{WINDOW_END}'")
    for statement in [COMPARED, SAME_SOURCE, STEP_ROWS]:
        con.execute(statement)

    # ---- (a) counts
    totals = con.execute("""SELECT (SELECT count(*) FROM old_in_window), count(*), count(DISTINCT (date, hall, meal)),
                                   count(DISTINCT date), count(DISTINCT dish_key) FROM new_in_window""").fetchall()[0]
    out = [f"# New unified tables against the old pipeline's table\n\nWindow: dates up to {WINDOW_END}. "
           "The old table is a reference, not ground truth.\n",
           f"## (a) Counts\n\nOld: {totals[0]:,} offerings. New: {totals[1]:,} offerings in {totals[2]:,} services on "
           f"{totals[3]:,} dates, {totals[4]:,} dish names. (Spec: old 216,074; new 216,069 / 17,996 / 1,520 / 3,272.)\n",
           "### By source\n\n" + side_by_side(con, "source", "1"),
           "### By hall\n\n" + side_by_side(con, "hall", "hall_order(coalesce(o.k, n.k))"),
           "### By term\n\n" + side_by_side(con, "term", "coalesce(o.first_date, n.first_date)")]

    # ---- (b) categories
    measured = {(side, old, new): (n, n_reason_fails) for side, old, new, n, n_reason_fails in con.execute("""
        SELECT side, old_source, new_source, count(*), count(*) FILTER (WHERE NOT reason_holds)
        FROM compared GROUP BY ALL""").fetchall()}
    category_rows, n_unexplained = [], 0
    for key in sorted(set(EXPECTED_CATEGORIES) | set(measured), key=lambda k: (k not in EXPECTED_CATEGORIES, k)):
        expected, why = EXPECTED_CATEGORIES.get(key, (None, "not predicted by the spec"))
        n, n_reason_fails = measured.get(key, (0, 0))
        unexplained = n_reason_fails if key in EXPECTED_CATEGORIES else n
        n_unexplained += unexplained
        category_rows.append((key[0], f"{key[1]} → {key[2]}", n, expected, "yes" if n == expected else "NO", unexplained, why))
    out.append("## (b) Every row in one category\n\n" + markdown(
        ["side", "old source → new source", "rows", "expected", "as expected", "unexplained rows", "intended difference"], category_rows))
    out.append(f"**Unexplained rows: {n_unexplained:,}.** A row is unexplained when the spec does not predict its pair of "
               "sources, or when the predicted reason does not hold for that row.\n")
    if n_unexplained:
        out.append(table(con, """SELECT * EXCLUDE (reason_holds) REPLACE (date::VARCHAR AS date) FROM compared WHERE NOT reason_holds
                                 ORDER BY date, hall_order(hall), meal_order(meal), dish_key LIMIT 200"""))
    out.append("### Outside the window\n\nThe old table's later rows were forecasts; the new table holds the menus "
               "captured on the day.\n\n" + table(con, f"""
        WITH o AS (SELECT date, count(*) AS n FROM old WHERE date > DATE '{WINDOW_END}' GROUP BY 1),
             n AS (SELECT date, count(*) AS n FROM offerings WHERE date > DATE '{WINDOW_END}' GROUP BY 1)
        SELECT coalesce(o.date, n.date)::VARCHAR AS date, o.n AS old_rows, n.n AS new_rows
        FROM o FULL JOIN n USING (date) ORDER BY 1"""))

    # ---- (c) field agreement
    differing = ", ".join(f"count(*) FILTER (WHERE NOT {field}) AS {field}" for field in FIELDS)
    out.append("## (c) Field agreement on rows both tables take from the same source\n\nNumber of rows whose value "
               "differs. Expected: 0 everywhere except F1, the entree.today rows whose allergens and halal tag the old "
               "pipeline had copied from Stanfood (5,816 rows).\n\n"
               + table(con, f"SELECT source, count(*) AS rows_compared, {differing} FROM same_source GROUP BY source ORDER BY source"))
    out.append("entree.today rows, split by whether the old pipeline had enriched the row from Stanfood:\n\n"
               + table(con, f"""SELECT old_enriched, count(*) AS rows_compared, {differing}
                                FROM same_source WHERE source = 'entree_today' GROUP BY old_enriched ORDER BY 1"""))

    # ---- (d) flags
    out.append("## (d) Flags\n\n### Old `service_validity` against new `schedule_status`, services in both tables\n\n"
               "The old flag came from scraped hours pages and applied one weekly pattern to summers and breaks. The new "
               "one reads `reference/hall_schedule.csv`, which states summers and breaks separately, so services the old "
               "pipeline called `ok` are `unscheduled` here wherever the researched schedule says the hall was closed. "
               "(With the spec's seed schedule, which has academic-year rows only, no old `ok` service was `unscheduled` "
               "and every summer service was `unknown`.)\n\n" + table(con, """
        WITH o AS (SELECT date, hall, meal, any_value(service_validity) AS old_service_validity FROM old_in_window GROUP BY ALL)
        SELECT s.schedule_status, s.schedule_period, o.old_service_validity, count(*) AS services
        FROM services s JOIN o USING (date, hall, meal)
        GROUP BY ALL ORDER BY 1, 2, 3"""))
    out.append("### Old `placeholder_like` against new `is_placeholder`, every row in both tables\n\n" + table(con, """
        SELECT count(*) AS rows_compared, count(*) FILTER (WHERE o.placeholder_like <> n.is_placeholder) AS rows_that_differ
        FROM old_in_window o JOIN new_in_window n USING (date, hall, meal, dish_key)"""))
    out.append("### Quantities the spec states\n\n" + markdown(
        ["quantity", "spec", "measured"], [(what, spec, con.execute(query).fetchall()[0][0]) for what, spec, query in SPEC_COUNTS]))

    # ---- (e) source steps and runs
    steps = con.sql(STEPS)
    out.append("## (e) The size of the source steps (§3.5)\n\nThe same services as listed by each official source and by "
               "Stanfood. Last column: the spec's services · items · % · %.\n\n" + markdown(
                   [*steps.columns, "spec"], [(*row, EXPECTED_STEPS.get(row[0], "")) for row in steps.fetchall()]))
    out.append("### Short source runs (§4.4): fewer than 28 services\n\n" + table(con, f"""
        SELECT source_tier, sources::VARCHAR AS sources, count(*) AS runs, sum(n_services)::INTEGER AS services,
               min(first_date)::VARCHAR AS first_date, max(last_date)::VARCHAR AS last_date
        FROM source_runs WHERE n_services < 28 AND first_date <= DATE '{WINDOW_END}'
        GROUP BY ALL ORDER BY 5, 1, 2"""))

    path = common.build_dir() / "checks" / "compare_to_old.md"
    common.write_text(path, "\n".join(out))
    print(f"wrote {path}: {n_unexplained:,} unexplained rows")
    con.close()


if __name__ == "__main__":
    run()
