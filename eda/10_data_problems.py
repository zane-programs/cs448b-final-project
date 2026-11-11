# /// script
# requires-python = ">=3.10"
# dependencies = ["duckdb", "pandas", "pyarrow"]
# ///
"""Reproducible queries for the data problems listed in docs/research/03-eda.md section 8
(problems the data directory's README does not already describe). P-numbers match the report.
P2 (stale forecast rows) is in 11_collector_archive.py; P3-P5 detail is in 04_stanfood.py.

    uv run eda/10_data_problems.py [DATA_DIR]
"""
from common import connect, show

con = connect()
con.execute("create temp view sf as select * from a where source='stanfood'")
con.execute("create temp table fc as select food_id, min(date) first_seen, any_value(diet_flags) flags from sf group by 1")

show(con, "P1. Headline counts (the root README's TL;DR says 218,162 rows / 1,526 dates / last date 2026-11-07)",
     "select count(*) n_rows, count(distinct date) dates, max(date) last_date, count(distinct (date,hall,meal)) services, count(distinct dish_key) names from d")

show(con, "P3. Stanfood diet tags by foodId cohort: official vegetarian/vegan tags that Stanfood lacks, same dish same service (NeilMin overlap)", """
select (fc.first_seen < '2025-01-25') food_id_first_seen_before_2025_01_25, count(*) matched_rows,
       sum(o.is_vegetarian::int) official_vegetarian, sum((o.is_vegetarian and s.is_vegetarian is null)::int) missing_in_stanfood,
       round(100.0*sum((o.is_vegetarian and s.is_vegetarian is null)::int)/sum(o.is_vegetarian::int),1) pct_missing,
       sum(o.is_vegan::int) official_vegan, sum((o.is_vegan and s.is_vegan is null)::int) vegan_missing_in_stanfood
from a o join sf s using (date, hall, meal, dish_key) join fc on fc.food_id = s.food_id where o.source='neilmin' group by 1 order by 1""")
show(con, "P3b. Consequence in the kept table: % of rows with a True vegetarian tag, by term (Stanfood rows only)", """
select term(date) term, count(*) n_rows, round(100*avg(coalesce(is_vegetarian,false)::int),1) pct_vegetarian_true,
       round(100*avg(coalesce(is_vegan,false)::int),1) pct_vegan_true from d where source='stanfood' group by 1 order by 1""")

show(con, "P4. Stanfood attributes are one snapshot per foodId: foodIds whose tags / allergens / photo differ between dates",
     """select count(*) food_ids, sum((nf>1)::int) with_more_than_one_tagset, sum((na>1)::int) with_more_than_one_allergen_set, sum((np>1)::int) with_more_than_one_photo
        from (select food_id, count(distinct diet_flags) nf, count(distinct allergens) na, count(distinct photo_url) np from sf group by 1)""")

con.execute("""create temp table mealprof as select dish_key, avg((meal='Breakfast')::int) pb from a
  where source in ('neilmin','entree_today','flammingfrost','own_collector','maleeka_sql') group by 1 having count(*) >= 5""")
show(con, "P5. Stanfood weekday Breakfast services made of lunch/dinner dishes, by half-year (0 before 2025-04)", """
with svc as (select s.date, s.hall, sum((pb >= 0.9)::int) n_bf, sum((pb <= 0.1)::int) n_nonbf, max((s.quality_note like '%rotation%')::int) flagged
             from sf s left join mealprof using (dish_key) where s.meal='Breakfast' and dayofweek(cast(s.date as date)) between 1 and 5 group by all)
select substr(date,1,4) || case when substr(date,6,2) <= '06' then '-H1' else '-H2' end half, count(*) breakfast_services,
       sum((n_nonbf > n_bf and n_nonbf >= 3)::int) look_like_lunch_dinner, sum(flagged) flagged_by_pipeline, min(case when n_nonbf > n_bf and n_nonbf >= 3 then date end) first_such
from svc group by 1 order by 1""")

show(con, "P6. Listing-convention breaks: % of Lunch+Dinner services (halls except EVGR) that list each generic item, by term", """
with s as (select term(date) term, date, hall, meal,
    max((dish_key='panini station')::int) panini_station, max((dish_key='penne pasta (gluten-free)')::int) gf_penne,
    max((dish_key='composed salad')::int) composed_salad, max((dish_key='soup of the day')::int) soup_of_the_day,
    max((dish_key='seasonal vegetable board')::int) vegetable_board, max((dish_key='grilled chicken')::int) grilled_chicken,
    max((dish_key='craveable grains')::int) craveable_grains, count(*) n
  from d where meal in ('Lunch','Dinner') and hall <> 'EVGR' group by all)
select term, count(*) services, round(avg(n),1) dishes_per_service, round(100*avg(panini_station)) panini_station, round(100*avg(gf_penne)) gf_penne,
       round(100*avg(composed_salad)) composed_salad, round(100*avg(soup_of_the_day)) soup_of_the_day, round(100*avg(vegetable_board)) vegetable_board,
       round(100*avg(grilled_chicken)) grilled_chicken, round(100*avg(craveable_grains)) craveable_grains
from s group by 1 order by 1""")
show(con, "P6b. First date each of those items is listed on >= 20 services in one week", """
with w as (select dish_key, date_trunc('week', cast(date as date)) wk, count(*) n from d
           where dish_key in ('panini station','composed salad','soup of the day','seasonal vegetable board','grilled chicken','grilled vegan option','handmade pizza','craveable grains','flavor forward legumes','grilled vegan/vegetarian')
           group by all)
select dish_key, min(wk) first_week_with_20_listings from w where n >= 20 group by 1 order by 2""")

show(con, "P7. placeholder_like does not cover generic station items: the names with >= 1,000 rows", """
select dish_key, count(*) n_rows, bool_or(placeholder_like) placeholder_like, mode(inferred_vegetarian) inferred_vegetarian from d group by 1 having count(*) >= 1000 order by 2 desc""")
show(con, "P7b. Share of all rows / of the classifier's not-vegetarian rows taken by those names", """
with hf as (select dish_key from d group by 1 having count(*) >= 1000)
select count(*) filter (where dish_key in (select * from hf)) hf_rows, count(*) n_rows,
       round(100.0*count(*) filter (where dish_key in (select * from hf))/count(*),1) pct_rows,
       count(*) filter (where inferred_vegetarian='no' and dish_key in ('performance bar','panini station','grilled chicken')) notveg_rows_from_3_names,
       count(*) filter (where inferred_vegetarian='no') notveg_rows from d""")

show(con, "P8. EVGR by month (rows, services, dishes per service)", """
select substr(date,1,7) ym, count(distinct date) dates, count(distinct (date,meal)) services, count(*) n_rows,
       round(1.0*count(*)/count(distinct (date,meal)),1) dishes_per_service from d where hall='EVGR' group by 1 order by 1""")
show(con, "P8b. EVGR rows after 2025-06-22", """
select date, meal, count(*) n, any_value(service_validity) validity, string_agg(dish, ' | ') dishes from d where hall='EVGR' and date > '2025-06-22' group by all order by 1, 2""")

show(con, "P9. One-dish services", """
with s as (select date, hall, meal, source, count(*) n, any_value(dish) dish from d group by all)
select hall, source, count(*) one_dish_services, min(date) first_date, max(date) last_date, mode(dish) most_common_dish from s where n = 1 group by all order by 3 desc""")

show(con, "P10. Same dish under several names (suffix annotations): rows with '*NOT HALAL*' or a '(Hall)' suffix", """
select count(distinct dish_key) filter (where dish_key like '%not halal%') names_not_halal, count(*) filter (where dish_key like '%not halal%') rows_not_halal,
       min(date) filter (where dish_key like '%not halal%') first_date, max(date) filter (where dish_key like '%not halal%') last_date,
       count(distinct dish_key) filter (where dish_key like '%(branner)%') names_branner_suffix, count(*) filter (where dish_key like '%(branner)%') rows_branner_suffix from d""")

show(con, "P11. Non-allergen codes inside `allergens`", """
select source, date, hall, dish, allergens from d where regexp_matches(allergens, '(^|;)(GF|VGN|V|EGO|DF)(;|$)') order by date""")

show(con, "P12. dish_order is not a within-service position in every source", """
select source, min(dish_order) min_order, max(dish_order) max_order from d group by 1 order by 1""")
show(con, "P12b. meal_raw never holds 'Brunch' (weekend brunch cannot be recovered from it); snapshot_time formats", """
select 'meal_raw' col, meal_raw val, count(*) n_rows from d group by all
union all select 'snapshot_time by source', source || ': ' || coalesce(min(snapshot_time), 'NULL'), count(*) from d group by source order by 1, 3 desc""")

show(con, "P13. Photos: distinct URLs, and share of Stanfood rows with one by year (host is Stanfood's own storage)", """
select substr(date,1,4) yr, count(*) stanfood_rows, round(100*avg((photo_url is not null)::int),1) pct_with_photo,
       count(distinct photo_url) distinct_urls from d where source='stanfood' group by 1 order by 1""")

show(con, "P14. Halls contributing rows in each summer term (the 'all halls' aggregate changes composition)", """
select term(date) term, string_agg(distinct hall, ', ' order by hall) halls_with_30_plus_dates from (
  select date, hall, count(distinct date) over (partition by hall, term(date)) nd from d where term(date) like '%Sum') where nd >= 30 group by 1 order by 1""")
