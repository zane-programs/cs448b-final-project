"""How "a dish" is identified, how reliable that is, and how big an annotation job would be.

  * dish_key (pipeline: NFKC, quotes unified, lower-case, whitespace collapsed) vs looser keys;
    the second is the pipeline's dish_base_key (common.dish_base_key)
  * recipe_code <-> name mapping where recipe codes exist (official scrapes from 2026-09-15)
  * long tail: how many distinct names cover 50/80/90/95/99% of rows
  * ingredient vocabulary: distinct ingredient strings and top-level ingredient heads

    uv run tools/eda/05_dish_identity.py
"""
import collections
import re
import unicodedata

import pandas as pd

from common import connect, show
from pipeline.common import dish_base_key

pd.set_option("display.width", 250); pd.set_option("display.max_rows", 300); pd.set_option("display.max_colwidth", 110)
con = connect()

show(con, "Counts of names under different scopes", """
select 'menu (kept rows)' scope, count(distinct dish_name) raw_strings, count(distinct dish_key) dish_keys, count(*) n_rows from menu
union all select 'menu, not is_placeholder', count(distinct dish_name), count(distinct dish_key), count(*) from menu where not is_placeholder
union all select 'menu, not is_placeholder and not is_always_on', count(distinct dish_name), count(distinct dish_key), count(*) from menu where not is_placeholder and not is_always_on
union all select 'menu, Stanfood rows', count(distinct dish_name), count(distinct dish_key), count(*) from menu where source='stanfood'
union all select 'menu, official-derived rows', count(distinct dish_name), count(distinct dish_key), count(*) from menu where source<>'stanfood'
union all select 'source_rows (every adapter)', count(distinct dish_name), count(distinct dish_key), count(*) from source_rows""")

def tail(sql: str, label: str) -> None:
    c = con.execute(sql).df().sort_values(["n", "dish_key"], ascending=[False, True]).reset_index(drop=True)
    cum = c.n.cumsum() / c.n.sum()
    marks = {f"{int(q * 100)}%": int((cum >= q).idxmax()) + 1 for q in (0.5, 0.8, 0.9, 0.95, 0.99)}
    print(f"{label}: {len(c):,} names, {c.n.sum():,} rows; names needed to cover {marks}; "
          f"names with 1 row {int((c.n == 1).sum()):,}, <=5 rows {int((c.n <= 5).sum()):,}, >=100 rows {int((c.n >= 100).sum()):,}, >=1000 rows {int((c.n >= 1000).sum()):,}")

print("\n## Long tail (names ranked by rows)")
tail("select dish_key, count(*) n from menu group by 1", "all rows")
tail("select dish_key, count(*) n from menu where not is_placeholder group by 1", "not is_placeholder")
tail("select dish_key, count(*) n from menu where source='stanfood' group by 1", "Stanfood rows")
tail("select dish_key, count(*) n from menu where date >= '2025-09-20' group by 1", "rows from 2025-09-20")
show(con, "The 40 most frequent names", """
select dish_key, count(*) n_rows, round(100.0*count(*)/(select count(*) from menu),2) pct_rows, count(distinct hall) halls,
       min(date) first_seen, max(date) last_seen, bool_or(is_placeholder) is_placeholder, bool_or(is_always_on) always_on_somewhere
from menu group by 1 order by 2 desc, 1 limit 40""")

# ---- looser normalisations: how many dish_keys would merge
def n1(s):
    s = "".join(c for c in unicodedata.normalize("NFKD", s) if not unicodedata.combining(c)).replace("&", " and ")
    return re.sub(r"[^a-z0-9]+", " ", s.lower()).strip()

def n3(s):
    w = [re.sub(r"(es|s)$", "", x) if len(x) > 3 else x for x in dish_base_key(s).split()]
    return " ".join(sorted(x for x in w if x not in ("and", "with", "the", "of", "a", "in", "on")))

names = con.execute("select dish_key, any_value(dish_name) dish, count(*) n from menu group by 1").df()
print("\n## Looser name normalisation: dish_keys that would merge")
for label, f in [("accents, punctuation, & = and", n1),
                 ("dish_base_key: + drop *NOT HALAL*, (Branner)-style suffixes, 'halal'", dish_base_key),
                 ("+ crude plural stripping, stop words, word order (upper bound, over-merges)", n3)]:
    names["g"] = names.dish_key.map(f)
    g = names.groupby("g").agg(k=("dish_key", "count"), n=("n", "sum"), examples=("dish", lambda x: " | ".join(x)))
    m = g[g.k > 1]
    print(f"{label}: {len(g):,} groups; {len(m)} groups absorb {int(m.k.sum())} dish_keys; rows in those groups {int(m.n.sum()):,} ({100 * m.n.sum() / names.n.sum():.1f}%)")
    if f is dish_base_key:
        print(m.sort_values("n", ascending=False).head(15).to_string())
show(con, "Markers inside names (dishes.name_marker)", """
select name_marker, count(distinct dish_key) names, count(*) n_rows, min(date) first_date, max(date) last_date
from menu where name_marker is not null group by 1 order by 1""")

# ---- recipe codes
show(con, "recipe_code coverage", """
select count(*) filter (where recipe_code is not null) rows_with_recipe_code, count(*) n_rows, count(distinct recipe_code) recipe_codes,
       count(distinct dish_key) filter (where recipe_code is not null) names_with_recipe_code, min(date) filter (where recipe_code is not null) first_date from menu""")
show(con, "Names per recipe_code / recipe_codes per name (all source rows that have a recipe_code)", """
select 'names per recipe_code' what, k, count(*) n from (select recipe_code, count(distinct dish_key) k from source_rows where recipe_code is not null group by 1) group by all
union all select 'recipe_codes per name', k, count(*) from (select dish_key, count(distinct recipe_code) k from source_rows where recipe_code is not null group by 1) group by all order by 1, 2""")
show(con, "recipe_codes used for more than one name", """
select recipe_code, count(distinct dish_key) names, count(*) n_rows, string_agg(distinct dish_name, ' | ') dishes from source_rows where recipe_code is not null
group by 1 having count(distinct dish_key) > 1 order by 2 desc, 3 desc""")
show(con, "Names with more than one recipe_code (top 15 by rows)", """
select dish_key, count(distinct recipe_code) recipe_codes, count(*) n_rows, string_agg(distinct recipe_code, ' | ') codes from source_rows where recipe_code is not null
group by 1 having count(distinct recipe_code) > 1 order by 3 desc limit 15""")
show(con, "Stanfood: names per foodId and foodIds per name", """
select 'names per foodId' what, k, count(*) n from (select stanfood_food_id, count(distinct dish_key) k from source_rows where source='stanfood' group by 1) group by all
union all select 'foodIds per name', k, count(*) from (select dish_key, count(distinct stanfood_food_id) k from source_rows where source='stanfood' group by 1) group by all order by 1, 2""")

# ---- ingredient vocabulary
show(con, "Ingredient strings", """
with w as (select distinct dish_key from source_rows where ingredients is not null)
select count(distinct ingredients) distinct_ingredient_strings, count(*) filter (where ingredients is not null) rows_with_own_ingredients,
       count(distinct dish_key) filter (where dish_key in (select * from w)) names_with_an_ingredient_string_in_any_source,
       count(distinct dish_key) names, count(*) filter (where dish_key in (select * from w)) rows_whose_name_has_one, count(*) n_rows from menu""")

def split_top(s):
    out, depth, cur = [], 0, []
    for ch in s:
        if ch in "([{": depth += 1
        elif ch in ")]}": depth = max(0, depth - 1)
        if ch in ",;" and depth == 0: out.append("".join(cur)); cur = []
        else: cur.append(ch)
    out.append("".join(cur)); return out

cnt = collections.Counter()
for s, n in con.execute("select ingredients, count(*) from menu where ingredients is not null group by 1").fetchall():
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
