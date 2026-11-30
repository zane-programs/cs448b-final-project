"""Does the vegan share of entrees change by term, when every source is held to the same item definition?

Lunch and dinner rows that the entree rule (common.RULES) calls an entree, EVGR left out. Per
source and term: the published vegan tag, the fixed per-dish dictionary label (common.tag_dictionary,
built from these entree rows) and the pipeline's final label where it does not rest on a
published tag (common.label_without_tags).

    uv run tools/experiments/diet/05b_trend_entrees.py

Writes data/build/experiments/diet/chart_data/vegan_entree_share_by_term.csv.

Ported from analysis/diet/05b_trend_entrees.py (old table). Changes: terms are v1's `term`
(Winter from Jan 1, Spring from Mar 26, Summer from Jun 16, Fall from Sep 15) instead of the
script's own month split (which had no summer); the "classifier" column was inferred_vegan and is
now common.label_without_tags (final_vegan, rows decided by a published tag left out); collector
and neilmin are one feed.
"""
import pandas as pd

from experiments.diet.common import add_roles, is_true, label_without_tags, menu, out_dir, tag_dictionary

pd.set_option("display.width", 250)

rows = add_roles(menu("in_default_scope AND NOT is_placeholder AND meal IN ('Lunch', 'Dinner') AND hall <> 'EVGR'"))
rows = rows[rows["role"] == "entree"].copy()
rows["dict_vegan"] = rows["dish_key"].map(tag_dictionary(rows, "is_vegan"))
rows["v1_label"] = label_without_tags(rows, "vegan")
rows["label"] = is_true(rows["is_vegan"]).astype(float)
rows["feed"] = rows["source"].replace({"collector": "neilmin+collector", "neilmin": "neilmin+collector"})


def by_term(frame: pd.DataFrame) -> pd.DataFrame:
    return frame.groupby(["feed", "term"]).agg(rows=("dish_name", "size"), label=("label", "mean"),
                                               dictionary=("dict_vegan", "mean"), v1_label=("v1_label", "mean")).round(3)


all_halls = by_term(rows)
all_halls = all_halls[all_halls["rows"] >= 150]
print(all_halls.to_string())
arrillaga = by_term(rows[rows["hall"] == "Arrillaga"])
print("\nArrillaga")
print(arrillaga[arrillaga["rows"] >= 100].to_string())
all_halls.reset_index().to_csv(out_dir("diet", "chart_data") / "vegan_entree_share_by_term.csv", index=False)
