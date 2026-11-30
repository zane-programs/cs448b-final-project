"""How many rotating vegan entrees does a lunch or dinner offer, by source and term?

Lunch and dinner entrees (common.RULES), EVGR left out, without standing staples: a name listed at
30% or more of a source, term and hall's services anywhere is left out everywhere. Per service:
rotating entrees, vegan ones by the fixed per-dish dictionary (common.tag_dictionary) and by the
pipeline's final label where it does not rest on a published tag (common.label_without_tags);
then the mean per source and term.

    uv run tools/experiments/diet/05c_trend_per_service.py

Writes data/build/experiments/diet/chart_data/vegan_rotating_entrees_per_service_by_term.csv.

Ported from analysis/diet/05c_trend_per_service.py (old table). The standing rule is the script's
own (30% of a source x term x hall's services), not v1's is_always_on (half of a hall x term x
meal's services, at least 20), so that the counts match the per-meal counts of 02_choice.py.
Changes: v1 terms; common.label_without_tags instead of inferred_vegan; collector and neilmin are
one feed. The November 2025 point (maleeka_sql, an official scrape) cannot be reproduced: that
source is not in v1, and its week is now among Stanfood's 2025 Fall rows. The March 2025 scrape
(flammingfrost, 03-17 to 03-29) straddles v1's Spring boundary (03-26), so it is split across
2025 Winter and 2025 Spring.
"""
import pandas as pd

from experiments.diet.common import STANDING_SHARE, add_roles, label_without_tags, menu, out_dir, tag_dictionary

pd.set_option("display.width", 250)

rows = add_roles(menu("in_default_scope AND NOT is_placeholder AND meal IN ('Lunch', 'Dinner') AND hall <> 'EVGR'"))
rows = rows[rows["role"] == "entree"].copy()
rows["dict_vegan"] = rows["dish_key"].map(tag_dictionary(rows, "is_vegan"))
rows["v1_label"] = label_without_tags(rows, "vegan")
rows["feed"] = rows["source"].replace({"collector": "neilmin+collector", "neilmin": "neilmin+collector"})

# Standing names: listed at STANDING_SHARE of the services (date x meal) of some feed, term and hall.
BLOCK = ["feed", "term", "hall"]
services_per_block = rows[BLOCK + ["date", "meal"]].drop_duplicates().groupby(BLOCK).size().rename("n_services")
listed = rows[BLOCK + ["dish_key", "date", "meal"]].drop_duplicates().groupby(BLOCK + ["dish_key"]).size().rename("n_listed").reset_index()
listed = listed.merge(services_per_block.reset_index(), on=BLOCK)
standing_names = set(listed.loc[listed["n_listed"] / listed["n_services"] >= STANDING_SHARE, "dish_key"])
print("standing names:", sorted(standing_names)[:40])

rotating = rows[~rows["dish_key"].isin(standing_names)]
per_service = rotating.groupby(["feed", "term", "hall", "date", "meal"]).agg(
    n=("dish_name", "size"), dict_v=("dict_vegan", "sum"), v1_v=("v1_label", "sum"),
    dict_cov=("dict_vegan", lambda values: values.notna().mean())).reset_index()
per_term = per_service.groupby(["feed", "term"]).agg(
    services=("n", "size"), rot_entrees=("n", "mean"), vegan_dict=("dict_v", "mean"), vegan_v1_label=("v1_v", "mean"),
    dict_cov=("dict_cov", "mean")).round(2)
per_term["vegan_share_dict"] = (per_term["vegan_dict"] / per_term["rot_entrees"]).round(3)
per_term = per_term[per_term["services"] >= 40]
print(per_term.to_string())
per_term.reset_index().to_csv(out_dir("diet", "chart_data") / "vegan_rotating_entrees_per_service_by_term.csv", index=False)
