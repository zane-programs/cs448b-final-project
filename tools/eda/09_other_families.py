"""Quick probes for other question families: menu-cycle periodicity, hall similarity, dish novelty /
lifetimes, allergen prevalence, weekday and meal effects. Evidence of what is computable, not findings.
Rows: the default scope (in_default_scope), placeholders left out; "without always-on rows" leaves
out station items and staples (is_always_on).

    uv run tools/eda/09_other_families.py
"""
import numpy as np
import pandas as pd

from common import connect, has_diet_labels, show

pd.set_option("display.width", 250); pd.set_option("display.max_rows", 200)
con = connect()
VEG = "final_vegetarian" if has_diet_labels(con) else "NULL::VARCHAR"
con.execute("create temp table base as select * from menu where not is_placeholder and in_default_scope")

# ---- 1. periodicity: mean Jaccard between a hall's Lunch+Dinner dish set on day t and day t+lag (without always-on rows)
print("\n## 1. Menu-cycle periodicity: mean Jaccard of a hall-day's dish set vs the same hall `lag` days later")
df = con.execute("""select date, hall, list(distinct dish_key) ks from base
  where meal in ('Lunch','Dinner') and not is_always_on group by all""").df()
df["date"] = pd.to_datetime(df.date); df["ks"] = df.ks.map(set)
windows = {"Arrillaga 2022-09-15..2024-06-15 (entree_today)": ("Arrillaga", "2022-09-15", "2024-06-15"),
           "Arrillaga 2025-09-20..2026-06-10 (Stanfood)": ("Arrillaga", "2025-09-20", "2026-06-10"),
           "Arrillaga 2024-09-20..2025-06-10 (entree_today then Stanfood)": ("Arrillaga", "2024-09-20", "2025-06-10"),
           "Wilbur 2024-04-01..2024-06-12 (Stanfood)": ("Wilbur", "2024-04-01", "2024-06-12"),
           "Wilbur 2024-09-20..2025-06-10 (Stanfood)": ("Wilbur", "2024-09-20", "2025-06-10"),
           "Wilbur 2025-09-20..2026-06-10 (Stanfood)": ("Wilbur", "2025-09-20", "2026-06-10"),
           "Stern 2025-09-20..2026-06-10 (Stanfood)": ("Stern", "2025-09-20", "2026-06-10"),
           "Ricker 2025-09-20..2026-06-10 (Stanfood)": ("Ricker", "2025-09-20", "2026-06-10"),
           "Wilbur 2026-09-15..2026-11-10 (official)": ("Wilbur", "2026-09-15", "2026-11-10")}
lags = [1, 2, 3, 4, 5, 6, 7, 14, 21, 28, 35, 42, 49, 56, 63, 70]
out = {}
for label, (hall, lo, hi) in windows.items():
    g = df[(df.hall == hall) & (df.date >= lo) & (df.date <= hi)].set_index("date").ks
    row = {}
    for lag in lags:
        js = [len(a & g[t + pd.Timedelta(days=lag)]) / len(a | g[t + pd.Timedelta(days=lag)]) for t, a in g.items() if t + pd.Timedelta(days=lag) in g.index]
        row[lag] = round(float(np.mean(js)), 2) if js else np.nan
    out[label] = row
print(pd.DataFrame(out).T.to_string())

# ---- 2. hall similarity (one window, one source)
print("\n## 2. Hall similarity: Jaccard of distinct dish-name sets, 2025-09-20..2026-06-10, Lunch+Dinner, names seen >= 2 times at the hall")
hs = con.execute("""select hall, dish_key from base where date between '2025-09-20' and '2026-06-10' and meal in ('Lunch','Dinner')
  and hall <> 'EVGR' group by all having count(*) >= 2""").df().groupby("hall").dish_key.apply(set)
sim = pd.DataFrame({a: {b: round(len(hs[a] & hs[b]) / len(hs[a] | hs[b]), 2) for b in hs.index} for a in hs.index})
print(sim.to_string())
show(con, "2b. Same-day sharing: share of a hall's Lunch+Dinner rows whose dish is listed at >= 1 other hall that day (2025-09-20..2026-06-10, without always-on rows)", """
with x as (select date, dish_key, count(distinct hall) h from base where date between '2025-09-20' and '2026-06-10' and meal in ('Lunch','Dinner') and not is_always_on group by all)
select b.hall, count(*) n_rows, round(100.0*avg((x.h>1)::int),1) pct_shared_same_day
from base b join x using (date, dish_key) where b.date between '2025-09-20' and '2026-06-10' and b.meal in ('Lunch','Dinner') and not b.is_always_on group by 1 order by 1""")

# ---- 3. novelty / lifetimes
show(con, "3. Dish-name novelty: names first seen in each term (all halls / Arrillaga only). Left-censored: nothing before 2022-05 (Arrillaga) or 2024-03 (others)", """
with f as (select 'any hall' scope, dish_key, min(date) first from base group by 2
           union all select 'Arrillaga', dish_key, min(date) from base where hall='Arrillaga' group by 2)
select term(first) term, count(*) filter (where scope='any hall') first_seen_any_hall, count(*) filter (where scope='Arrillaga') first_seen_at_arrillaga
from f group by term(first), term_start(first) order by term_start(first)""")
show(con, "3b. Lifetime of a dish name (days between first and last listing) and number of distinct dates listed", """
with f as (select dish_key, date_diff('day', min(date), max(date)) span, count(distinct date) dates from base group by 1)
select count(*) names, sum((dates=1)::int) one_date_only, sum((span<=30)::int) span_le_30d, sum((span>365)::int) span_gt_1y,
       median(span) median_span_days, median(dates) median_dates from f""")

# ---- 4. allergen prevalence (only where the allergen field is a real observation)
show(con, "4. Allergen prevalence by hall, official full-detail rows only (2026-09-15 on): % of rows declaring each allergen", """
select hall, count(*) n_rows,
  round(100.0*avg(list_contains(allergens, 'MILK')::int),1) milk, round(100.0*avg(list_contains(allergens, 'EGG')::int),1) egg,
  round(100.0*avg(list_contains(allergens, 'WHEAT')::int),1) wheat, round(100.0*avg(list_contains(allergens, 'SOY')::int),1) soy,
  round(100.0*avg(list_contains(allergens, 'SESAME')::int),1) sesame,
  round(100.0*avg((list_contains(allergens, 'FISH') or list_contains(allergens, 'SHELLFISH'))::int),1) fish_shellfish,
  round(100.0*avg((list_contains(allergens, 'PEANUTS') or list_contains(allergens, 'TREENUTS'))::int),1) nuts,
  round(100.0*avg((len(allergens)=0)::int),1) none_declared
from base where source in ('neilmin','collector') group by 1 order by 1""")
show(con, "4b. Distinct allergen codes in the table", """
select code, count(*) n_rows from (select unnest(allergens) code from menu) group by 1 order by 2 desc""")

# ---- 5. weekday / meal effects
show(con, "5. Weekday x meal: services and mean dishes per service, AY2025-26 (2025-09-20..2026-06-10), halls except EVGR", f"""
with s as (select date, hall, meal, weekday, count(*) n, sum(({VEG}='no')::int) nv from base where date between '2025-09-20' and '2026-06-10' and hall<>'EVGR' group by all)
select weekday, meal, count(*) services, round(avg(n),1) dishes_per_service, round(avg(nv),2) not_veg_per_service
from s group by weekday, meal order by array_position(['Monday','Tuesday','Wednesday','Thursday','Friday','Saturday','Sunday'], weekday), meal_order(meal)""")
