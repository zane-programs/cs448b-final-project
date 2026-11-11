# /// script
# requires-python = ">=3.10"
# dependencies = ["duckdb", "pandas", "pyarrow"]
# ///
"""Data dictionary of data/unified/dishes.parquet as it actually is: type, null rate, empty-string
rate, cardinality and the five most common values of every column; plus the other files in
data/unified/ with their sizes and row counts.

    uv run eda/01_data_dictionary.py [DATA_DIR]
"""
from common import connect, data_dir, show

con = connect()
n = con.execute("select count(*) from d").fetchone()[0]
print(f"dishes.parquet: {n:,} rows")
print(f"{'column':28s} {'type':8s} {'null%':>7s} {'empty%':>7s} {'distinct':>8s}  top values (value x rows)")
for name, typ in con.execute("select column_name, column_type from (describe d)").fetchall():
    nulls, empties, card = con.execute(
        f"""select count(*) filter (where "{name}" is null), count(*) filter (where cast("{name}" as varchar) = ''),
                   count(distinct "{name}") from d""").fetchone()
    top = con.execute(f"""select cast("{name}" as varchar) v, count(*) k from d where "{name}" is not null
                          group by 1 order by k desc, v limit 5""").fetchall()
    tops = "; ".join(f"{(v[:40] + '…') if len(v) > 40 else v!r} x{k:,}" for v, k in top)
    print(f"{name:28s} {typ:8s} {100 * nulls / n:7.2f} {100 * empties / n:7.2f} {card:8,d}  {tops}")

show(con, "Headline counts (rows / dates / halls / services / hall-days / names)", """
select count(*) n_rows, count(distinct date) dates, min(date) first_date, max(date) last_date, count(distinct hall) halls,
       count(distinct (date,hall,meal)) services, count(distinct (date,hall)) hall_days,
       count(distinct dish) dish_strings, count(distinct dish_key) dish_keys, count(distinct recipe_id) recipe_ids,
       count(distinct food_id) stanfood_food_ids from d""")
show(con, "Uniqueness of (date, hall, meal, dish_key)", "select count(*) n_rows, count(distinct (date,hall,meal,dish_key)) distinct_keys from d")
show(con, "all_source_rows.parquet by source (pre-dedupe)", """
select source, count(*) n_rows, count(distinct date) dates, min(date) first_date, max(date) last_date from a group by 1 order by 1""")
show(con, "coverage.csv", "select count(*) n_rows, count(distinct (date,hall,meal)) services, sum(selected::int) selected_rows from cov")

print("\n## Files in data/unified/")
u = data_dir() / "data" / "unified"
for p in sorted(u.rglob("*")):
    if p.is_file():
        print(f"{str(p.relative_to(u)):55s} {p.stat().st_size / 1024:10,.0f} KB")
