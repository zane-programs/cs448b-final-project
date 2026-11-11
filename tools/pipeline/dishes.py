"""Stage 4: one row per dish name, and how constantly each dish is listed (§4.5, §4.6).

A dish is a published name (dish_key). This stage describes each one: its usual spelling, where
and when it is listed, what the sources know about it, and whether it is "always on".

Always-on is the pipeline's answer to station items and staples ("Panini Station", "Composed
Salad", "Steel Cut Oatmeal"). The official site started listing such items on three dates, and
each time every per-menu share moved. Rather than keep a hand-made list, the build counts: a
dish is always-on in a hall, term and meal when it is on at least half of that cell's services.
An analysis can then be run with and without those rows.

Reads   data/build/2_offerings.parquet, 3_services.parquet, 1_source_rows/*.parquet, reference/sources.csv
Writes  data/build/4_dishes.parquet          one row per dish_key
        data/build/4_dish_presence.parquet   one row per dish x hall x term x meal that occurs

The stage is the ordered list of SQL statements below, each creating one named table, plus one
Python step that derives the looser name key and the name marker (common.dish_base_key).
"""
import pyarrow as pa

from pipeline import common

# A dish is always-on in a hall x term x meal with at least this many services ...
ALWAYS_ON_MIN_SERVICES = 20
# ... when it is listed on at least this share of them.
ALWAYS_ON_MIN_PERCENT = 50

STATEMENTS = [
    # 1. Where and when each dish is listed, counted from the unified table.
    ("dish_counts", """
        SELECT o.dish_key,
               count(*)::INTEGER AS n_offerings,
               count(DISTINCT o.date)::INTEGER AS n_dates,
               count(DISTINCT o.hall)::INTEGER AS n_halls,
               min(o.date) AS first_date, max(o.date) AS last_date,
               list(DISTINCT o.source ORDER BY o.source) AS sources
        FROM offerings o
        GROUP BY o.dish_key"""),

    # 2. The spelling shown for the dish: the most frequent one; ties go to the smallest.
    ("dish_spelling", """
        SELECT dish_key, dish_name
        FROM (SELECT dish_key, dish_name, count(*) AS n FROM offerings GROUP BY dish_key, dish_name)
        QUALIFY row_number() OVER (PARTITION BY dish_key ORDER BY n DESC, dish_name) = 1"""),

    # 3. What any source row says about the name, kept or not: whether an official source ever
    #    lists it, how many different ingredient lists it has had, its recipe codes.
    ("dish_source_facts", """
        SELECT r.dish_key,
               bool_or(s.tier IN (1, 2)) AS seen_in_official,
               count(DISTINCT r.ingredients)::INTEGER AS n_ingredient_lists,
               coalesce(list(DISTINCT r.recipe_code ORDER BY r.recipe_code) FILTER (WHERE r.recipe_code IS NOT NULL),
                        []::VARCHAR[]) AS recipe_codes,
               min(r.photo_url) AS photo_url
        FROM source_rows r
        JOIN ref_sources s USING (source)
        GROUP BY r.dish_key"""),

    # 4. The first date of the name's Stanfood foodId(s).
    ("dish_stanfood_first_seen", """
        SELECT r.dish_key, min(f.first_seen) AS stanfood_first_seen
        FROM (SELECT DISTINCT dish_key, stanfood_food_id FROM source_rows WHERE source = 'stanfood') r
        JOIN (SELECT stanfood_food_id, min(date) AS first_seen FROM source_rows WHERE source = 'stanfood' GROUP BY 1) f
          USING (stanfood_food_id)
        GROUP BY r.dish_key"""),

    # 5. Presence: in each hall x term x meal, on how many of the services is the dish listed?
    ("cell_services", """
        SELECT hall, term, meal, count(*)::INTEGER AS n_services
        FROM services
        GROUP BY hall, term, meal"""),
    ("dish_presence", f"""
        SELECT o.dish_key, o.hall, s.term, o.meal,
               count(*)::INTEGER AS n_services_listed,
               any_value(c.n_services) AS n_services,
               round(count(*) / any_value(c.n_services), 4) AS share,
               any_value(c.n_services) >= {ALWAYS_ON_MIN_SERVICES}
                   AND 100 * count(*) >= {ALWAYS_ON_MIN_PERCENT} * any_value(c.n_services) AS is_always_on
        FROM offerings o
        JOIN services s USING (date, hall, meal)
        JOIN cell_services c ON c.hall = o.hall AND c.term = s.term AND c.meal = o.meal
        GROUP BY o.dish_key, o.hall, s.term, o.meal"""),

    # 6. The dishes table. dish_name_keys is the Python step (see run()).
    ("dishes", """
        SELECT c.dish_key, sp.dish_name, k.dish_base_key, k.name_marker,
               c.n_offerings, c.n_dates, c.n_halls, c.first_date, c.last_date, c.sources,
               f.seen_in_official, f.n_ingredient_lists, f.recipe_codes,
               sf.stanfood_first_seen, f.photo_url,
               is_placeholder(c.dish_key) AS is_placeholder,
               c.dish_key IN (SELECT dish_key FROM dish_presence WHERE is_always_on) AS ever_always_on
        FROM dish_counts c
        JOIN dish_spelling sp USING (dish_key)
        JOIN dish_name_keys k USING (dish_key)
        JOIN dish_source_facts f USING (dish_key)
        LEFT JOIN dish_stanfood_first_seen sf USING (dish_key)"""),
]

# Things that must not happen. Each query lists violations; any row stops the build.
CHECKS = [
    ("an offering whose dish is missing from the dishes table",
     "SELECT DISTINCT dish_key FROM offerings WHERE dish_key NOT IN (SELECT dish_key FROM dishes)"),
    ("a dish_key that appears twice in the dishes table",
     "SELECT dish_key FROM dishes GROUP BY dish_key HAVING count(*) > 1"),
]


def run() -> None:
    print("stage 4: dishes")
    con = common.connect(before_stage=4)

    # The one Python step: the looser grouping key and the marker carried by each name.
    keys = [key for (key,) in con.execute("SELECT DISTINCT dish_key FROM offerings ORDER BY dish_key").fetchall()]
    con.register("dish_name_keys", pa.table({
        "dish_key": pa.array(keys, pa.string()),
        "dish_base_key": pa.array([common.dish_base_key(key) for key in keys], pa.string()),
        "name_marker": pa.array([common.name_marker(key) for key in keys], pa.string())}))

    common.run_statements(con, STATEMENTS)
    for message, query in CHECKS:
        common.must_be_empty(con, query, message)
    common.write_table(con, "dishes", "SELECT * FROM dishes ORDER BY dish_key")
    common.write_table(con, "dish_presence",
                       "SELECT * FROM dish_presence ORDER BY dish_key, hall_order(hall), term, meal_order(meal)")
    always_on = con.execute("SELECT count(*), count(DISTINCT dish_key) FROM dish_presence WHERE is_always_on").fetchall()[0]
    print(f"  {common.count(con, 'dishes'):,} dishes; {always_on[0]:,} always-on cells over {always_on[1]} names")
    con.close()


if __name__ == "__main__":
    run()
