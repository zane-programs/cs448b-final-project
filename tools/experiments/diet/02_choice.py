"""How much real choice does each restriction leave at a meal?

For every official fall 2026 service: how many rotating entrees, entrees of any kind, and items a
student with each restriction (vegan, gluten-free + dairy-free, nut-free, ...) can take. Then the
"desert" share (one rotating option or fewer), by hall, meal and weekday, and the lunches and
dinners with no suitable entree at all, standing staples included.

    uv run tools/experiments/diet/02_choice.py

Writes to data/build/experiments/diet/: service_counts_official2026.csv,
summary_combo_lunchdinner.csv, and chart_data/diet_desert_calendar.csv,
chart_data/options_by_restriction_hall_meal.csv.

Ported from analysis/diet/02_choice.py (old table). Same entree rule, standing threshold and
restriction flags (common.py). Changes of method: services are the v1 default scope
(in_default_scope) instead of service_validity == 'ok'; the halal era is read from the data (days
on which the site published the tag) instead of a fixed end date; "ingredient-checked" vegan uses
det_vegan instead of inferred_vegan. The old script also wrote the dish-level rows to /tmp for
02c and 08; those scripts now rebuild them with common.official_2026_rows().
"""
import pandas as pd

from experiments.diet.common import COMBOS, HALAL_COMBOS, official_2026_rows, out_dir, service_counts

pd.set_option("display.width", 250)
out = out_dir("diet")
chart_data = out_dir("diet", "chart_data")

rows = official_2026_rows()
services = service_counts(rows)
services.to_csv(out / "service_counts_official2026.csv", index=False)

outside_break = services[~services["in_break"]]
items = rows[rows["role"] != "placeholder"]
standing = rows[rows["entree_kind"] == "standing"]
print("services", len(services), "outside the break", len(outside_break), "dates", outside_break["date"].nunique(),
      outside_break["date"].min(), outside_break["date"].max())
print("halal era: last date with the tag", rows.loc[rows["halal_era"], "date"].max())
print("rule check: role share of non-placeholder rows")
print(items["role"].value_counts(normalize=True).round(3).to_dict())
print("standing staples by hall/meal (entrees at >= 30% of services):")
print(standing.groupby(["hall", "meal"])["dish_name"].unique().apply(lambda names: "; ".join(sorted(names))).to_string())

lunch_dinner = outside_break[outside_break["meal"].isin(["Lunch", "Dinner"])]


def halal_scope(frame: pd.DataFrame, combo: str) -> pd.DataFrame:
    """Halal counts only exist while the tag was published; other combos use every service."""
    return frame[frame["halal_era"]] if combo in HALAL_COMBOS else frame


print("\n== Lunch+Dinner, median options per service (rotating entrees / all entrees / all items)")
summary_rows = []
for combo, label in COMBOS.items():
    scope = halal_scope(lunch_dinner, combo)
    rotating, all_entrees, all_items = scope["rot_" + combo], scope["all_" + combo], scope["items_" + combo]
    summary_rows.append({
        "combo": combo, "label": label, "n_serv": len(scope),
        "med_rot": rotating.median(), "mean_rot": round(rotating.mean(), 2),
        "med_all_entree": all_entrees.median(), "med_items": all_items.median(),
        "share_rot_le1": round((rotating <= 1).mean(), 3), "share_rot_0": round((rotating == 0).mean(), 3),
        "share_all_le1": round((all_entrees <= 1).mean(), 3),
        "share_all_0": round((all_entrees == 0).mean(), 3),  # new column: no suitable entree at all
    })
summary = pd.DataFrame(summary_rows)
print(summary.to_string())
summary.to_csv(out / "summary_combo_lunchdinner.csv", index=False)

print("\n== desert share (rotating entrees <= 1) by hall, lunch+dinner")
for combo in ["vegan", "gf_df", "vegan_gf", "vegetarian", "top9_free"]:
    by_hall = (lunch_dinner.assign(desert=lunch_dinner["rot_" + combo] <= 1).groupby("hall")
               .agg(n=("desert", "size"), desert=("desert", "mean"), med=("rot_" + combo, "median")))
    print(combo)
    print(by_hall.round(2).T.to_string())

print("\n== by meal (all halls)")
for combo in ["vegan", "gf_df", "vegan_gf"]:
    by_meal = (outside_break.assign(desert=outside_break["rot_" + combo] <= 1).groupby("meal")
               .agg(n=("desert", "size"), desert=("desert", "mean"), med=("rot_" + combo, "median"),
                    med_any=("rot_any", "median")))
    print(combo, by_meal.round(2).to_dict("index"))

print("\n== by weekday (lunch+dinner)")
for combo in ["vegan", "gf_df"]:
    by_weekday = (lunch_dinner.assign(desert=lunch_dinner["rot_" + combo] <= 1).groupby("weekday")
                  .agg(n=("desert", "size"), desert=("desert", "mean"), med=("rot_" + combo, "median")))
    print(combo, by_weekday.round(2).to_dict("index"))

print("\n== hall x meal median rotating vegan / gf_df / any")
print(outside_break.pivot_table(index="hall", columns="meal", aggfunc="median",
                                values=["rot_any", "rot_vegan", "rot_gf_df", "rot_vegetarian"]).to_string())

# Desert meals: is there a fallback (a standing vegan entree such as a daily pasta)?
vegan_deserts = lunch_dinner[lunch_dinner["rot_vegan"] <= 1]
print("\nvegan desert L/D services", len(vegan_deserts), "of", len(lunch_dinner),
      "; of these with >= 1 standing vegan entree:", round((vegan_deserts["all_vegan"] > vegan_deserts["rot_vegan"]).mean(), 3),
      "; with 0 vegan entrees of any kind:", int((vegan_deserts["all_vegan"] == 0).sum()))
no_vegan = lunch_dinner[lunch_dinner["all_vegan"] == 0]
print("L/D services with zero vegan entrees at all (incl. standing):", len(no_vegan))
print(no_vegan[["date", "hall", "meal", "n_items", "n_entree", "items_vegan"]].to_string())
no_gf_df = lunch_dinner[lunch_dinner["all_gf_df"] == 0]
print("L/D services with zero GF+DF entrees at all:", len(no_gf_df))
print(no_gf_df[["date", "hall", "meal", "n_items", "n_entree", "items_gf_df"]].head(30).to_string())

# Chart-ready table: every service (break flagged), with the counts and the desert flags.
calendar = services[["date", "weekday", "hall", "meal", "in_break", "n_items", "n_entree", "n_rotating", "rot_vegan",
                     "all_vegan", "rot_vegetarian", "rot_gluten_free", "rot_gf_df", "all_gf_df", "rot_vegan_gf",
                     "rot_top9_free"]].copy()
calendar["vegan_desert"] = calendar["rot_vegan"] <= 1
calendar["gfdf_desert"] = calendar["rot_gf_df"] <= 1
calendar.sort_values(["date", "hall", "meal"]).to_csv(chart_data / "diet_desert_calendar.csv", index=False)

# Chart-ready table: the distribution of rotating options per restriction, hall and meal.
distribution = []
for combo, label in COMBOS.items():
    for (hall, meal), group in outside_break.groupby(["hall", "meal"]):
        group = halal_scope(group, combo)
        if len(group) == 0:
            continue
        rotating = group["rot_" + combo]
        distribution.append({
            "combo": combo, "combo_label": label, "hall": hall, "meal": meal, "n_services": len(group),
            "rot_mean": round(rotating.mean(), 2), "rot_p10": rotating.quantile(0.1), "rot_median": rotating.median(),
            "rot_p90": rotating.quantile(0.9),
            "share_le1": round((rotating <= 1).mean(), 3), "share_zero": round((rotating == 0).mean(), 3),
            "all_entree_median": group["all_" + combo].median(), "all_items_median": group["items_" + combo].median(),
            "rot_any_median": group["rot_any"].median(),
            "share_of_rotating": round(rotating.sum() / max(group["rot_any"].sum(), 1), 3),
            **{f"n_{k}": int((rotating == k).sum()) for k in range(0, 6)}, "n_6plus": int((rotating >= 6).sum()),
        })
pd.DataFrame(distribution).to_csv(chart_data / "options_by_restriction_hall_meal.csv", index=False)
print(f"\nwrote {out / 'service_counts_official2026.csv'}, {out / 'summary_combo_lunchdinner.csv'}, "
      f"{chart_data / 'diet_desert_calendar.csv'}, {chart_data / 'options_by_restriction_hall_meal.csv'}")
