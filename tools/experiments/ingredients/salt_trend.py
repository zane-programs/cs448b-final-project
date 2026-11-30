"""Is "salt" really being added? Share of rows and of distinct dishes whose list names salt, by source and half-year.

Sources: entree.today (Arrillaga 2022-24, one source), the 2025 scrapes of the official site,
and fall 2026 (neilmin and the collector, together "official26"), each for Arrillaga and the
other halls separately. A group needs at least 100 in-scope rows. Then, among the drift pairs of
comparison A (2022-24 against 2026), how many changes added salt, and how many added only salt.

    uv run tools/experiments/ingredients/build_tables.py   # first
    uv run tools/experiments/ingredients/drift.py          # writes the pairs this script reads
    uv run tools/experiments/ingredients/salt_trend.py

Writes data/build/experiments/ingredients/salt_trend.csv.

Ported from analysis/ingredients/salt_trend.py (old table). The salt regex is the script's own.
Rows are `in_default_scope` and not `is_placeholder`. The maleeka week (2025-H2) is not in v1, so
that row is gone; deanbarrow has one day and falls under the 100-row minimum.
"""
import pandas as pd

from experiments.shared import DEFAULT_SCOPE
from experiments.ingredients.common import OUT, menu, show_all

show_all()
rows = menu(f"{DEFAULT_SCOPE} AND ingredients IS NOT NULL", "date, hall, dish_key, source, ingredients")
rows["salt"] = rows.ingredients.str.contains(r"\bsalt\b", case=False)
rows["period"] = rows.dt.dt.year.astype(str) + "-H" + (rows.dt.dt.month > 6).map({False: "1", True: "2"})
rows["source_group"] = rows.source.replace({"neilmin": "official26", "collector": "official26"})
rows["arrillaga"] = rows.hall.eq("Arrillaga")

table = []
for (source_group, period, arrillaga), group in rows.groupby(["source_group", "period", "arrillaga"]):
    if len(group) < 100:
        continue
    salted_dishes = group.groupby("dish_key").salt.max()
    table.append(dict(source=source_group, period=period, arrillaga=arrillaga, rows=len(group),
                      salt_row_share=round(group.salt.mean(), 3), dishes=len(salted_dishes),
                      salt_dish_share=round(salted_dishes.mean(), 3)))
table = pd.DataFrame(table).sort_values(["period", "source"])
print(table.to_string(index=False))
table.to_csv(OUT / "salt_trend.csv", index=False)

pairs_path = OUT / "drift_pairs_all.csv"
if not pairs_path.exists():
    raise SystemExit("run tools/experiments/ingredients/drift.py first (it writes drift_pairs_all.csv)")
pairs = pd.read_csv(pairs_path)
cross_era = pairs[pairs.kind.str.startswith("A")]
salt_added = cross_era.added.fillna("").str.split("; ").map(lambda added: "salt" in added)
salt_only = (cross_era.added == "salt") & cross_era.removed.isna()
print(f"A pairs: {len(cross_era)} | salt added: {int(salt_added.sum())} | the only change is salt added: {int(salt_only.sum())}")
