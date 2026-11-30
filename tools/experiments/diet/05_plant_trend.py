"""Is the AY 2025-26 drop in vegan and vegetarian dishes real, or an effect of the source?

Part 1: the vegan share of rows by source and academic year (all halls, and Arrillaga alone),
measured four ways:
  vegan_label_over_all     the published vegan tag, a missing tag counted as "not vegan"
  vegan_label_over_tagged  the same over rows that carry a tag value
  vegan_dictionary         a fixed label per dish name: tagged vegan in at least half of the
                           official rows that state the tag (the same label in every year and source)
  vegan_v1_label           the pipeline's final label where it does not rest on a published tag
                           (common.label_without_tags: yes = 1, no = 0, the rest left out)
Part 2: two overlap windows, where Stanfood and an official source list the same services: the
vegan share by each, Stanfood's tag coverage, and the dictionary share on each side.

    uv run tools/experiments/diet/05_plant_trend.py

Writes chart_data/plant_share_by_source_year.csv and chart_data/plant_share_overlap_windows.csv
under data/build/experiments/diet/.

Ported from analysis/diet/05_plant_trend.py (old table). Changes of method:
- the "classifier" column was inferred_vegan (a rule lexicon with borrowed ingredients and a name
  model); it is now final_vegan without the rows whose label comes from a published tag
  (common.label_without_tags), so that it never repeats a source's own tagging. It uses the
  dish's published lists (from any source), its allergen codes and the blind dish review.
- the dictionary is built from tier-1 and tier-2 rows whose tag is explicit (diet_tag_coverage);
  the old list of sources was the same apart from maleeka (not in v1) and deanbarrow (19 rows).
- collector and neilmin are one feed (the official site), labelled "neilmin+collector".
- the overlap windows read Stanfood's rows from the v1 table source_rows (every row Stanfood
  published, before one source is chosen per service) instead of Stanfood's raw JSON files.
  "Tagged" there means any of Stanfood's vegetarian, vegan, gluten-free or halal tags is set; the
  old script counted any lower-case tag in the raw file, which may include tags v1 does not read.
  Placeholders are left out with is_placeholder on both sides (the old raw side used its own pattern).
"""
import pandas as pd

from experiments.diet.common import connect, is_true, label_without_tags, menu, out_dir, tag_dictionary

pd.set_option("display.width", 250)
chart_data = out_dir("diet", "chart_data")

rows = menu()  # the default scope: in_default_scope, placeholders left out; every source
rows["date"] = rows["dt"].dt.strftime("%Y-%m-%d")
rows["ay"] = rows["ay"].map(lambda start: f"AY{int(start) % 100:02d}-{(int(start) + 1) % 100:02d}")
rows["feed"] = rows["source"].replace({"collector": "neilmin+collector", "neilmin": "neilmin+collector"})


vegan_dictionary = tag_dictionary(rows, "is_vegan")
vegetarian_dictionary = tag_dictionary(rows, "is_vegetarian")
rows["dict_vegan"] = rows["dish_key"].map(vegan_dictionary)
rows["dict_veg"] = rows["dish_key"].map(vegetarian_dictionary)
rows["v1_vegan"] = label_without_tags(rows, "vegan")
rows["lab_vegan"] = rows["is_vegan"].astype("float")
rows["lab_vegan_all"] = is_true(rows["is_vegan"]).astype(float)
rows["lab_tagged"] = rows["is_vegan"].notna()


def summarise(frame: pd.DataFrame, keys: list[str]) -> pd.DataFrame:
    return frame.groupby(keys).agg(
        rows=("dish_name", "size"),
        vegan_label_over_all=("lab_vegan_all", "mean"),
        tag_coverage=("lab_tagged", "mean"),
        vegan_label_over_tagged=("lab_vegan", "mean"),
        vegan_dictionary=("dict_vegan", "mean"),
        dict_coverage=("dict_vegan", lambda values: values.notna().mean()),
        vegan_v1_label=("v1_vegan", "mean"),
        v1_label_coverage=("v1_vegan", lambda values: values.notna().mean()),
        veg_dictionary=("dict_veg", "mean")).round(3)


print("== by source x AY (all halls)")
all_halls = summarise(rows, ["feed", "ay"])
print(all_halls.to_string())
print("\n== Arrillaga only, by source x AY")
arrillaga = summarise(rows[rows["hall"] == "Arrillaga"], ["feed", "ay"])
print(arrillaga.to_string())
print("\n== Stanfood by AY, halls present all years (excl EVGR)")
stanfood = rows[(rows["source"] == "stanfood") & (rows["hall"] != "EVGR")]
print(summarise(stanfood, ["ay"]).to_string())
print("\n== Stanfood: dishes with zero tags (is_vegan NA) by AY and their dictionary vegan share")
print(stanfood.groupby(["ay", "lab_tagged"]).agg(rows=("dish_name", "size"), dict_vegan=("dict_vegan", "mean")).round(3).to_string())
by_year = pd.concat([all_halls.reset_index().assign(scope="all halls"), arrillaga.reset_index().assign(scope="Arrillaga")])
by_year.to_csv(chart_data / "plant_share_by_source_year.csv", index=False)

# ---- Overlap windows. `menu` keeps one source per service, so Stanfood's rows for services an
# official source also lists are only in source_rows.
con = connect()
stanfood_rows = con.execute("""
    SELECT DISTINCT strftime(date, '%Y-%m-%d') AS date, hall, meal, dish_key,
           coalesce(is_vegan, false)::DOUBLE AS sf_vegan,
           coalesce(is_vegan OR is_vegetarian OR is_gluten_free OR is_halal, false) AS sf_tagged
    FROM source_rows
    WHERE source = 'stanfood' AND NOT is_placeholder(dish_key)
      AND (date BETWEEN DATE '2024-03-27' AND DATE '2024-12-12' OR date BETWEEN DATE '2026-09-15' AND DATE '2026-11-01')
    ORDER BY ALL""").df()
con.close()
stanfood_rows["dict_vegan"] = stanfood_rows["dish_key"].map(vegan_dictionary)


def overlap(name: str, stanfood_side: pd.DataFrame, official_side: pd.DataFrame) -> dict:
    """Compare the two sides on the services (date, hall, meal) both of them list."""
    keys = ["date", "hall", "meal"]
    shared = stanfood_side[keys].drop_duplicates().merge(official_side[keys].drop_duplicates(), on=keys)
    stanfood_part = stanfood_side.merge(shared, on=keys)
    official_part = official_side.merge(shared, on=keys)
    result = {
        "window": name, "services": len(shared), "official_rows": len(official_part), "stanfood_rows": len(stanfood_part),
        "official_vegan_share": round(official_part["lab_vegan_all"].mean(), 3),
        "stanfood_vegan_share_all": round(stanfood_part["sf_vegan"].mean(), 3),
        "stanfood_tag_coverage": round(stanfood_part["sf_tagged"].mean(), 3),
        "stanfood_vegan_share_tagged": round(stanfood_part[stanfood_part["sf_tagged"]]["sf_vegan"].mean(), 3),
        "dict_vegan_stanfood": round(stanfood_part["dict_vegan"].mean(), 3),
        "dict_vegan_official": round(official_part["dict_vegan"].mean(), 3),
    }
    print(f"\n== overlap {name}: {result['services']} common services; Stanfood rows {result['stanfood_rows']}, "
          f"official rows {result['official_rows']}")
    print(f"  official vegan label share {result['official_vegan_share']:.3f} | Stanfood vegan tag share (all rows) "
          f"{result['stanfood_vegan_share_all']:.3f} | Stanfood tag coverage {result['stanfood_tag_coverage']:.3f} | "
          f"Stanfood vegan among tagged {result['stanfood_vegan_share_tagged']:.3f} | dictionary vegan: Stanfood rows "
          f"{result['dict_vegan_stanfood']:.3f} vs official rows {result['dict_vegan_official']:.3f}")
    return result


windows = [
    overlap("Arrillaga 2024-03-27..2024-12-12 (Stanfood vs entree_today)",
            stanfood_rows[(stanfood_rows["hall"] == "Arrillaga") & (stanfood_rows["date"] <= "2024-12-12")],
            rows[rows["source"] == "entree_today"]),
    overlap("all halls 2026-09-15..2026-11-01 (Stanfood vs neilmin+collector)",
            stanfood_rows[stanfood_rows["date"] >= "2026-09-15"],
            rows[(rows["feed"] == "neilmin+collector") & (rows["date"] <= "2026-11-01")]),
]
pd.DataFrame(windows).to_csv(chart_data / "plant_share_overlap_windows.csv", index=False)
