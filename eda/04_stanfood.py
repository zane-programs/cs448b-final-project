# /// script
# requires-python = ">=3.10"
# dependencies = ["duckdb", "pandas", "pyarrow"]
# ///
"""Stanfood specifically: share of the table, where its tags are missing, how often its rows sit at
the wrong meal/hall/day, and when that started. Uses all_source_rows.parquet (every Stanfood row,
including the ones an official scrape replaced) so Stanfood can be compared with official scrapes
of the same service.

    uv run eda/04_stanfood.py [DATA_DIR]
"""
from common import connect, show

con = connect()
con.execute("create temp view sf as select * from a where source='stanfood'")
con.execute("create temp table fc as select food_id, min(date) first_seen, any_value(diet_flags) flags, any_value(allergens) allergens, any_value(photo_url) photo, count(*) n from sf group by 1")

show(con, "Size: every Stanfood row vs the part kept in dishes vs the whole table", """
select 'stanfood, all adapter rows' what, count(*) n_rows, count(distinct date) dates, count(distinct (date,hall)) hall_days,
       count(distinct (date,hall,meal)) services, count(distinct dish_key) names, count(distinct food_id) food_ids, min(date) first_date, max(date) last_date from sf
union all select 'stanfood rows kept in dishes', count(*), count(distinct date), count(distinct (date,hall)), count(distinct (date,hall,meal)), count(distinct dish_key), count(distinct food_id), min(date), max(date) from d where source='stanfood'
union all select 'dishes, all sources, from 2024-03-27', count(*), count(distinct date), count(distinct (date,hall)), count(distinct (date,hall,meal)), count(distinct dish_key), null, min(date), max(date) from d where date >= '2024-03-27'
union all select 'dishes, official-derived only, from 2024-03-27', count(*), count(distinct date), count(distinct (date,hall)), count(distinct (date,hall,meal)), count(distinct dish_key), null, min(date), max(date) from d where date >= '2024-03-27' and source <> 'stanfood'
union all select 'dishes, official-derived only, halls other than Arrillaga', count(*), count(distinct date), count(distinct (date,hall)), count(distinct (date,hall,meal)), count(distinct dish_key), null, min(date), max(date) from d where source <> 'stanfood' and hall <> 'Arrillaga'
union all select 'dishes, everything', count(*), count(distinct date), count(distinct (date,hall)), count(distinct (date,hall,meal)), count(distinct dish_key), null, min(date), max(date) from d""")
show(con, "Dates on which every kept row is Stanfood", "select count(*) dates from (select date from d group by 1 having bool_and(source='stanfood'))")

show(con, "Per-foodId attributes never vary across dates (tags, allergens, name, photo): foodIds with more than one value", """
select count(*) food_ids, sum((nf>1)::int) multi_tagsets, sum((na>1)::int) multi_allergens, sum((nn>1)::int) multi_names, sum((np>1)::int) multi_photos
from (select food_id, count(distinct diet_flags) nf, count(distinct allergens) na, count(distinct dish_key) nn, count(distinct photo_url) np from sf group by 1)""")
show(con, "Tag presence by the term in which the foodId was first seen", """
select term(first_seen) first_seen_term, count(*) food_ids, sum(n) n_rows,
       round(100*avg((flags<>'')::int),1) pct_food_ids_with_any_diet_tag, round(100*avg((allergens<>'')::int),1) pct_food_ids_with_any_allergen,
       round(100*avg((photo is not null)::int),1) pct_food_ids_with_photo
from fc group by 1 order by 1""")
show(con, "The cliff, by first-seen date (foodIds, how many carry any diet tag)", """
select first_seen, count(*) food_ids, sum((flags<>'')::int) with_any_diet_tag from fc where first_seen between '2025-01-13' and '2025-02-09' group by 1 order by 1""")
show(con, "Share of kept Stanfood rows whose foodId was first seen on/after 2025-01-25, by month", """
select substr(d.date,1,7) ym, count(*) n_rows, round(100*avg((fc.first_seen >= '2025-01-25')::int),1) pct_rows_post_cliff_food_id,
       round(100*avg((d.diet_flags<>'')::int),1) pct_rows_any_diet_tag
from d join fc using (food_id) where d.source='stanfood' group by 1 order by 1""")

con.execute("""create temp view j as
select o.source official_source, (fc.first_seen < '2025-01-25') pre_cliff, o.allergens oa, s.allergens sa,
       o.is_vegetarian oveg, s.is_vegetarian sveg, o.is_vegan ovgn, s.is_vegan svgn, o.is_gluten_free ogf, s.is_gluten_free sgf,
       o.is_halal ohal, s.is_halal shal
from a o join sf s using (date, hall, meal, dish_key) join fc on fc.food_id = s.food_id
where o.source in ('neilmin','flammingfrost','maleeka_sql','deanbarrow_savor','entree_today')""")
show(con, "Stanfood vs official tags on the same dish in the same service, split at the cliff (rows)", """
select official_source, pre_cliff, count(*) matched_rows,
  sum(oveg::int) official_veg, sum((oveg and sveg is null)::int) veg_missing_in_stanfood, sum((not oveg and sveg)::int) veg_only_in_stanfood,
  sum(ovgn::int) official_vegan, sum((ovgn and svgn is null)::int) vegan_missing_in_stanfood, sum((not ovgn and svgn)::int) vegan_only_in_stanfood,
  sum(ogf::int) official_gf, sum((ogf and sgf is null)::int) gf_missing_in_stanfood,
  sum(ohal::int) official_halal, sum((ohal and shal is null)::int) halal_missing_in_stanfood
from j group by all order by 1, 2""")
show(con, "Stanfood vs official allergens on the same dish in the same service (rows)", """
select official_source, pre_cliff, count(*) matched_rows, round(100*avg((oa=sa)::int),1) pct_exact,
  sum((oa<>'' and sa='')::int) official_some_stanfood_none, sum((oa='' and sa<>'')::int) official_none_stanfood_some,
  sum((oa<>'' and sa<>'' and oa<>sa)::int) both_some_but_differ
from j where oa is not null group by all order by 1, 2""")

show(con, "official_match on reference services (a complete official scrape covers that service)", """
select official_match, count(*) n_rows, round(100.0*count(*)/sum(count(*)) over (),2) pct from sf where official_reference_day group by 1 order by 2 desc""")
PCTS = """count(*) n_rows, round(100*avg((official_match='same_service')::int),1) same_service,
  round(100*avg((official_match='same_day_other_meal')::int),1) other_meal, round(100*avg((official_match='same_day_other_hall')::int),1) other_hall,
  round(100*avg((official_match='adjacent_day')::int),1) adjacent_day,
  round(100*avg((official_match in ('elsewhere_in_official','superseded_official_version'))::int),1) elsewhere,
  round(100*avg((official_match='never_in_official')::int),1) never"""
for by in ["substr(date,1,7)", "hall", "meal"]:
    show(con, f"Reference services: where Stanfood rows land, by {by} (% of rows)", f"select {by} grp, {PCTS} from sf where official_reference_day group by 1 order by 1")
show(con, "Same, leaving out 2026-10-26..2026-10-31 (the week of rotated meal labels)", f"select {PCTS} from sf where official_reference_day and date not between '2026-10-26' and '2026-10-31'")
show(con, "Reference services at date x hall grain: Stanfood row is in the official menu of that hall that day (any meal)", """
select count(*) n_rows, round(100*avg((official_match in ('same_service','same_day_other_meal'))::int),1) pct_same_hall_day from sf where official_reference_day""")

# Breakfast services whose dishes are lunch/dinner dishes. A dish is "breakfast-only" if >= 90% of its official-source
# listings (>= 5) are at Breakfast and "non-breakfast" if <= 10% are. Weekdays only (weekend brunch is filed under Lunch).
con.execute("""create temp table mealprof as select dish_key, avg((meal='Breakfast')::int) pb from a
  where source in ('neilmin','entree_today','flammingfrost','own_collector','maleeka_sql') group by 1 having count(*) >= 5""")
con.execute("""create temp table svc as
select s.date, s.hall, s.meal, count(*) n, sum((pb >= 0.9)::int) n_bf, sum((pb <= 0.1)::int) n_nonbf,
       max((s.quality_note like '%rotation%')::int) flagged_by_pipeline, any_value(service_validity) validity
from sf s left join mealprof using (dish_key) group by all""")
show(con, "Weekday Stanfood services by what their dishes look like", """
select meal, count(*) services, sum((n_nonbf > n_bf and n_nonbf >= 3)::int) look_like_lunch_dinner, sum((n_bf > n_nonbf and n_bf >= 3)::int) look_like_breakfast,
       sum(flagged_by_pipeline) flagged_by_pipeline from svc where dayofweek(cast(date as date)) between 1 and 5 group by 1 order by 1""")
show(con, "Weekday Breakfast services that look like lunch/dinner, by month", """
select substr(date,1,7) ym, count(*) breakfast_services, sum((n_nonbf > n_bf and n_nonbf >= 3)::int) look_like_lunch_dinner,
       sum(flagged_by_pipeline) flagged_by_pipeline from svc where meal='Breakfast' and dayofweek(cast(date as date)) between 1 and 5 group by 1 order by 1""")
show(con, "Same, by hall", """
select hall, count(*) breakfast_services, sum((n_nonbf > n_bf and n_nonbf >= 3)::int) look_like_lunch_dinner,
       min(case when n_nonbf > n_bf and n_nonbf >= 3 then date end) first_such, max(case when n_nonbf > n_bf and n_nonbf >= 3 then date end) last_such
from svc where meal='Breakfast' and dayofweek(cast(date as date)) between 1 and 5 group by 1 order by 1""")
show(con, "Same, by service_validity", """
select validity, count(*) breakfast_services, sum((n_nonbf > n_bf and n_nonbf >= 3)::int) look_like_lunch_dinner
from svc where meal='Breakfast' and dayofweek(cast(date as date)) between 1 and 5 group by 1 order by 1""")
show(con, "Rows kept in dishes that belong to such Breakfast services (any weekday)", """
with bad as (select date, hall from svc where meal='Breakfast' and n_nonbf > n_bf and n_nonbf >= 3)
select count(*) n_rows, count(distinct (d.date, d.hall)) hall_days from d join bad using (date, hall) where d.meal='Breakfast' and d.source='stanfood'""")
