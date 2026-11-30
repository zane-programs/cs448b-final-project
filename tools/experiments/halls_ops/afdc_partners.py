"""Which halls share Arrillaga's (AFDC) rotating dishes, by period and source? Mean same-day
Jaccard of Arrillaga with each other hall, lunch and dinner.

    uv run tools/experiments/halls_ops/afdc_partners.py      (after similarity.py)

Writes chart_data/afdc_partner_jaccard.csv in data/build/experiments/halls_ops/.

Ported from analysis/halls_ops/afdc_partners.py (old table). Changes: periods come from
common.source_group (Stanfood by academic year; the official site's earlier windows by month;
its fall 2026 as one period), as computed by similarity.py on v1's tables.
"""
import numpy as np
import pandas as pd

from common import SHORT, chart_output, output, wide_display

wide_display()
pairs = pd.read_parquet(output("_pairwise_daily.parquet"))
pairs["period"] = np.select(
    [pairs.group == "stanfood", pairs.group == "official_earlier"],
    ["stanfood_AY" + pairs.ay.astype(str), "official_" + pairs.date.dt.strftime("%Y-%m")],
    default=pairs.group)
with_arrillaga = pairs[(pairs.hall_a == "Arrillaga") | (pairs.hall_b == "Arrillaga")].copy()
with_arrillaga["other"] = np.where(with_arrillaga.hall_a == "Arrillaga", with_arrillaga.hall_b, with_arrillaga.hall_a)
table = with_arrillaga[with_arrillaga.meal.isin(["Dinner", "Lunch"])] \
    .groupby(["meal", "period", "other"]).jaccard.mean().unstack("other").round(2)
table.columns = [SHORT[c] for c in table.columns]
print(table.to_string())
table.reset_index().to_csv(chart_output("afdc_partner_jaccard.csv"), index=False)
