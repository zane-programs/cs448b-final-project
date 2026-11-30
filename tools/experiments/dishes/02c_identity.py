"""Does each hall's "signature cuisine" show in its menu, term by term and within each source?

R&DE's locations page (first seen 2026-02-13) brands some halls with a concept: Stern = Cardinal
Sage (Mexican), Wilbur = Star Ginger (Southeast Asian), Lakeside = Magnolia Southern, Gerhard
Casper = Spice Flower Kitchen (Asian vegetarian, from August 2026), Florence Moore = Kosher
Kitchen. For each hall, the share of its named rotating lunch and dinner rows that belong to
its signature, against the same share at the other halls, per source and term. Then: how often
Gerhard Casper's dish names mention meat, against the other halls.

The unit is a dish row in one source's own menus (before the pipeline keeps one source per
service), so the official site and Stanfood are measured separately on the same services.

    uv run tools/experiments/dishes/02c_identity.py

Ported from analysis/dishes/02c_identity.py (old table). Changes of method:
  - Periods are the v1 `term` (e.g. 2026 Fall = Sep 15 to Dec 14) instead of calendar quarters.
  - A "staple" was a dish in at least 30% of the source's services of that hall, meal and
    academic year; it is now the v1 is_always_on of that dish, hall, term and meal
    (dish_presence, which is counted on the kept menu, not per source). A source row whose dish
    has no dish_presence row for that hall, term and meal counts as rotating.
  - The sources are those the old script used: Stanfood, entree.today, and the official site as
    neilmin and collector (the old own_collector). Kept, lower-priority and forecast rows are
    handled by common.source_rows_in_scope(): forecasts are left out.
Writes chart_data/hall_signature_by_term.csv (the old file was hall_signature_by_quarter.csv).
"""
import pandas as pd

from common import CHART_DATA, MEATS, connect, proteins, source_rows_in_scope
from cuisine import classify

pd.set_option("display.width", 250)
pd.set_option("display.max_rows", 300)

FAMILY = {"stanfood": "stanfood", "entree_today": "entree", "neilmin": "official", "collector": "official"}
rows = source_rows_in_scope(sources=list(FAMILY))
rows = rows[rows["meal"].isin(["Lunch", "Dinner"])].copy()
rows["family"] = rows["source"].map(FAMILY)
# neilmin and the collector both copy the official site; where both list a service, count it once.
rows = rows.drop_duplicates(["family", "date", "hall", "meal", "dish_key"])

cuisine_of = {key: classify(key) for key in rows["dish_key"].unique()}
rows["cuisine"] = rows["dish_key"].map(lambda key: cuisine_of[key][0])
rows["subcuisine"] = rows["dish_key"].map(lambda key: cuisine_of[key][1])

con = connect()
presence = con.execute("SELECT dish_key, hall, term, meal, is_always_on FROM dish_presence").df()
con.close()
rows = rows.merge(presence, on=["dish_key", "hall", "term", "meal"], how="left")
rows["is_always_on"] = rows["is_always_on"].fillna(False).astype(bool)

named_rotating = rows[~rows["is_always_on"] & ~rows["cuisine"].isin(["Generic staple/side", "Unclassified"])].copy()

# hall -> (label, test of a row for that hall's signature cuisine)
SIGNATURE = {
    "Stern": ("Mexican", lambda frame: frame["cuisine"].eq("Mexican")),
    "Wilbur": ("East+SE Asian", lambda frame: frame["cuisine"].isin(["Southeast Asian", "Chinese", "Japanese", "Korean"])),
    "Lakeside": ("Southern/Cajun/BBQ", lambda frame: frame["subcuisine"].eq("Southern/Cajun/BBQ")),
    "Florence Moore": ("Indian/South Asian", lambda frame: frame["cuisine"].eq("Indian/South Asian")),
    "Gerhard Casper": ("Indian+SE Asian", lambda frame: frame["cuisine"].isin(["Indian/South Asian", "Southeast Asian"])),
}
results = []
for hall, (label, is_signature) in SIGNATURE.items():
    named_rotating["signature"] = is_signature(named_rotating)
    for (family, term), period in named_rotating.groupby(["family", "term"]):
        own = period[period["hall"] == hall]
        others = period[period["hall"] != hall]
        if len(own) < 80:          # too few rows for a share
            continue
        own_share, other_share = own["signature"].mean(), others["signature"].mean()
        results.append({"hall": hall, "signature": label, "source": family, "term": term,
                        "term_start": period["term_start"].iloc[0], "n_hall": len(own),
                        "share_hall": round(own_share, 4), "share_other_halls": round(other_share, 4),
                        "lift": round(own_share / max(other_share, 1e-9), 2)})
signature_table = pd.DataFrame(results).sort_values(["hall", "term_start", "source"]).drop(columns="term_start")
signature_table.to_csv(CHART_DATA / "hall_signature_by_term.csv", index=False)
print(signature_table.to_string(index=False))

# Gerhard Casper's meat-named share: R&DE describes it (since August 2026) as a vegetarian kitchen.
protein_of = {key: proteins(key) for key in rows["dish_key"].unique()}
rows["meat_named"] = rows["dish_key"].map(lambda key: any(protein in MEATS for protein in protein_of[key]))
rows["casper"] = rows["hall"].eq("Gerhard Casper").map({True: "Casper", False: "others"})
print("\nMeat-named share of lunch + dinner rows (%), Gerhard Casper vs the other halls, by source and term:")
meat_share = rows.groupby(["family", "term_start", "term", "casper"])["meat_named"].mean().mul(100).round(1).unstack()
print(meat_share.droplevel("term_start").to_string())

print("\nMeat-named share by hall, official site, 2026 Fall (%):")
fall_official = rows[(rows["family"] == "official") & (rows["term"] == "2026 Fall")]
print(fall_official.groupby("hall")["meat_named"].mean().mul(100).round(1).sort_values().to_string())

casper_official = rows[(rows["hall"] == "Gerhard Casper") & (rows["family"] == "official") & ~rows["is_always_on"]]
print("\nGerhard Casper, official site, most frequent rotating dishes:",
      casper_official["dish_key"].value_counts().head(25).to_dict())
