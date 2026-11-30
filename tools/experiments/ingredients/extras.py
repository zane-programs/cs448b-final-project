"""Smaller checks on fall 2026: sweetener, butter, salt, seed oil, soup base and natural flavor by dish type;
meat words inside vegan-tagged dishes.

Unit: a distinct dish of the official26 era; a dish has a family if any of its non-placeholder
versions lists a term of that family (common.FAMILIES). Then: vegan-tagged dishes (the published
tag) whose terms contain a meat word, which is how plant analogues and their bases show up
("chicken seasoning", "no chicken base").

    uv run tools/experiments/ingredients/build_tables.py   # first
    uv run tools/experiments/ingredients/extras.py

Writes extras_by_type.csv and vegan_meatword.csv in data/build/experiments/ingredients/.

Ported from analysis/ingredients/extras.py (old table). The families, dish types and the meat-word
regex are the script's own and are kept. A dish's terms are v1 leaf terms, folded (common.fold);
the old script also searched the heads of sub-lists. "Vegan-tagged" is the most common
published is_vegan of the version (v1 column, same meaning).
"""
import re

from experiments.ingredients.common import OUT, dish_type, family_table, load_terms, load_versions, show_all

show_all()
versions = load_versions()
versions = versions[~versions.placeholder & (versions.n_terms > 0) & (versions.era == "official26")].copy()
terms = load_terms()
terms = terms[terms.version_id.isin(versions.version_id)]

families_per_version = terms.merge(family_table(terms.folded), on="folded").groupby("version_id").family.agg(set)
versions["families"] = versions.version_id.map(families_per_version).map(lambda found: found if isinstance(found, set) else set())
versions["dish_type"] = versions.dish_name.map(dish_type)
FAMILY_COLUMNS = {
    "sweet": "any added sweetener",
    "butter": "butter",
    "salt": "salt (any)",
    "seed": "any 'seed oil' (canola/soy/sunflower/cottonseed/corn/safflower/grapeseed/rice bran/vegetable)",
    "base": "'soup base' / bouillon (any)",
    "natflav": "'natural flavor(s)'",
}
for column, family in FAMILY_COLUMNS.items():
    versions[column] = versions.families.map(lambda found, family=family: family in found)
by_type = versions.groupby(["dish_type", "dish_key"])[list(FAMILY_COLUMNS)].max().groupby("dish_type").mean().round(3)
by_type["dishes"] = versions.groupby("dish_type").dish_key.nunique()
print("## Share of distinct dishes with each family, by dish type (fall 2026)")
print(by_type.to_string())
by_type.to_csv(OUT / "extras_by_type.csv")

sweet_sides = (versions[(versions.dish_type == "vegetable side") & versions.sweet]
               .sort_values("n_scope_rows", ascending=False).drop_duplicates("dish_key"))
print(f"\nvegetable sides with a sweetener: {sweet_sides.dish_key.nunique()}, e.g. {list(sweet_sides.dish_name.head(12))}")

# ---- meat words inside vegan-tagged dishes -----------------------------------------------------------
MEAT_WORD = re.compile(r"\b(?:chicken|beef|pork|bacon|sausage|oyster|fish|ham|turkey)\b")
vegan_tagged = versions[versions.is_vegan == True]  # noqa: E712  (NULL is not a tag)
found = terms[terms.version_id.isin(vegan_tagged.version_id) & terms.folded.str.contains(MEAT_WORD)]
found = found.merge(vegan_tagged[["version_id", "dish_name", "n_scope_rows"]], on="version_id")
meat_words = found[["dish_name", "dish_key", "folded", "n_scope_rows"]].rename(
    columns={"folded": "ingredient", "n_scope_rows": "scope_rows"})
meat_words.to_csv(OUT / "vegan_meatword.csv", index=False)
print(f"\nvegan-tagged dishes: {vegan_tagged.dish_key.nunique()} | with a meat word in a term: {meat_words.dish_key.nunique()}")
print(meat_words.ingredient.value_counts().head(20).to_string())
print(meat_words.drop_duplicates("dish_key").sort_values("scope_rows", ascending=False).head(15).to_string(index=False))
