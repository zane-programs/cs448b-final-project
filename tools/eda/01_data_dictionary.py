"""Data dictionary of the `menu` view as it actually is: type, null rate, empty rate, cardinality
and the five most common values of every column; headline counts; and the files the build wrote.

    uv run tools/eda/01_data_dictionary.py
"""
from common import build_dir, connect, show

con = connect()
n = con.execute("select count(*) from menu").fetchone()[0]
print(f"menu: {n:,} rows (offerings)")
print(f"{'column':28s} {'type':10s} {'null%':>7s} {'empty%':>7s} {'distinct':>8s}  top values (value x rows)")
for name, typ in con.execute("select column_name, column_type from (describe menu)").fetchall():
    nulls, empties, card = con.execute(
        f"""select count(*) filter (where "{name}" is null), count(*) filter (where cast("{name}" as varchar) in ('', '[]')),
                   count(distinct "{name}") from menu""").fetchone()
    top = con.execute(f"""select cast("{name}" as varchar) v, count(*) k from menu where "{name}" is not null
                          group by 1 order by k desc, v limit 5""").fetchall()
    tops = "; ".join(f"{(v[:40] + '…') if len(v) > 40 else v!r} x{k:,}" for v, k in top)
    print(f"{name:28s} {typ:10s} {100 * nulls / n:7.2f} {100 * empties / n:7.2f} {card:8,d}  {tops}")

show(con, "Headline counts (rows / dates / halls / services / hall-days / names)", """
select count(*) n_rows, count(distinct date) dates, min(date) first_date, max(date) last_date, count(distinct hall) halls,
       count(distinct (date,hall,meal)) services, count(distinct (date,hall)) hall_days,
       count(distinct dish_name) dish_strings, count(distinct dish_key) dish_keys, count(distinct recipe_code) recipe_codes,
       (select count(distinct stanfood_food_id) from source_rows where source = 'stanfood') stanfood_food_ids from menu""")
show(con, "Uniqueness of (date, hall, meal, dish_key)", "select count(*) n_rows, count(distinct (date,hall,meal,dish_key)) distinct_keys from menu")
show(con, "source_rows by source (every row every source lists, before one source is chosen per service)", """
select source, count(*) n_rows, count(distinct date) dates, min(date) first_date, max(date) last_date from source_rows group by 1 order by 1""")
show(con, "source_coverage: what happened to each source's listing of each service", """
select outcome, count(*) n_service_sources, sum(n_rows) n_rows from source_coverage group by 1 order by 1""")

print(f"\n## Files in {build_dir()}")
for p in sorted(build_dir().rglob("*")):
    if p.is_file():
        print(f"{str(p.relative_to(build_dir())):55s} {p.stat().st_size / 1024:10,.0f} KB")
