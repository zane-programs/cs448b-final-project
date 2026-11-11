"""The forward-collected archive (data/menus/*.json in the data directory) as the pipeline reads it.

The parsing this script used to do is now the collector adapter (tools/pipeline/ingest/collector.py),
which writes one row per hall x slot x date to `collector_slots` and the dishes to `source_rows`.
These queries show which menu dates were captured on the day and which only as forecasts
(forecasts are left out of the unified table: defect forecast_capture), the slot statuses, and
menus that vanished between two captures.

    uv run tools/eda/11_collector_archive.py
"""
from common import connect, show

con = connect()
show(con, "Per menu date: slots with a menu, dishes, latest capture, and whether that capture was on the day", """
select date, count(*) filter (where status = 'ok') ok_slots, count(*) filter (where status <> 'ok') other_slots,
       sum(n_items) items, max(latest_capture) latest_capture, count(*) filter (where n_distinct_versions > 1) slots_revised,
       case when bool_or(is_forecast) filter (where status = 'ok') then 'FORECAST only' else 'same-day capture' end kind
from collector_slots group by date order by date""")
show(con, "Slot statuses", "select slot, status, count(*) slots, sum(n_items) items from collector_slots group by all order by 1, 2")
show(con, "Slots whose latest capture is empty although an earlier one listed a menu", """
select date, hall, slot, status, n_captures, first_capture, latest_capture from collector_slots where had_menu_earlier order by all""")
show(con, "What happened to the collector's services in the unified table (source_coverage)", """
select outcome, count(*) services, sum(n_rows) n_rows, min(date) first_date, max(date) last_date
from source_coverage where source = 'collector' group by 1 order by 1""")
