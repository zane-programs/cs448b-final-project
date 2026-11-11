# /// script
# requires-python = ">=3.10"
# dependencies = ["duckdb", "pandas", "pyarrow", "brotli"]
# ///
"""How big is the data at a few granularities, as a browser would download it?

Everything is serialised into a temporary directory (deleted on exit) and only sizes are printed.
"gz" = gzip -9, "br" = brotli (q11 for payloads under 8 MB raw, q9 above, to keep the run to about a minute);
these are what a static host typically serves for JSON/CSV.

    uv run eda/08_web_sizes.py [DATA_DIR]
"""
import gzip
import io
import json
import struct
import tempfile
from pathlib import Path

import brotli
import pyarrow as pa
import pyarrow.feather as feather
import pyarrow.parquet as pq

from common import connect, data_dir

con = connect()
U = data_dir() / "data" / "unified"


def kb(n: int) -> str:
    return f"{n / 1024:,.0f} KB" if n < 10 * 1024 * 1024 else f"{n / 1024 / 1024:,.1f} MB"


def report(label: str, raw: bytes, compress: bool = True) -> None:
    s = f"{label:<64s} raw {kb(len(raw)):>10s}"
    if compress:
        s += f"   gz {kb(len(gzip.compress(raw, 9))):>9s}   br {kb(len(brotli.compress(raw, quality=11 if len(raw) < 8 << 20 else 9))):>9s}"
    print(s)


def parquet_bytes(tbl: pa.Table, **kw) -> bytes:
    buf = io.BytesIO(); pq.write_table(tbl, buf, **kw); return buf.getvalue()


def arrow_bytes(tbl: pa.Table, compression=None) -> bytes:
    buf = io.BytesIO(); feather.write_feather(tbl, buf, compression=compression or "uncompressed"); return buf.getvalue()


print("# Files as they exist on disk")
for f in ["dishes.parquet", "dishes.csv", "all_source_rows.parquet", "coverage.csv"]:
    print(f"{f:<64s} {kb((U / f).stat().st_size):>10s}")

print("\n# A. Full row-level table, all 59 columns (218k rows)")
full = con.sql("select * from d").to_arrow_table()
report("parquet zstd(19)", parquet_bytes(full, compression="zstd", compression_level=19), compress=False)
report("arrow IPC uncompressed", arrow_bytes(full), compress=False)
report("arrow IPC zstd", arrow_bytes(full, "zstd"), compress=False)

print("\n# B. Slim row-level table: date, hall, meal, dish, source, tags, allergens, validity (no free text)")
slim_sql = """select date, hall, meal, dish, source, is_vegetarian, is_vegan, is_gluten_free, is_halal, allergens,
  inferred_vegetarian, inferred_vegan, vegetarian_basis, service_validity, placeholder_like, provisional from d order by date, hall, meal, dish_order"""
slim = con.sql(slim_sql).to_arrow_table()
report("parquet zstd(19)", parquet_bytes(slim, compression="zstd", compression_level=19), compress=False)
pdf = slim.to_pandas()
STR_COLS = ["date", "hall", "meal", "dish", "source", "allergens", "inferred_vegetarian", "inferred_vegan", "vegetarian_basis", "service_validity"]
dict_tbl = pa.Table.from_pandas(pdf.astype({c: "category" for c in STR_COLS}), preserve_index=False)
report("arrow IPC zstd (dictionary-encoded strings)", arrow_bytes(dict_tbl, "zstd"), compress=False)
report("arrow IPC uncompressed (dictionary-encoded strings)", arrow_bytes(dict_tbl), compress=False)
report("CSV", pdf.to_csv(index=False).encode())
report("JSON array of objects", pdf.to_json(orient="records").encode())
report("JSON array of arrays (column names once)", json.dumps({"columns": list(pdf.columns), "rows": json.loads(pdf.to_json(orient="values"))}, separators=(",", ":")).encode())

print("\n# C. Dish dictionary + occurrence encoding")
dishes = con.execute("""
select dish_key, any_value(dish) name, count(*) n, min(date) first_seen, max(date) last_seen,
  mode(allergens) allergens, bool_or(coalesce(is_vegetarian,false)) veg, bool_or(coalesce(is_vegan,false)) vegan,
  bool_or(coalesce(is_gluten_free,false)) gf, mode(inferred_vegetarian) inferred_vegetarian, bool_or(placeholder_like) placeholder
from d group by 1 order by n desc""").df()
dishes["id"] = range(len(dishes))
report(f"dish dictionary JSON ({len(dishes):,} names, 10 attributes)", dishes.drop(columns=["dish_key"]).to_json(orient="records").encode())
ing = con.execute("select dish_key, mode(ingredients) ingredients from a where ingredients is not null group by 1").df()
report(f"  + one ingredient string per name, where any exists ({len(ing):,} names)", ing.to_json(orient="records").encode())
photos = con.execute("select dish_key, any_value(photo_url) u from d where photo_url is not null group by 1").df()
report(f"  + photo URL per name ({len(photos):,} names; URLs only, images not counted)", photos.to_json(orient="records").encode())

idmap = dict(zip(dishes.dish_key, dishes.id))
occ = con.execute("select date, hall, meal, dish_key from d order by date, hall, meal, dish_order").df()
occ["id"] = occ.dish_key.map(idmap)
services = occ.groupby(["date", "hall", "meal"], sort=True).id.apply(list).reset_index()
halls = sorted(occ.hall.unique()); meals = ["Breakfast", "Lunch", "Dinner"]
nested = {}
for r in services.itertuples(index=False):
    nested.setdefault(r.date, {}).setdefault(str(halls.index(r.hall)), {})[r.meal[0]] = r.id
report(f"occurrences JSON {{date:{{hall:{{meal:[dish ids]}}}}}} ({len(services):,} services)", json.dumps(nested, separators=(",", ":")).encode())
# binary: per row uint16 day index, uint8 hall*3+meal, uint16 dish id  (5 bytes/row)
dates = sorted(occ.date.unique()); di = {d: i for i, d in enumerate(dates)}
b = b"".join(struct.pack("<HBH", di[d], halls.index(h) * 3 + meals.index(m), i) for d, h, m, i in zip(occ.date, occ.hall, occ.meal, occ.id))
report("occurrences binary, 5 bytes/row (uint16 day, uint8 hall*3+meal, uint16 dish)", b)
report("occurrences parquet zstd (date, hall, meal, dish id)", parquet_bytes(pa.Table.from_pandas(occ[["date", "hall", "meal", "id"]]), compression="zstd", compression_level=19), compress=False)

print("\n# D. Typical pre-aggregations (JSON)")
for label, sql in [
    ("month x hall x meal: rows, services, tag counts", "select substr(date,1,7) ym, hall, meal, count(*) n, count(distinct date) n_days, sum(coalesce(is_vegan,false)::int) vegan, sum(coalesce(is_vegetarian,false)::int) veg, sum((inferred_vegetarian='no')::int) not_veg, sum((inferred_vegetarian='unknown')::int) unk from d group by all"),
    ("date x hall x meal (one row per service): counts", "select date, hall, meal, any_value(source) source, any_value(service_validity) validity, count(*) n, sum((inferred_vegetarian='no')::int) not_veg, sum((inferred_vegetarian='unknown')::int) unk from d group by all"),
    ("dish x hall x term: rows", "select dish_key, hall, term(date) term, count(*) n from d group by all"),
    ("dish x month: rows (all halls)", "select dish_key, substr(date,1,7) ym, count(*) n from d group by all"),
]:
    df = con.execute(sql).df()
    report(f"{label} [{len(df):,} cells]", df.to_json(orient="values").encode())

with tempfile.TemporaryDirectory() as tmp:  # sanity: parquet written to disk matches the in-memory size
    p = Path(tmp) / "slim.parquet"; pq.write_table(slim, p, compression="zstd", compression_level=19)
    print(f"\n(check) slim parquet on disk in a temp dir: {kb(p.stat().st_size)}; temp dir removed on exit")
