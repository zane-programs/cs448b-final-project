"""Two tables: an ingredient -> dishes index, and a hand-picked list of recipe-drift pairs.

  chart_data/ingredient_dish_index.csv  one row per (era, ingredient, dish): which dishes list an
                                        ingredient, where and how often they were served.
  chart_data/recipe_drift_examples.csv  the before/after pairs the old script picked by hand from
                                        drift_pairs_all.csv and claims_cutover_pairs.csv, looked up
                                        again on the v1 tables.

    uv run tools/experiments/ingredients/build_tables.py     # first
    uv run tools/experiments/ingredients/drift.py            # writes drift_pairs_all.csv
    uv run tools/experiments/ingredients/claims_cutover.py   # writes claims_cutover_pairs.csv
    uv run tools/experiments/ingredients/chart_tables.py

Ported from analysis/ingredients/chart_tables.py (old table). Changes:
- An ingredient is a v1 leaf term, folded (common.fold). The old columns top_level and inside
  (the item a nested ingredient sat in) are gone: v1's terms do not record depth.
- The hand-picked pairs keep the old script's one-line note as `old_note`. Each note was written
  from the old table and has not been checked against v1: compare it with the removed/added
  columns before trusting it. A pair the v1 tables do not produce is listed as missing.
"""
import pandas as pd

from experiments.ingredients.common import CHART_DATA, OUT, family_table, load_terms, load_versions, show_all

show_all()
versions = load_versions()
versions = versions[~versions.placeholder & (versions.n_terms > 0) & versions.era.isin(["entree", "official26"])]
terms = load_terms()
# Very short or very long "terms" are parse fragments or pasted sentences, not ingredients.
terms = terms[terms.version_id.isin(versions.version_id) & terms.folded.str.len().between(2, 45)]

# ---- ingredient -> dishes ---------------------------------------------------------------------------
listed = terms.merge(versions[["version_id", "dish_name", "halls", "n_scope_rows", "last_date", "is_vegetarian",
                               "is_vegan"]], on="version_id")
index = listed.groupby(["era", "folded", "dish_key"]).agg(
    dish=("dish_name", "last"),
    halls=("halls", lambda lists: ";".join(sorted(set(";".join(lists).split(";"))))),
    last_served=("last_date", "max"), tagged_vegan=("is_vegan", "max"),
    tagged_vegetarian=("is_vegetarian", "max")).reset_index()
servings = versions.groupby(["era", "dish_key"]).n_scope_rows.sum()
index["scope_rows"] = [servings.get((era, key), 0) for era, key in zip(index.era, index.dish_key)]
families = family_table(index.folded).groupby("folded").family.agg("; ".join)
index["families"] = index.folded.map(families).fillna("")
# An ingredient listed by a single dish in an era is usually a one-off fragment of a parse.
dishes_per_ingredient = index.groupby(["era", "folded"]).dish_key.transform("nunique")
index = index[dishes_per_ingredient >= 2].rename(columns={"folded": "ingredient"})
index["era"] = index.era.map({"entree": "Arrillaga 2022-24", "official26": "All halls fall 2026"})
path = CHART_DATA / "ingredient_dish_index.csv"
index.sort_values(["era", "ingredient", "scope_rows"], ascending=[True, True, False]).to_csv(path, index=False)
print(f"index rows {len(index)} | ingredients {index.ingredient.nunique()} | size {path.stat().st_size / 1e6:.2f} MB")

# ---- the hand-picked drift pairs ----------------------------------------------------------------
drift_path, cutover_path = OUT / "drift_pairs_all.csv", OUT / "claims_cutover_pairs.csv"
for needed in [drift_path, cutover_path]:
    if not needed.exists():
        raise SystemExit(f"{needed.name} is missing: run drift.py and claims_cutover.py first")
pairs = pd.read_csv(drift_path)
SAME_CODE, CROSS_ERA, WITHIN_ENTREE = "C_official26_same_recipe_code", "A_entree22-24_vs_official26", "B_within_entree"
PICKED = [  # (comparison, dish after, the old script's note, written from the old table)
    (SAME_CODE, "Crispy Corn Tostada", "Lard (in the refried beans) quietly deleted between Oct 18 and Nov 17, 2026; same recipe id"),
    (SAME_CODE, "Beef Bourguignon", "Arrillaga/Stern version: bacon removed and the red wine flagged non-halal (Sep 27 -> Nov 1, 2026)"),
    (SAME_CODE, "Mushroom Dan Dan Noodles", "FD&C Yellow 5 & 6 disappear from the egg noodles (Oct 7 -> Nov 11, 2026)"),
    (SAME_CODE, "Mediterranean Salad", "Bottled Italian dressing swapped: HFCS + Yellow 5/6 -> sugar, no dyes"),
    (SAME_CODE, "Romesco Sauce", "From a 40-item commercial-bread version (HFCS, honey, whey) to house-style: focaccia, roasted peppers, almonds, olive oil"),
    (CROSS_ERA, "Black Bean Burger", "2023 patty was vegan; the 2026 patty (Casper) lists eggs and calcium caseinate (milk)"),
    (CROSS_ERA, "Fall Harvest Salad", "House vinaigrette (2024) -> bottled Italian with HFCS, corn syrup, Yellow 5 & 6 (2026)"),
    (CROSS_ERA, "Greek Salad", "2023: no dressing listed; 2026: Italian dressing with HFCS and Yellow 5/6"),
    (CROSS_ERA, "Jerk Tofu", "Tofu -> Prime Roots 'tofu' (mycoprotein, koji); brown sugar and veg base added"),
    (CROSS_ERA, "Peach Cobbler", "Scratch (2023-06) -> commercial with HFCS + palm oil (2024-01) -> scratch with butter again (2026)"),
    (WITHIN_ENTREE, "Peach Cobbler", ""),
    (WITHIN_ENTREE, "Homestyle Collard Greens", "4 ingredients -> 9: dandelion & mustard greens, kale, hot sauce and sugar added (2024-02)"),
    (WITHIN_ENTREE, "Sauteed Green Beans", "Olive oil -> the house canola/olive blend (2022 -> 2023-24)"),
    (WITHIN_ENTREE, "Chicken Piccata", "2022: halal chicken breast, buttermilk, eggs, a 25-item demi-glace with beef fat; 2024: 7 ingredients incl. chicken soup base"),
    (WITHIN_ENTREE, "Tandoori Chicken", "Marinade with red & yellow food coloring (2023-24) -> listed as just 'chicken' (2024-11)"),
    (CROSS_ERA, "Dill Potato Salad", "2023: potatoes, radicchio, frisee, chicory, dill (vegan); 2026: mayo (egg yolk) + sweet relish (sugar)"),
]
rows, missing = [], []
for comparison, dish, note in PICKED:
    found = pairs[(pairs.kind == comparison) & (pairs.dish_after == dish)]
    if found.empty:
        missing.append((comparison, dish))
    for pair in found.itertuples():
        if dish == "Beef Bourguignon" and "Branner" in pair.halls_before:
            continue  # the same code was reused at Branner for a different dish: code reuse, not drift
        rows.append(dict(comparison=comparison, dish=dish, old_note=note, before_dates=pair.date_before,
                         after_dates=pair.date_after, halls_before=pair.halls_before, halls_after=pair.halls_after,
                         removed=pair.removed, added=pair.added, tags=pair.tags,
                         ingredients_before=pair.ingredients_before, ingredients_after=pair.ingredients_after))
cutover = pd.read_csv(cutover_path)
for key in ["scrambled eggs", "the farm burger", "kahlua pork", "tasty tofu scramble", "bbq chicken", "chicken tikka masala"]:
    found = cutover[cutover.dish_key == key]
    if found.empty:
        missing.append(("claims_cutover_2022-09-14", key))
        continue
    pair = found.iloc[0]
    rows.append(dict(comparison="claims_cutover_2022-09-14", dish=pair.dish,
                     old_note="sourcing words deleted, rest unchanged" if pair.only_claims_removed else "sourcing words deleted",
                     before_dates=pair.last_before, after_dates=pair.first_after, halls_before="Arrillaga",
                     halls_after="Arrillaga", removed="", added="", tags="claim_dropped",
                     ingredients_before=pair.before, ingredients_after=pair.after))
pd.DataFrame(rows).to_csv(CHART_DATA / "recipe_drift_examples.csv", index=False)
print(f"drift examples: {len(rows)} rows")
print("picked pairs the v1 tables do not produce:", missing if missing else "none")
for row in rows:
    print(f"- {row['comparison']} | {row['dish']} | removed: {str(row['removed'])[:90]} | added: {str(row['added'])[:90]}")
