# /// script
# requires-python = ">=3.10"
# dependencies = ["duckdb", "pandas", "pyarrow", "numpy"]
# ///
"""Feasibility probe (NOT a finding): how hall "diversity" rankings move with the unit of analysis.

Per hall, for one academic year window at a time (default AY2025-26 = 2025-09-20..2026-06-10, when
every hall's rows come from the same source, Stanfood), Lunch+Dinner only, excluding placeholders and
services flagged closed / outside hours:
  services, rows, distinct dish names (raw), distinct names rarefied to a common number of services
  (mean of 200 random subsamples, seed fixed), mean dishes per service, effective number of dishes
  (exp of Shannon entropy over offering rows), share of rows that are the hall's 20 most common names,
  share of names seen exactly once.

    uv run eda/07_diversity_first_pass.py [DATA_DIR] [--from 2025-09-20 --to 2026-06-10]
"""
import sys

import numpy as np
import pandas as pd

from common import connect

args = sys.argv[1:]
lo = args[args.index("--from") + 1] if "--from" in args else "2025-09-20"
hi = args[args.index("--to") + 1] if "--to" in args else "2026-06-10"
con = connect()
df = con.execute(f"""
select date, hall, meal, dish_key, source from d
where date between '{lo}' and '{hi}' and meal in ('Lunch','Dinner') and not placeholder_like
  and service_validity not in ('hall_closed_per_hours','outside_published_hours')
""").df()
df["svc"] = df.date + "|" + df.meal
print(f"window {lo}..{hi}; rows {len(df):,}; sources: {df.source.value_counts().to_dict()}")
n_min = df.groupby("hall").svc.nunique()
n_common = int(n_min[n_min >= 100].min())  # rarefy to the smallest hall that has at least 100 services
rng = np.random.default_rng(448)
rows = []
for hall, g in df.groupby("hall"):
    svcs = g.svc.unique()
    per_svc = g.groupby("svc").dish_key.apply(set)
    counts = g.dish_key.value_counts()
    p = counts / counts.sum()
    if len(svcs) >= n_common:
        rare = np.mean([len(set().union(*per_svc.loc[rng.choice(svcs, n_common, replace=False)])) for _ in range(200)])
    else:
        rare = float("nan")
    rows.append(dict(hall=hall, services=len(svcs), rows=len(g), distinct_names=g.dish_key.nunique(),
                     distinct_names_rarefied=round(rare, 0), dishes_per_service=round(len(g) / len(svcs), 1),
                     effective_n=round(float(np.exp(-(p * np.log(p)).sum())), 0),
                     top20_share_pct=round(100 * counts.head(20).sum() / counts.sum(), 1),
                     seen_once_pct=round(100 * (counts == 1).mean(), 1)))
res = pd.DataFrame(rows)
pd.set_option("display.width", 220)
print(f"rarefied to {n_common} services per hall (halls with fewer are NaN)")
print(res.to_string(index=False))
print("\nrank of each hall under each measure (1 = most 'diverse'):")
rk = pd.DataFrame({"hall": res.hall,
                   "distinct_names": res.distinct_names.rank(ascending=False).astype(int),
                   "rarefied": res.distinct_names_rarefied.rank(ascending=False),
                   "dishes_per_service": res.dishes_per_service.rank(ascending=False).astype(int),
                   "effective_n": res.effective_n.rank(ascending=False).astype(int),
                   "low_top20_share": res.top20_share_pct.rank().astype(int)})
print(rk.to_string(index=False))
