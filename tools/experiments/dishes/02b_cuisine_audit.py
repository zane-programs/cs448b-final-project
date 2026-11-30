"""Does the cuisine classifier hold up, and do the hall cuisine "identities" survive other ways
of counting? Prints a random sample of rotating lunch and dinner rows with their cuisine (to
check by eye), the cuisine share by hall counting each dish once per hall, the same share inside
single-source windows, and the dishes behind each hall's strongest cuisine.

    uv run tools/experiments/dishes/02_cuisine.py           # first: writes the rows it reads
    uv run tools/experiments/dishes/02b_cuisine_audit.py

Ported from analysis/dishes/02b_cuisine_audit.py (old table). Changes of method: "rotating" is
not is_always_on (see 02_cuisine.py); the single-source windows are Stanfood in academic years
2024 and 2025 and the official site from 2026-09-15 (neilmin and collector, source_tier 1). The
random sample is drawn with the old seed, but from different rows, so it shows other dishes.
"""
import pandas as pd

from common import OUT

pd.set_option("display.width", 250)
pd.set_option("display.max_rows", 200)

path = OUT / "_dishes_with_cuisine.parquet"
if not path.exists():
    raise SystemExit(f"{path} is missing: run 02_cuisine.py first")
rows = pd.read_parquet(path)

rotating = rows[rows["meal"].isin(["Lunch", "Dinner"]) & ~rows["is_always_on"]]
print("Random sample of 80 rotating lunch + dinner rows (each row equally likely, so frequent dishes show up more):")
print(rotating.sample(80, random_state=7)[["dish_key", "cuisine", "subcuisine"]].to_string())

named = rotating[~rotating["cuisine"].isin(["Generic staple/side", "Unclassified"])]
SHOWN = ["Mexican", "Indian/South Asian", "Chinese", "Japanese", "Korean", "American", "Italian",
         "Mediterranean/Middle Eastern", "Southeast Asian"]


def share_by_hall(frame: pd.DataFrame) -> pd.DataFrame:
    """Cuisine share of each hall's rows, for the cuisines in SHOWN (0 where a cuisine is absent)."""
    return pd.crosstab(frame["hall"], frame["cuisine"], normalize="index").reindex(columns=SHOWN, fill_value=0).round(3)


# Check 1: each dish counted once per hall, so one dish served every week cannot make a hall's identity.
distinct = named.drop_duplicates(["hall", "dish_key"])
print("\nCuisine share by hall, each distinct dish counted once per hall:")
print(share_by_hall(distinct).to_string())

# Check 2: inside one source and one period at a time.
windows = [
    ("Stanfood, ay 2024 (Aug 2024 to Jul 2025)", (named["source"] == "stanfood") & (named["ay"] == 2024)),
    ("Stanfood, ay 2025 (Aug 2025 to Jul 2026)", (named["source"] == "stanfood") & (named["ay"] == 2025)),
    ("official site from 2026-09-15", (named["source_tier"] == 1) & (named["dt"] >= "2026-09-15")),
]
for label, selected in windows:
    window = named[selected]
    print(f"\n{label}: n={len(window):,}")
    print(share_by_hall(window).to_string())

# What makes each hall's strongest cuisine.
for hall, cuisine in [("Stern", "Mexican"), ("Florence Moore", "Indian/South Asian"), ("Branner", "Indian/South Asian"),
                      ("Wilbur", "Chinese"), ("Wilbur", "Japanese"), ("Lakeside", "American"),
                      ("Arrillaga", "Mediterranean/Middle Eastern")]:
    dishes = named[(named["hall"] == hall) & (named["cuisine"] == cuisine)]
    print(f"\n{hall} / {cuisine}: {dishes['dish_key'].nunique()} distinct; most frequent:",
          dishes["dish_key"].value_counts().head(10).to_dict())

american = named[named["cuisine"] == "American"]
lakeside_american = american[american["hall"] == "Lakeside"]
print("\nLakeside American subcuisines:", lakeside_american["subcuisine"].value_counts(normalize=True).round(3).to_dict())
print("All halls' American subcuisines:", american["subcuisine"].value_counts(normalize=True).round(3).to_dict())
print("Southern/Cajun/BBQ share of named rows by hall:",
      named["subcuisine"].eq("Southern/Cajun/BBQ").groupby(named["hall"]).mean().round(3).to_dict())
