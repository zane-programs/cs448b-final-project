"""Stanfood against the official menus of the same services, as a report (agents/data-pipeline.md §5).

    uv run tools/pipeline/checks/stanfood_agreement.py      writes data/build/checks/stanfood_agreement.md

Stanfood supplies four fifths of the unified table, and on some dates an official scrape lists
the same services. Comparing the two on those services says how far Stanfood can be trusted where
it is the only source (docs/research/03-eda.md §3.2-3.3). The report has three parts:

  (a) where the official data has each Stanfood dish: same service, same hall and day at another
      meal, another hall, an adjacent day, elsewhere, never; by month, hall and meal
  (b) diet tags and allergens of the same dish in the same service, split by Stanfood foodId
      cohort: a foodId first seen from 2025-01-25 on carries no diet tags (defect stanfood_tag_cliff)
  (c) the cohorts themselves: how many foodIds carry any diet tag

"Official" means the tier-1 scrapes, captured on the day (forecasts are left out), plus maleeka,
which is not adapted (§3.1) and is read here from the old pipeline's all_source_rows.parquet, in
place, when that file exists. Not part of the build; it reads data/build/ and changes nothing.
"""
from pipeline import common
from pipeline.checks.compare_to_old import table

STANFOOD_TAG_CLIFF = "2025-01-25"
# The week in which Stanfood's meal labels were rotated on most days (EDA §3.3).
ROTATED_WEEK = ("2026-10-26", "2026-10-31")
TAGS = ["is_vegetarian", "is_vegan", "is_gluten_free", "is_halal"]

# maleeka from the old pipeline's table: dates as text, allergens as a ';'-joined string.
MALEEKA = """
SELECT 'maleeka (not adapted)' AS source, CAST(date AS DATE) AS date, hall, meal, dish_key,
       is_vegetarian, is_vegan, is_gluten_free, is_halal,
       CASE WHEN allergens IS NULL THEN NULL WHEN allergens = '' THEN []::VARCHAR[]
            ELSE list_sort(string_split(allergens, ';')) END AS allergens
FROM read_parquet('{path}')
WHERE source = 'maleeka_sql'
"""

STATEMENTS = [
    # 1. Official rows: tier-1 sources, captured on the day of the service.
    ("official", """
        SELECT r.source, r.date, r.hall, r.meal, r.dish_key, r.is_vegetarian, r.is_vegan, r.is_gluten_free,
               r.is_halal, r.allergens
        FROM source_rows r
        JOIN ref_sources s USING (source)
        JOIN source_coverage c USING (date, hall, meal, source)
        WHERE s.tier = 1 AND c.outcome IN ('selected', 'lower_priority')
        {maleeka}"""),

    # 2. Stanfood rows with the cohort of their foodId.
    ("stanfood", f"""
        SELECT r.*, f.first_seen < DATE '{STANFOOD_TAG_CLIFF}' AS before_cliff
        FROM source_rows r
        JOIN (SELECT stanfood_food_id, min(date) AS first_seen FROM source_rows WHERE source = 'stanfood' GROUP BY 1) f
          USING (stanfood_food_id)
        WHERE r.source = 'stanfood'"""),

    # 3. (a) Every Stanfood row of a service that an official source also lists, placed by where
    #    the official data has the same dish name. The first category that applies wins.
    ("placed", """
        SELECT s.date, s.hall, s.meal, s.dish_key,
               CASE WHEN EXISTS (SELECT 1 FROM official o WHERE (o.date, o.hall, o.meal, o.dish_key) = (s.date, s.hall, s.meal, s.dish_key))
                    THEN '1 same service'
                    WHEN EXISTS (SELECT 1 FROM official o WHERE (o.date, o.hall, o.dish_key) = (s.date, s.hall, s.dish_key))
                    THEN '2 same hall and day, other meal'
                    WHEN EXISTS (SELECT 1 FROM official o WHERE (o.date, o.dish_key) = (s.date, s.dish_key))
                    THEN '3 same day, other hall'
                    WHEN EXISTS (SELECT 1 FROM official o WHERE o.hall = s.hall AND o.dish_key = s.dish_key
                                                           AND abs(date_diff('day', o.date, s.date)) = 1)
                    THEN '4 same hall, adjacent day'
                    WHEN EXISTS (SELECT 1 FROM official o WHERE o.dish_key = s.dish_key)
                    THEN '5 elsewhere in the official data'
                    ELSE '6 never in the official data'
               END AS found
        FROM stanfood s
        WHERE EXISTS (SELECT 1 FROM official o WHERE (o.date, o.hall, o.meal) = (s.date, s.hall, s.meal))"""),

    # 4. (b) The same dish in the same service, Stanfood beside each official source.
    ("matched", """
        SELECT o.source AS official_source, s.before_cliff,
               o.is_vegetarian AS o_veg, s.is_vegetarian AS s_veg, o.is_vegan AS o_vegan, s.is_vegan AS s_vegan,
               o.is_gluten_free AS o_gf, s.is_gluten_free AS s_gf, o.is_halal AS o_halal, s.is_halal AS s_halal,
               o.allergens AS o_allergens, s.allergens AS s_allergens
        FROM stanfood s
        JOIN official o USING (date, hall, meal, dish_key)"""),
]

# Share of Stanfood rows found in the same service, and the other categories, per group.
PLACED_BY = """
SELECT {group} AS "{label}", count(*) AS stanfood_rows,
       round(100.0 * count(*) FILTER (WHERE found = '1 same service') / count(*), 1) AS "same service, %",
       round(100.0 * count(*) FILTER (WHERE found = '2 same hall and day, other meal') / count(*), 1) AS "other meal, %",
       round(100.0 * count(*) FILTER (WHERE found >= '3') / count(*), 1) AS "elsewhere or never, %"
FROM placed {where}
GROUP BY 1 ORDER BY {order}
"""

# Per official source and cohort: official tags that Stanfood lacks, and Stanfood tags the
# official row contradicts. Stanfood never says False, so "lacks" means its tag is missing.
TAG_CONFUSION = """
SELECT official_source, CASE WHEN before_cliff THEN 'before' ELSE 'from' END || ' {cliff}' AS "foodId first seen",
       count(*) AS matched_rows, {columns}
FROM matched
GROUP BY ALL ORDER BY 1, 2
"""
TAG_COLUMNS = ", ".join(
    f'count(*) FILTER (WHERE o_{short}) AS "official {name}", '
    f'count(*) FILTER (WHERE o_{short} AND s_{short} IS NULL) AS "{name}: missing in Stanfood", '
    f'count(*) FILTER (WHERE o_{short} = false AND s_{short}) AS "{name}: Stanfood only"'
    for short, name in [("veg", "vegetarian"), ("vegan", "vegan"), ("gf", "gluten-free"), ("halal", "halal")])

ALLERGENS = """
SELECT official_source, CASE WHEN before_cliff THEN 'before' ELSE 'from' END || ' {cliff}' AS "foodId first seen",
       count(*) AS matched_rows,
       round(100.0 * count(*) FILTER (WHERE o_allergens = s_allergens) / count(*), 1) AS "exact, %",
       count(*) FILTER (WHERE len(o_allergens) > 0 AND len(s_allergens) = 0) AS "official some, Stanfood none",
       count(*) FILTER (WHERE len(o_allergens) = 0 AND len(s_allergens) > 0) AS "official none, Stanfood some",
       count(*) FILTER (WHERE len(o_allergens) > 0 AND len(s_allergens) > 0 AND o_allergens <> s_allergens) AS "both some, different"
FROM matched
WHERE o_allergens IS NOT NULL
GROUP BY ALL ORDER BY 1, 2
"""

COHORTS = f"""
SELECT CASE WHEN before_cliff THEN 'before' ELSE 'from' END || ' {STANFOOD_TAG_CLIFF}' AS "foodId first seen",
       count(*) AS food_ids, count(*) FILTER (WHERE any_tag) AS "with any diet tag",
       round(100.0 * count(*) FILTER (WHERE any_tag) / count(*), 1) AS "%"
FROM (SELECT stanfood_food_id, bool_or(before_cliff) AS before_cliff,
             bool_or(coalesce(is_vegetarian or is_vegan or is_gluten_free or is_halal, false)) AS any_tag
      FROM stanfood GROUP BY 1)
GROUP BY 1 ORDER BY 1
"""


def run() -> None:
    con = common.connect()
    old_rows = common.data_dir() / "data" / "unified" / "all_source_rows.parquet"
    maleeka = f"UNION ALL {MALEEKA.format(path=old_rows)}" if old_rows.exists() else ""
    for name, select in STATEMENTS:
        con.execute(f"CREATE TABLE {name} AS {select.format(maleeka=maleeka)}")

    totals = con.execute("SELECT count(*), count(DISTINCT (date, hall, meal)), min(date), max(date) FROM placed").fetchall()[0]
    out = ["# Stanfood against the official menus of the same services\n",
           "Official data: the tier-1 scrapes captured on the day" + (", and maleeka (not adapted), from the old pipeline's "
           "source rows" if maleeka else "; maleeka was left out because the old pipeline's source rows were not found")
           + ". docs/research/03-eda.md §3.2-3.3 has the same comparison on the old table.\n",
           f"## (a) Where the official data has each Stanfood dish\n\n{totals[0]:,} Stanfood rows in {totals[1]:,} services "
           f"that an official source also lists, {totals[2]} to {totals[3]}.\n\n" + table(con, """
               SELECT found AS "the official data lists the dish", count(*) AS stanfood_rows,
                      round(100.0 * count(*) / sum(count(*)) OVER (), 2) AS "%"
               FROM placed GROUP BY 1 ORDER BY 1"""),
           "### By month\n\n" + table(con, PLACED_BY.format(group="strftime(date, '%Y-%m')", label="month", where="", order="1")),
           f"### Leaving out {ROTATED_WEEK[0]} to {ROTATED_WEEK[1]} (the week of rotated meal labels)\n\n" + table(con, PLACED_BY.format(
               group="'all months'", label="months", where=f"WHERE date NOT BETWEEN DATE '{ROTATED_WEEK[0]}' AND DATE '{ROTATED_WEEK[1]}'",
               order="1")),
           "### By hall\n\n" + table(con, PLACED_BY.format(group="hall", label="hall", where="", order="hall_order(hall)")),
           "### By meal\n\n" + table(con, PLACED_BY.format(group="meal", label="meal", where="", order="meal_order(meal)")),
           "### Ignoring the meal label\n\nShare of those rows whose dish the official data lists at the same hall on the "
           "same day, at any meal:\n\n" + table(con, """
               SELECT round(100.0 * count(*) FILTER (WHERE found < '3') / count(*), 1) AS "same hall and day, %" FROM placed"""),
           f"## (b) Tags and allergens of the same dish in the same service\n\nStanfood records a tag only when it is "
           f"present, so an official tag that Stanfood lacks is \"missing in Stanfood\". foodIds first seen from "
           f"{STANFOOD_TAG_CLIFF} on carry no diet tags (defect `stanfood_tag_cliff`).\n\n"
           + table(con, TAG_CONFUSION.format(cliff=STANFOOD_TAG_CLIFF, columns=TAG_COLUMNS)),
           "### Allergens (rows where the official source has an allergen field)\n\nStanfood's allergens are one snapshot "
           "per foodId, taken 2026-11-01, applied to every date.\n\n" + table(con, ALLERGENS.format(cliff=STANFOOD_TAG_CLIFF)),
           "## (c) The foodId cohorts\n\n" + table(con, COHORTS)]

    path = common.build_dir() / "checks" / "stanfood_agreement.md"
    common.write_text(path, "\n".join(out))
    same = con.execute("SELECT round(100.0 * count(*) FILTER (WHERE found = '1 same service') / count(*), 1) FROM placed").fetchall()[0][0]
    print(f"wrote {path}: {same}% of {totals[0]:,} Stanfood rows are in the official menu of the same service")
    con.close()


if __name__ == "__main__":
    run()
