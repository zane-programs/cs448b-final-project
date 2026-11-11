"""Stage 3: one row per service, with everything that is a fact about the service (§4.4).

A service is one date x hall x meal that has a menu in 2_offerings. This stage adds, once per
service: which source it came from and how long that source's run is, its place in the calendar
(weekday, term, listing era), what the hall's published schedule says about it, and two quality
flags (a Stanfood day whose meal labels look rotated; a menu of three dishes or fewer).

Reads   data/build/2_offerings.parquet, 2_source_coverage.parquet, 1_source_rows/*.parquet,
        reference/hall_schedule.csv, calendar_periods.csv, listing_eras.csv, sources.csv
Writes  data/build/3_services.parquet       one row per service
        data/build/3_source_runs.parquet    one row per run of consecutive services from one source tier

schedule_status says what the published schedule implies. It does not claim that a hall was
open or closed on a given day, and nothing is removed here: a service the schedule says was not
served stays in the table, marked `unscheduled`.

The stage is the ordered list of SQL statements below. Each creates one named table.
"""
from pipeline import common

# meal_label_suspect: a dish is profiled once official sources list it this many times ...
PROFILE_MIN_ROWS = 5
# ... it is "breakfast only" / "never breakfast" if at least 90% / at most 10% of those are at Breakfast ...
BREAKFAST_ONLY_PERCENT = 90
NEVER_BREAKFAST_PERCENT = 10
# ... and a Stanfood hall-day is suspect when its Breakfast lists at least this many never-breakfast dishes.
SUSPECT_MIN_DISHES = 3
# A menu this short is a stub or a capture fragment, not a meal service.
FRAGMENT_MAX_DISHES = 3

STATEMENTS = [
    # 1. The services, counted from the offerings.
    ("service_menus", """
        SELECT date, hall, meal, any_value(source) AS source,
               count(*)::INTEGER AS n_offerings,
               (count(*) FILTER (WHERE is_placeholder(dish_key)))::INTEGER AS n_placeholders
        FROM offerings
        GROUP BY date, hall, meal"""),

    # 2. Calendar facts. A date inside no row of calendar_periods.csv is in the academic year.
    ("service_calendar", """
        SELECT m.*, s.tier AS source_tier,
               dayname(m.date) AS weekday,
               isodow(m.date) >= 6 AS is_weekend,
               CASE WHEN isodow(m.date) >= 6 THEN 'weekend' ELSE 'weekday' END AS day_type,
               term(m.date) AS term, term_start(m.date) AS term_start,
               e.era AS listing_era,
               coalesce(p.period, 'academic_year') AS schedule_period
        FROM service_menus m
        JOIN ref_sources s USING (source)
        LEFT JOIN ref_listing_eras e
               ON m.date >= coalesce(e.start, DATE '0001-01-01') AND m.date <= coalesce(e."end", DATE '9999-12-31')
        LEFT JOIN ref_calendar_periods p ON m.date BETWEEN p.start AND p."end" """),

    # 3. The other sources that list each service and lost on priority.
    ("service_other_sources", """
        SELECT c.date, c.hall, c.meal, list(c.source ORDER BY s.priority) AS other_sources
        FROM source_coverage c
        JOIN ref_sources s USING (source)
        WHERE c.outcome = 'lower_priority'
        GROUP BY c.date, c.hall, c.meal"""),

    # 4. Source runs. Within one hall and meal, in date order, a new run starts whenever the
    #    source tier differs from the previous service's. Short runs are the windows where a
    #    hall's series switches source for a few days (and with it, which fields exist).
    ("service_runs", """
        SELECT date, hall, meal, source, source_tier,
               sum(starts_run) OVER (PARTITION BY hall, meal ORDER BY date) AS run_number
        FROM (SELECT *, CASE WHEN source_tier = lag(source_tier) OVER (PARTITION BY hall, meal ORDER BY date)
                             THEN 0 ELSE 1 END AS starts_run
              FROM service_calendar)"""),
    ("source_runs", """
        SELECT hall, meal, run_number, any_value(source_tier) AS source_tier,
               list_sort(list(DISTINCT source)) AS sources,
               min(date) AS first_date, max(date) AS last_date, count(*)::INTEGER AS n_services
        FROM service_runs
        GROUP BY hall, meal, run_number"""),

    # 5. The hall schedule, with blank valid_from / valid_to read as open-ended.
    ("schedule", """
        SELECT hall, day_type, meal, period, status, basis, confidence,
               coalesce(valid_from, DATE '0001-01-01') AS from_date,
               coalesce(valid_to, DATE '9999-12-31') AS to_date
        FROM ref_hall_schedule"""),

    # 6. The schedule row for each service: same hall, day type, meal and period, and a date
    #    range that contains the date. `brunch` is the row for the same day's Lunch, needed
    #    because weekend brunch may be filed under Breakfast.
    ("service_schedule", """
        SELECT c.date, c.hall, c.meal, r.status AS row_status, r.basis, r.confidence,
               brunch.status AS same_day_lunch_status
        FROM service_calendar c
        LEFT JOIN schedule r
               ON r.hall = c.hall AND r.day_type = c.day_type AND r.meal = c.meal
              AND r.period = c.schedule_period AND c.date BETWEEN r.from_date AND r.to_date
        LEFT JOIN schedule brunch
               ON brunch.hall = c.hall AND brunch.day_type = c.day_type AND brunch.meal = 'Lunch'
              AND brunch.period = c.schedule_period AND c.date BETWEEN brunch.from_date AND brunch.to_date"""),

    # 7. meal_label_suspect, step 1: where official sources list each dish. Forecasts do not count.
    ("meal_profile", f"""
        SELECT r.dish_key, count(*) AS n_rows,
               CASE WHEN 100 * count(*) FILTER (WHERE r.meal = 'Breakfast') >= {BREAKFAST_ONLY_PERCENT} * count(*) THEN 'breakfast_only'
                    WHEN 100 * count(*) FILTER (WHERE r.meal = 'Breakfast') <= {NEVER_BREAKFAST_PERCENT} * count(*) THEN 'never_breakfast'
                    ELSE 'both'
               END AS profile
        FROM source_rows r
        JOIN ref_sources s USING (source)
        JOIN source_coverage c USING (date, hall, meal, source)
        WHERE s.tier IN (1, 2) AND c.outcome <> 'forecast'
        GROUP BY r.dish_key
        HAVING count(*) >= {PROFILE_MIN_ROWS}"""),

    #    step 2: what each Stanfood Breakfast is made of.
    ("stanfood_breakfasts", """
        SELECT b.date, b.hall,
               count(DISTINCT b.dish_key) FILTER (WHERE p.profile = 'never_breakfast') AS n_never_breakfast,
               count(DISTINCT b.dish_key) FILTER (WHERE p.profile = 'breakfast_only') AS n_breakfast_only
        FROM source_rows b
        LEFT JOIN meal_profile p USING (dish_key)
        WHERE b.source = 'stanfood' AND b.meal = 'Breakfast'
        GROUP BY b.date, b.hall"""),

    #    step 3: a Breakfast made of lunch and dinner dishes means the whole day's labels are
    #    rotated, so every Stanfood-sourced service of that hall-day is marked.
    ("suspect_hall_days", f"""
        SELECT date, hall
        FROM stanfood_breakfasts
        WHERE n_never_breakfast >= {SUSPECT_MIN_DISHES} AND n_never_breakfast > n_breakfast_only"""),

    # 8. The services table.
    ("services", f"""
        SELECT c.date, c.hall, c.meal, c.source, c.source_tier,
               runs.n_services AS source_run_length,
               coalesce(o.other_sources, []::VARCHAR[]) AS other_sources,
               c.n_offerings, c.n_placeholders, c.weekday, c.is_weekend, c.term, c.term_start,
               c.listing_era, c.schedule_period,
               CASE WHEN k.row_status IS NULL OR k.row_status = 'unknown' THEN 'unknown'
                    WHEN k.row_status = 'served' THEN 'scheduled'
                    -- not served: a weekend Breakfast at a hall that serves brunch that day is
                    -- probably the brunch filed under Breakfast
                    WHEN c.is_weekend AND c.meal = 'Breakfast' AND k.same_day_lunch_status = 'served' THEN 'weekend_breakfast'
                    ELSE 'unscheduled'
               END AS schedule_status,
               k.basis AS schedule_basis, k.confidence AS schedule_confidence,
               c.source = 'stanfood' AND suspect.date IS NOT NULL AS meal_label_suspect,
               c.n_offerings <= {FRAGMENT_MAX_DISHES} AS is_fragment,
               -- the shared default filter: dropped only when a schedule row says "not served"
               -- (unknown stays in scope) or when the menu is a fragment
               schedule_status <> 'unscheduled' AND NOT is_fragment AS in_default_scope
        FROM service_calendar c
        JOIN service_runs r USING (date, hall, meal)
        JOIN source_runs runs USING (hall, meal, run_number)
        JOIN service_schedule k USING (date, hall, meal)
        LEFT JOIN service_other_sources o USING (date, hall, meal)
        LEFT JOIN suspect_hall_days suspect USING (date, hall)"""),
]

# Things that must not happen. Each query lists violations; any row stops the build.
CHECKS = [
    ("hall_schedule.csv has a value outside its vocabulary",
     """SELECT * FROM ref_hall_schedule
        WHERE hall NOT IN (SELECT hall FROM ref_halls) OR day_type NOT IN ('weekday', 'weekend')
           OR meal NOT IN ('Breakfast', 'Lunch', 'Dinner') OR period NOT IN ('academic_year', 'summer', 'break')
           OR status NOT IN ('served', 'not_served', 'unknown') OR confidence NOT IN ('high', 'medium', 'low')
           OR basis NOT IN ('documented', 'menu_cadence', 'owner_report') OR valid_from > valid_to
           OR hall IS NULL OR day_type IS NULL OR meal IS NULL OR period IS NULL OR status IS NULL OR confidence IS NULL"""),
    ("calendar_periods.csv has a value outside its vocabulary",
     """SELECT * FROM ref_calendar_periods
        WHERE period IS NULL OR period NOT IN ('summer', 'break') OR start IS NULL OR "end" IS NULL OR start > "end" """),
    ("calendar_periods.csv has two rows that share a date",
     """SELECT a.label, b.label FROM ref_calendar_periods a JOIN ref_calendar_periods b
          ON a.start <= b."end" AND b.start <= a."end" AND (a.start, a.label) < (b.start, b.label)"""),
    ("hall_schedule.csv has overlapping rows (two rows answer for the same hall, day type, meal, period and date)",
     """SELECT a.hall, a.day_type, a.meal, a.period, greatest(a.from_date, b.from_date) AS first_shared_date
        FROM (SELECT *, row_number() OVER (ORDER BY hall, day_type, meal, period, from_date, to_date, status) AS n FROM schedule) a
        JOIN (SELECT *, row_number() OVER (ORDER BY hall, day_type, meal, period, from_date, to_date, status) AS n FROM schedule) b
          ON a.hall = b.hall AND a.day_type = b.day_type AND a.meal = b.meal AND a.period = b.period
         AND a.from_date <= b.to_date AND b.from_date <= a.to_date AND a.n < b.n"""),
    # A service's period comes from the calendar, so such a row could never apply on those dates.
    ("hall_schedule.csv has a summer or break row that reaches outside the calendar's windows for that period",
     """SELECT r.hall, r.day_type, r.meal, r.period, r.from_date, r.to_date FROM schedule r
        WHERE r.period <> 'academic_year'
          AND NOT EXISTS (SELECT 1 FROM ref_calendar_periods p
                          WHERE p.period = r.period AND r.from_date >= p.start AND r.to_date <= p."end")"""),
    ("a service date that is not in exactly one listing era",
     "SELECT date, count(*) AS n FROM service_calendar GROUP BY date, hall, meal HAVING count(*) <> 1 OR any_value(listing_era) IS NULL"),
    ("a service with more than one source",
     "SELECT date, hall, meal FROM offerings GROUP BY date, hall, meal HAVING count(DISTINCT source) > 1"),
]


def run() -> None:
    print("stage 3: services")
    con = common.connect(before_stage=3)
    common.run_statements(con, STATEMENTS)
    for message, query in CHECKS:
        common.must_be_empty(con, query, message)
    common.write_table(con, "services", "SELECT * FROM services ORDER BY date, hall_order(hall), meal_order(meal)")
    common.write_table(con, "source_runs", """
        SELECT hall, meal, source_tier, sources, first_date, last_date, n_services
        FROM source_runs ORDER BY hall_order(hall), meal_order(meal), first_date""")
    statuses = con.execute("SELECT schedule_status, count(*) FROM services GROUP BY 1 ORDER BY 1").fetchall()
    print(f"  {common.count(con, 'services'):,} services in {common.count(con, 'source_runs'):,} source runs; "
          + ", ".join(f"{status} {n:,}" for status, n in statuses))
    con.close()


if __name__ == "__main__":
    run()
