"""Writes chart-ready tables (no charts):
  - dish_search_rows.csv, dish_search_index.csv, dish_search_monthly.csv: every listing of the
    300 most-listed named rotating dishes, an index of them, and their rows per month;
  - event_examples.csv: a hand-curated list of special-occasion menus, with a check of how many
    of its example dishes the v1 menu lists on that date;
  - stanfood_tag_coverage_monthly.csv: the share of Stanfood's lunch and dinner rows that carry
    any published diet tag, by month.

    uv run tools/experiments/dishes/02_cuisine.py      # first: writes the rows it reads
    uv run tools/experiments/dishes/09_chart_data.py

Ported from analysis/dishes/09_chart_data.py (old table). Changes of method:
  - "Rotating" means not is_always_on (see 02_cuisine.py); a dish is left out of the search set
    when 30% or more of its rows are always-on, as before with the old staple flag.
  - The event list is the old experiment's, unchanged; its `verification` column is the old
    experiment's note. Added: `examples_listed_in_v1`, how many of the example dishes (split at
    ';') the v1 menu lists on that date under exactly that name. Examples written in shorthand
    ("peach/berry/pineapple syrups") cannot match, so a low count is not by itself a miss.
  - Stanfood's rows come from common.source_rows_in_scope(); "any tag" is any of the published
    vegetarian, vegan, gluten-free or halal tags (the old diet_flags column, dropped in v1).
All files go to data/build/experiments/dishes/chart_data/.
"""
import re

import pandas as pd

from common import CHART_DATA, OUT, any_published_tag, is_true, source_rows_in_scope
from cuisine import classify

pd.set_option("display.width", 250)

path = OUT / "_dishes_with_cuisine.parquet"
if not path.exists():
    raise SystemExit(f"{path} is missing: run 02_cuisine.py first")
rows = pd.read_parquet(path)
rows["day"] = rows["dt"].dt.strftime("%Y-%m-%d")

# ---- dish search: the 300 most-listed named rotating dishes
# Station items and generic sides, by name.
GENERIC = re.compile(
    r"of the day|composed salad|craveable grains|flavor forward legumes|grilled vegan|vegetable board|"
    r"seasonal (?:steamed|roasted) vegetables|handmade pizza|^pasta$|sauce$|performance bar|station|bar$|rolls?$|"
    r"bun$|rice$|tortilla$|dressing$|syrup$")
candidates = rows[rows["cuisine"].ne("Generic staple/side") & ~rows["dish_key"].str.contains(GENERIC)]
always_on_share = candidates.groupby("dish_key")["is_always_on"].mean()
# Rank by distinct (date, hall) listings, so a dish at lunch and dinner the same day counts once.
listings = candidates[["dish_key", "date", "hall"]].drop_duplicates().groupby("dish_key").size()
rotating = listings[always_on_share.reindex(listings.index) < 0.3]
chosen = rotating.sort_values(ascending=False, kind="stable").head(300).index

search_rows = rows[rows["dish_key"].isin(chosen)].sort_values(["dish_key", "date", "hall", "meal"])
search_rows[["dish_key", "day", "hall", "meal", "source"]].rename(columns={"day": "date"}).to_csv(
    CHART_DATA / "dish_search_rows.csv", index=False)

index = search_rows.groupby("dish_key").agg(
    display=("dish_name", lambda names: names.mode()[0]),
    rows=("day", "size"), n_dates=("day", "nunique"), first=("day", "min"), last=("day", "max"),
    halls=("hall", lambda halls: ";".join(f"{hall}:{n}" for hall, n in halls.value_counts().items())))
index["cuisine"] = [classify(key)[0] for key in index.index]
index["subcuisine"] = [classify(key)[1] for key in index.index]
index = index.sort_values("rows", ascending=False, kind="stable")
index.to_csv(CHART_DATA / "dish_search_index.csv")
print(f"dish search: {len(search_rows):,} rows, {search_rows['dish_key'].nunique()} dishes")
print(index.head(30)[["display", "rows", "n_dates", "first", "last", "cuisine"]].to_string())

monthly = search_rows.groupby(["dish_key", "ym"]).size().rename("rows").reset_index()
monthly.to_csv(CHART_DATA / "dish_search_monthly.csv", index=False)

# ---- special-occasion menus, curated by the old experiment
# (date, occasion, halls, example dishes, how it was verified)
EVENTS = [
    ("2022-06-20", "Juneteenth (observed Mon)", "Arrillaga", "black eyed pea salad; buttermilk hush-puppies; fried green tomato; sautéed collard greens; eggplant jambalaya", "date match only"),
    ("2022-11-24", "Thanksgiving", "Arrillaga", "brown sugar brined turkey; candied yams with pumpkin seeds; cornbread dressing; cranberry relish", "date match only"),
    ("2023-03-17", "St. Patrick's Day", "Arrillaga", "braised corned beef; colcannon soup", "date match only"),
    ("2023-09-21", "Central American Independence / Hispanic Heritage Month", "Arrillaga", "gallo pinto; güisquil en salsa; fresco de chan; ensalada de palta; tres leches cake", "date match only"),
    ("2023-11-10", "Native American Heritage Month", "Arrillaga", "three sisters dish; blue corn mush bowl; roasted salmon with potlatch seasoning; sauteed dandelion greens; wild rice saute", "date match only"),
    ("2024-01-15", "MLK Day", "Arrillaga", "black-eyed pea chow chow; gluten-free cornbread; peach cobbler; sweet potato pie", "date match only"),
    ("2024-03-31", "Easter brunch", "Arrillaga;Florence Moore;Gerhard Casper;Stern;Wilbur", "fruit tarts; peach/berry/pineapple syrups; apple cider; mushroom quiche; carrot cake", "date match only"),
    ("2024-04-22", "Passover (began evening 4/22)", "9 halls", "matzo broth (4/22-4/23, all 9 halls)", "date match only"),
    ("2024-05-16", "Spring Faire (PDF: all dining halls)", "8 halls", "ube tres leches; strawberry lychee milk with sago; ping gai Laotian grilled chicken; loukamades; panna cotta & cannoli; prawn scampi cacio e pepe", "R&DE May 2024 events PDF"),
    ("2024-10-14", "Indigenous Peoples' Day", "6 halls", "three sisters dish; blue corn fritter; corn fritter; roasted salmon with potlatch seasoning; sauteed dandelion greens; wild blackberry tea", "date match only"),
    ("2024-10-31", "Día de Muertos", "Stern", "calabaza en tacha; tamal dulce de chocolate; mole coloradito del istmo; coctel de camarón acapulqueño; pescado adobado costeño", "date match only"),
    ("2024-11-07", "Diwali", "1 hall", "diwali condiments; gulab jamun", "date match only (Diwali 2024 = Oct 31-Nov 1)"),
    ("2024-11-28", "Thanksgiving", "Arrillaga", "citrus brined roasted turkey; plant-forward wellington; maple glazed yams with marshmallows; brioche stuffing; cranberry relish", "date match only"),
    ("2025-01-30", "Lunar New Year (1/29)", "Wilbur", "roasted suckling pig; siu mai; shrimp dumplings; buddha's delight dumplings; sticky rice wrapped in lotus leaf & pork", "date match only"),
    ("2025-03-17", "St. Patrick's Day", "8 halls", "corned beef; shamrock shake & mint ice cream; pretzel with pimento cheese sauce", "date match only"),
    ("2025-03-30", "Eid al-Fitr", "Arrillaga;Lakeside", "knafeh; maamoul date-filled cookies; om ali", "date match only"),
    ("2025-05-08", "Cinco de Mayo with guest chef Iliana de la Vega", "Stern", "tacos de carne asada; tacos de jamaica y hongos; ceviche; fresas y plátanos con crema; agua fresca de jamaica", "R&DE May 2025 calendar PDF (exact dish match)"),
    ("2025-05-15", "Spring Faire", "Stern;Lakeside;Gerhard Casper", "churros with dulce de leche; mole manchamanteles; jerk pork belly with roti; Laotian grilled chicken & pad see ew; mie goreng", "R&DE May 2025 calendar PDF"),
    ("2025-05-22", "AAPI Celebration", "Wilbur", "char siu pork; okonomiyaki; tteokbokki; bun cha with pork", "R&DE May 2025 calendar PDF (exact dish match)"),
    ("2025-11-20", "Traditional Thanksgiving Dinner (all halls)", "all open halls", "citrus brined roasted turkey; jackfruit wellington; maple glazed yams with marshmallows; brioche stuffing; cranberry orange relish", "R&DE Nov 17-28 2025 specials PDF"),
    ("2026-03-17", "St. Patrick's Day", "6 halls", "braised corned beef; corned beef", "date match only"),
    ("2026-04-02", "Passover (4/1-4/9)", "1 hall", "chicken matzo soup broth (4/2, 4/6, 4/8)", "date match only"),
    ("2026-06-23", "Juneteenth-style menu (4 days after 6/19)", "Florence Moore;Ricker;Stern", "sorrel punch; efo riro; ribs with jerked peach BBQ sauce; southern fried catfish nuggets; hot water cornbread", "date proximity only"),
    ("2026-11-05", "Diwali Dinner", "Florence Moore", "creamy butter chicken; paneer butter masala; masala dosa; samosa; dal makhani; ras malai", "R&DE Oct 26-Nov 6 2026 specials PDF"),
]
events = pd.DataFrame(EVENTS, columns=["date", "occasion", "halls", "example_dishes", "verification"])
names_by_day = rows.groupby("day")["dish_key"].agg(set)


def examples_listed(event) -> str:
    """'k of n': how many of the event's example dishes the v1 menu lists that day, by exact name."""
    examples = [example.strip().lower() for example in event["example_dishes"].split(";")]
    listed = names_by_day.get(event["date"], set())
    return f"{sum(example in listed for example in examples)} of {len(examples)}"


events["examples_listed_in_v1"] = events.apply(examples_listed, axis=1)
events.to_csv(CHART_DATA / "event_examples.csv", index=False)
print("\nCurated events, with how many example dishes v1 lists that day:")
print(events[["date", "occasion", "examples_listed_in_v1"]].to_string(index=False))

# ---- Stanfood tag coverage by month
stanfood = source_rows_in_scope(sources=["stanfood"])
stanfood = stanfood[stanfood["meal"].isin(["Lunch", "Dinner"])].copy()
first_listed = stanfood.groupby("dish_key")["dt"].min()
stanfood["dish_first_listed_from_2025_08"] = stanfood["dish_key"].map(first_listed) >= "2025-08-01"
stanfood["any_tag"] = any_published_tag(stanfood)
stanfood["vegan_tag"] = is_true(stanfood["is_vegan"])
coverage = stanfood.groupby("ym").agg(
    n=("dish_key", "size"),
    any_tag_pct=("any_tag", lambda tagged: round(100 * tagged.mean(), 1)),
    vegan_tag_pct=("vegan_tag", lambda tagged: round(100 * tagged.mean(), 1)),
    share_rows_new_dishes=("dish_first_listed_from_2025_08", lambda new: round(100 * new.mean(), 1)))
coverage.reset_index().to_csv(CHART_DATA / "stanfood_tag_coverage_monthly.csv", index=False)
print("\nStanfood tag coverage by month:")
print(coverage.to_string())
print(f"\nwrote dish_search_rows.csv, dish_search_index.csv, dish_search_monthly.csv, event_examples.csv, "
      f"stanfood_tag_coverage_monthly.csv to {CHART_DATA}")
