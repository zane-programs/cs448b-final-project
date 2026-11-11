# /// script
# requires-python = ">=3.10"
# dependencies = ["duckdb", "pandas", "pyarrow"]
# ///
"""Coverage of the unified table: rows / dates / services by source, hall, academic term; meals per
hall-day; where sources overlap and which one the dedupe kept; dishes per service over time.

Terms follow the pipeline's own boundaries (see common.TERM_SQL).

    uv run eda/02_coverage.py [DATA_DIR]
"""
from common import connect, show

con = connect()
show(con, "By source (kept rows)", """
select source, source_priority prio, source_detail detail, count(*) n_rows,
       round(100.0*count(*)/sum(count(*)) over (),2) pct_rows, count(distinct date) dates, min(date) first_date,
       max(date) last_date, count(distinct hall) halls, count(distinct (date,hall,meal)) services, count(distinct dish_key) names
from d group by all order by prio""")
show(con, "By hall", """
select hall, count(*) n_rows, count(distinct date) dates, min(date) first_date, max(date) last_date,
       count(distinct (date,meal)) services, count(distinct dish_key) names,
       count(distinct date) filter (where source='stanfood') dates_from_stanfood,
       count(distinct date) filter (where source<>'stanfood') dates_from_official
from d group by 1 order by 1""")
show(con, "By calendar year", """
select substr(date,1,4) yr, count(*) n_rows, count(distinct date) dates, count(distinct hall) halls,
       count(distinct (date,hall,meal)) services from d group by 1 order by 1""")
for what, expr in [("distinct dates", "count(distinct date)"), ("rows", "count(*)"), ("services (date x meal)", "count(distinct (date,meal))")]:
    show(con, f"Term x hall: {what}", f"pivot (select term(date) term, hall, {expr} n from d group by all) on hall using sum(n) order by term")
for what, expr in [("distinct dates", "count(distinct date)"), ("rows", "count(*)")]:
    show(con, f"Term x source: {what}", f"pivot (select term(date) term, source, {expr} n from d group by all) on source using sum(n) order by term")
show(con, "Month x source: services, dishes per service, placeholders per service", """
with s as (select date, hall, meal, source, count(*) n, sum(placeholder_like::int) ph from d group by all)
select substr(date,1,7) ym, source, count(*) services, round(avg(n),1) mean_dishes, median(n) median_dishes, max(n) max_dishes,
       round(avg(ph),2) mean_placeholders from s group by all order by 1, 2""")
show(con, "Meals present per hall-day (B/L/D letters)", """
with hd as (select date, hall, string_agg(distinct substr(meal,1,1), '' order by substr(meal,1,1)) meals from d group by all)
select hall, meals, count(*) hall_days from hd group by all order by hall, hall_days desc""")
show(con, "Sources per service (coverage.csv)", """
with s as (select date, hall, meal, count(*) k from cov group by all) select k n_sources, count(*) services from s group by 1 order by 1""")
show(con, "Which source was kept, by the set of sources available", """
with s as (select date, hall, meal, string_agg(source, '+' order by source) available, max(case when selected then source end) kept
           from cov group by all)
select kept, available, count(*) services, min(date) first_date, max(date) last_date from s group by all order by services desc""")
show(con, "Stanfood services that lost to an official source", """
select c2.source winner, count(*) services, sum(c1.n_dishes) stanfood_rows_dropped, sum(c2.n_dishes) winner_rows_kept,
       min(c1.date) first_date, max(c1.date) last_date
from cov c1 join cov c2 using (date, hall, meal) where c1.source='stanfood' and not c1.selected and c2.selected group by 1 order by 2 desc""")
show(con, "service_validity", """
select service_validity, count(*) n_rows, round(100.0*count(*)/sum(count(*)) over (),2) pct_rows,
       count(distinct (date,hall,meal)) services from d group by 1 order by 2 desc""")
show(con, "service_validity other than ok, by hall", """
select hall, service_validity, count(distinct (date,meal)) services, count(*) n_rows, min(date) first_date, max(date) last_date
from d where service_validity <> 'ok' group by all order by 1, 2""")
show(con, "Calendar: days in span, days with any data, per-hall gap days (from gaps_by_hall.csv semantics)", """
select date_diff('day', cast(min(date) as date), cast(max(date) as date)) + 1 span_days, count(distinct date) dates_with_data from d""")
