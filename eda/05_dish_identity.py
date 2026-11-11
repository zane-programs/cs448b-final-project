# /// script
# requires-python = ">=3.10"
# dependencies = ["duckdb", "pandas", "pyarrow"]
# ///
"""How "a dish" is identified, how reliable that is, and how big an annotation job would be.

  * dish_key (pipeline: NFKC, quotes unified, lower-case, whitespace collapsed) vs stricter normalisations
  * recipe_id <-> name mapping where recipe ids exist (official scrapes from 2026-09-15)
  * long tail: how many distinct names cover 50/80/90/95/99% of rows
  * ingredient vocabulary: distinct ingredient strings and top-level ingredient heads

    uv run eda/05_dish_identity.py [DATA_DIR]
"""
import collections
import re
import unicodedata

import pandas as pd

from common import connect, show

pd.set_option("display.width", 250); pd.set_option("display.max_rows", 300); pd.set_option("display.max_colwidth", 110)
con = connect()

show(con, "Counts of names under different scopes", """
select 'dishes (kept rows)' scope, count(distinct dish) raw_strings, count(distinct dish_key) dish_keys, count(*) n_rows from d
union all select 'dishes, not placeholder_like', count(distinct dish), count(distinct dish_key), count(*) from d where not placeholder_like
union all select 'dishes, Stanfood rows', count(distinct dish), count(distinct dish_key), count(*) from d where source='stanfood'
union all select 'dishes, official-derived rows', count(distinct dish), count(distinct dish_key), count(*) from d where source<>'stanfood'
union all select 'all_source_rows (every adapter)', count(distinct dish), count(distinct dish_key), count(*) from a""")

def tail(sql: str, label: str) -> None:
    c = con.execute(sql).df().sort_values(["n", "dish_key"], ascending=[False, True]).reset_index(drop=True)
    cum = c.n.cumsum() / c.n.sum()
    marks = {f"{int(q * 100)}%": int((cum >= q).idxmax()) + 1 for q in (0.5, 0.8, 0.9, 0.95, 0.99)}
    print(f"{label}: {len(c):,} names, {c.n.sum():,} rows; names needed to cover {marks}; "
          f"names with 1 row {int((c.n == 1).sum()):,}, <=5 rows {int((c.n <= 5).sum()):,}, >=100 rows {int((c.n >= 100).sum()):,}, >=1000 rows {int((c.n >= 1000).sum()):,}")

print("\n## Long tail (names ranked by rows)")
tail("select dish_key, count(*) n from d group by 1", "all rows")
tail("select dish_key, count(*) n from d where not placeholder_like group by 1", "not placeholder_like")
tail("select dish_key, count(*) n from d where source='stanfood' group by 1", "Stanfood rows")
tail("select dish_key, count(*) n from d where date >= '2025-09-20' group by 1", "rows from 2025-09-20")
show(con, "The 40 most frequent names", """
select dish_key, count(*) n_rows, round(100.0*count(*)/(select count(*) from d),2) pct_rows, count(distinct hall) halls,
       min(date) first_seen, max(date) last_seen, bool_or(placeholder_like) placeholder_like from d group by 1 order by 2 desc limit 40""")

# ---- stricter normalisations: how many dish_keys would merge
def n1(s):
    s = "".join(c for c in unicodedata.normalize("NFKD", s) if not unicodedata.combining(c)).replace("&", " and ")
    return re.sub(r"[^a-z0-9]+", " ", s.lower()).strip()

def n2(s):
    t = re.sub(r"\*+[^*]*\*+", " ", s)
    t = re.sub(r"\((branner|ricker|evgr|stern|wilbur|flomo|lakeside|casper|afdc|arrillaga|not halal)[^)]*\)", " ", t, flags=re.I)
    t = re.sub(r"\b(not halal|non halal|halal)\b", " ", n1(t))
    return re.sub(r"\s+", " ", t).strip() or n1(s)

def n3(s):
    w = [re.sub(r"(es|s)$", "", x) if len(x) > 3 else x for x in n2(s).split()]
    return " ".join(sorted(x for x in w if x not in ("and", "with", "the", "of", "a", "in", "on")))

names = con.execute("select dish_key, any_value(dish) dish, count(*) n from d group by 1").df()
print("\n## Stricter name normalisation: dish_keys that would merge")
for label, f in [("accents, punctuation, & = and", n1), ("+ drop *NOT HALAL*, (Branner)-style suffixes, 'halal'", n2),
                 ("+ crude plural stripping, stop words, word order (upper bound, over-merges)", n3)]:
    names["g"] = names.dish_key.map(f)
    g = names.groupby("g").agg(k=("dish_key", "count"), n=("n", "sum"), examples=("dish", lambda x: " | ".join(x)))
    m = g[g.k > 1]
    print(f"{label}: {len(g):,} groups; {len(m)} groups absorb {int(m.k.sum())} dish_keys; rows in those groups {int(m.n.sum()):,} ({100 * m.n.sum() / names.n.sum():.1f}%)")
    if f is n2:
        print(m.sort_values("n", ascending=False).head(15).to_string())
show(con, "Annotation suffixes inside names", """
select count(distinct dish_key) filter (where dish_key like '%not halal%') names_not_halal, count(*) filter (where dish_key like '%not halal%') rows_not_halal,
       count(distinct dish_key) filter (where regexp_matches(dish_key, '\\((branner|ricker|evgr|stern|wilbur|flomo|lakeside|casper)')) names_hall_suffix,
       count(*) filter (where regexp_matches(dish_key, '\\((branner|ricker|evgr|stern|wilbur|flomo|lakeside|casper)')) rows_hall_suffix from d""")

# ---- recipe ids
show(con, "recipe_id coverage", """
select count(*) filter (where recipe_id is not null) rows_with_recipe_id, count(*) n_rows, count(distinct recipe_id) recipe_ids,
       count(distinct dish_key) filter (where recipe_id is not null) names_with_recipe_id, min(date) filter (where recipe_id is not null) first_date from d""")
show(con, "Names per recipe_id / recipe_ids per name (all adapter rows that have a recipe_id)", """
select 'names per recipe_id' what, k, count(*) n from (select recipe_id, count(distinct dish_key) k from a where recipe_id is not null group by 1) group by all
union all select 'recipe_ids per name', k, count(*) from (select dish_key, count(distinct recipe_id) k from a where recipe_id is not null group by 1) group by all order by 1, 2""")
show(con, "recipe_ids used for more than one name", """
select recipe_id, count(distinct dish_key) names, count(*) n_rows, string_agg(distinct dish, ' | ') dishes from a where recipe_id is not null
group by 1 having count(distinct dish_key) > 1 order by 2 desc, 3 desc""")
show(con, "Names with more than one recipe_id (top 15 by rows)", """
select dish_key, count(distinct recipe_id) recipe_ids, count(*) n_rows, string_agg(distinct recipe_id, ' | ') ids from a where recipe_id is not null
group by 1 having count(distinct recipe_id) > 1 order by 3 desc limit 15""")
show(con, "Stanfood: names per foodId and foodIds per name", """
select 'names per food_id' what, k, count(*) n from (select food_id, count(distinct dish_key) k from a where source='stanfood' group by 1) group by all
union all select 'food_ids per name', k, count(*) from (select dish_key, count(distinct food_id) k from a where source='stanfood' group by 1) group by all order by 1, 2""")

# ---- ingredient vocabulary
show(con, "Ingredient strings", """
with w as (select distinct dish_key from a where ingredients is not null)
select count(distinct ingredients) distinct_ingredient_strings, count(*) filter (where ingredients is not null) rows_with_own_ingredients,
       count(distinct dish_key) filter (where dish_key in (select * from w)) names_with_an_ingredient_string_in_any_source,
       count(distinct dish_key) names, count(*) filter (where dish_key in (select * from w)) rows_whose_name_has_one, count(*) n_rows from d""")

def split_top(s):
    out, depth, cur = [], 0, []
    for ch in s:
        if ch in "([{": depth += 1
        elif ch in ")]}": depth = max(0, depth - 1)
        if ch in ",;" and depth == 0: out.append("".join(cur)); cur = []
        else: cur.append(ch)
    out.append("".join(cur)); return out

cnt = collections.Counter()
for s, n in con.execute("select ingredients, count(*) from d where ingredients is not null group by 1").fetchall():
    for it in split_top(s):
        head = re.sub(r"\s+", " ", re.sub(r"[^a-z0-9 &'-]+", " ", re.sub(r"\(.*", "", it).lower())).strip()
        if head: cnt[head] += n
tot, cum, marks = sum(cnt.values()), 0, {}
for i, (_, v) in enumerate(cnt.most_common(), 1):
    cum += v
    for q in (0.5, 0.8, 0.95, 0.99):
        if q not in marks and cum >= q * tot: marks[q] = i
print(f"\n## Top-level ingredient heads (text before any parenthesis, lower-cased, not singularised): {len(cnt):,} distinct, "
      f"{tot:,} occurrences; heads covering 50/80/95/99%: {marks}; seen once: {sum(1 for v in cnt.values() if v == 1):,}")
print("most common:", cnt.most_common(20))
