"""Stage 2: one menu per service (agents/data-pipeline.md §4.3).

A service is one date x hall x meal. Several sources can list the same service; this stage
keeps the whole menu of exactly one of them, the one with the lowest priority number in
sources.csv, and nothing from the others. No field of one source is ever copied into another
source's row, so every offering can be traced to a single file of a single source.

Reads   data/build/1_source_rows/*.parquet, reference/sources.csv, reference/known_defects.csv
Writes  data/build/2_offerings.parquet         one row per dish name per service
        data/build/2_source_coverage.parquet   one row per service and source: what happened to it

The stage is the ordered list of SQL statements below. Each creates one named table.
"""
from pipeline import common

# Stanfood's EVGR rows from this date on are 18 one-item services and a Branner menu filed under
# EVGR (defect stanfood_evgr_artifacts).
EVGR_ARTIFACTS_FROM = "2026-02-01"
# A Stanfood foodId first seen from this date on carries no diet tags at all (defect stanfood_tag_cliff).
STANFOOD_TAG_CLIFF = "2025-01-25"

STATEMENTS = [
    # 1. Every row of every source, with its source's priority and the exclusion rule that
    #    applies to it, if any. The forecast rule covers the sources known_defects.csv lists
    #    for it: a menu captured before its day is a forecast, not what was served.
    ("all_rows", f"""
        SELECT r.*, s.priority, s.reports_false_tags,
               CASE WHEN r.captured_on < r.date
                         AND list_contains((SELECT string_split(source, '|') FROM ref_known_defects WHERE id = 'forecast_capture'), r.source)
                    THEN 'forecast_capture'
                    WHEN r.source = 'stanfood' AND r.hall = 'EVGR' AND r.date >= DATE '{EVGR_ARTIFACTS_FROM}'
                    THEN 'stanfood_evgr_artifacts'
               END AS excluded_by
        FROM source_rows r
        LEFT JOIN ref_sources s USING (source)"""),

    # 2. Rows that can be chosen: not excluded, and one row per dish name within a source's
    #    service (a source that lists a name twice keeps its first listing).
    ("candidate_rows", """
        SELECT *
        FROM all_rows
        WHERE excluded_by IS NULL
        QUALIFY row_number() OVER (PARTITION BY source, date, hall, meal, dish_key ORDER BY position, dish_name) = 1"""),

    # 3. The source kept for each service: the lowest priority number among those that list it.
    ("service_source", """
        SELECT date, hall, meal, arg_min(source, priority) AS source
        FROM candidate_rows
        GROUP BY date, hall, meal"""),

    # 4. The date each Stanfood foodId first appears, over all of Stanfood's rows. The app's
    #    tags are one snapshot per foodId, and foodIds born after the cliff have none.
    ("stanfood_food_first_seen", """
        SELECT stanfood_food_id, min(date) AS first_seen
        FROM source_rows
        WHERE source = 'stanfood'
        GROUP BY stanfood_food_id"""),

    # 5. The unified table: every candidate row of the kept source, and only those.
    ("offerings", f"""
        SELECT c.date, c.hall, c.meal, c.dish_key, c.dish_name,
               dense_rank() OVER (PARTITION BY c.date, c.hall, c.meal ORDER BY c.position)::INTEGER AS position,
               c.source, c.ingredients, c.allergens, c.trace_allergens,
               c.is_vegetarian, c.is_vegan, c.is_gluten_free, c.is_halal,
               CASE WHEN c.reports_false_tags THEN 'explicit'
                    WHEN c.source = 'stanfood' AND f.first_seen < DATE '{STANFOOD_TAG_CLIFF}' THEN 'positive_only'
                    ELSE 'none'
               END AS diet_tag_coverage,
               coalesce(c.captured_on, c.date) AS attributes_as_of,
               c.recipe_code, c.adjustments
        FROM candidate_rows c
        JOIN service_source k USING (date, hall, meal, source)
        LEFT JOIN stanfood_food_first_seen f USING (stanfood_food_id)"""),

    # 6. What happened to each source in each service it lists.
    ("source_coverage", """
        SELECT r.date, r.hall, r.meal, r.source,
               count(DISTINCT r.dish_key)::INTEGER AS n_rows,
               CASE WHEN any_value(r.excluded_by) = 'forecast_capture' THEN 'forecast'
                    WHEN any_value(r.excluded_by) IS NOT NULL THEN 'excluded_defect'
                    WHEN r.source = any_value(k.source) THEN 'selected'
                    ELSE 'lower_priority'
               END AS outcome,
               any_value(r.excluded_by) AS defect_id
        FROM all_rows r
        LEFT JOIN service_source k USING (date, hall, meal)
        GROUP BY r.date, r.hall, r.meal, r.source"""),
]

# Things that must not happen. Each query lists violations; any row stops the build.
CHECKS = [
    ("source rows from a source that sources.csv does not list",
     "SELECT DISTINCT source FROM all_rows WHERE priority IS NULL"),
    ("adjustment ids that known_defects.csv does not list",
     """SELECT DISTINCT source, id FROM (SELECT source, unnest(adjustments) AS id FROM source_rows)
        WHERE id NOT IN (SELECT id FROM ref_known_defects)"""),
    # (entree.today's merged menu versions are the known exception: there two dishes share an Index)
    ("two dishes at one position of one source's service",
     """SELECT source, date, hall, meal, position FROM source_rows
        WHERE NOT list_contains(adjustments, 'entree_index_collision') GROUP BY ALL HAVING count(*) > 1"""),
    ("a source's service that is only partly excluded",
     "SELECT source, date, hall, meal FROM all_rows GROUP BY ALL HAVING count(DISTINCT coalesce(excluded_by, '')) > 1"),
    ("offerings that are not unique on (date, hall, meal, dish_key)",
     "SELECT date, hall, meal, dish_key FROM offerings GROUP BY ALL HAVING count(*) > 1"),
]


def run() -> None:
    print("stage 2: reconcile")
    con = common.connect(before_stage=2)
    common.run_statements(con, STATEMENTS)
    for message, query in CHECKS:
        common.must_be_empty(con, query, message)
    common.write_table(con, "offerings",
                       "SELECT * FROM offerings ORDER BY date, hall_order(hall), meal_order(meal), position, dish_key")
    common.write_table(con, "source_coverage",
                       "SELECT c.* FROM source_coverage c JOIN ref_sources s USING (source) "
                       "ORDER BY c.date, hall_order(c.hall), meal_order(c.meal), s.priority")
    print(f"  {common.count(con, 'offerings'):,} offerings in {common.count(con, 'service_source'):,} services")
    con.close()


if __name__ == "__main__":
    run()
