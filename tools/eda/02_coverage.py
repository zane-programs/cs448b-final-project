"""Coverage of the unified table: rows / dates / services by source, hall, academic term; meals per
hall-day; where sources overlap and which one was kept; dishes per service over time; the schedule.

Terms are the pipeline's fixed approximations (services.term, common.term()).

    uv run tools/eda/02_coverage.py
"""
from common import connect, show

con = connect()
show(con, "By source (kept rows)", """
select source, s.priority prio, s.tier, count(*) n_rows,
       round(100.0*count(*)/sum(count(*)) over (),2) pct_rows, count(distinct date) dates, min(date) first_date,
       max(date) last_date, count(distinct hall) halls, count(distinct (date,hall,meal)) services, count(distinct dish_key) names
from menu join ref_sources s using (source) group by source, s.priority, s.tier order by prio""")
show(con, "By hall", """
select hall, count(*) n_rows, count(distinct date) dates, min(date) first_date, max(date) last_date,
       count(distinct (date,meal)) services, count(distinct dish_key) names,
       count(distinct date) filter (where source='stanfood') dates_from_stanfood,
       count(distinct date) filter (where source<>'stanfood') dates_from_official
from menu group by 1 order by hall_order(hall)""")
show(con, "By calendar year", """
select year(date) yr, count(*) n_rows, count(distinct date) dates, count(distinct hall) halls,
       count(distinct (date,hall,meal)) services from menu group by 1 order by 1""")
for what, expr in [("distinct dates", "count(distinct date)"), ("rows", "count(*)"), ("services (date x meal)", "count(distinct (date,meal))")]:
    show(con, f"Term x hall: {what}", f"pivot (select term_start, term, hall, {expr} n from menu group by all) on hall using sum(n) order by term_start")
for what, expr in [("distinct dates", "count(distinct date)"), ("rows", "count(*)")]:
    show(con, f"Term x source: {what}", f"pivot (select term_start, term, source, {expr} n from menu group by all) on source using sum(n) order by term_start")
show(con, "Month x source: services, dishes per service, placeholders per service", """
select strftime(date, '%Y-%m') ym, source, count(*) services, round(avg(n_offerings),1) mean_dishes, median(n_offerings) median_dishes,
       max(n_offerings) max_dishes, round(avg(n_placeholders),2) mean_placeholders from services group by all order by 1, 2""")
show(con, "Meals present per hall-day (B/L/D letters)", """
with hd as (select date, hall, string_agg(distinct substr(meal,1,1), '' order by substr(meal,1,1)) meals from services group by all)
select hall, meals, count(*) hall_days from hd group by hall, meals order by hall_order(hall), hall_days desc""")
show(con, "Sources per service (source_coverage, every outcome)", """
with s as (select date, hall, meal, count(*) k from source_coverage group by all) select k n_sources, count(*) services from s group by 1 order by 1""")
show(con, "Which source was kept, by the set of sources that list the service (forecasts and excluded rows left out)", """
with s as (select date, hall, meal, string_agg(source, '+' order by source) available, max(case when outcome='selected' then source end) kept
           from source_coverage where outcome in ('selected', 'lower_priority') group by all)
select kept, available, count(*) services, min(date) first_date, max(date) last_date from s group by all order by services desc""")
show(con, "Stanfood services that lost to an official source", """
select c2.source winner, count(*) services, sum(c1.n_rows) stanfood_rows_dropped, sum(c2.n_rows) winner_rows_kept,
       min(c1.date) first_date, max(c1.date) last_date
from source_coverage c1 join source_coverage c2 using (date, hall, meal)
where c1.source='stanfood' and c1.outcome='lower_priority' and c2.outcome='selected' group by 1 order by 2 desc""")
show(con, "Forecast and excluded listings (source_coverage)", """
select source, outcome, defect_id, count(*) services, sum(n_rows) n_rows, min(date) first_date, max(date) last_date
from source_coverage where outcome in ('forecast', 'excluded_defect') group by all order by 1, 2""")
show(con, "schedule_status", """
select schedule_status, schedule_period, count(*) n_rows, round(100.0*count(*)/sum(count(*)) over (),2) pct_rows,
       count(distinct (date,hall,meal)) services from menu group by all order by 1, 2""")
show(con, "schedule_status other than scheduled, by hall", """
select hall, schedule_status, schedule_period, count(*) services, sum(n_offerings) n_rows, min(date) first_date, max(date) last_date
from services where schedule_status <> 'scheduled' group by hall, schedule_status, schedule_period order by hall_order(hall), 2, 3""")
show(con, "Calendar: days in span, days with any data", """
select date_diff('day', min(date), max(date)) + 1 span_days, count(distinct date) dates_with_data from services""")
