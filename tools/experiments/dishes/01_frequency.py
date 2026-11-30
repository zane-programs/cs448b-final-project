"""How concentrated is the dish universe? Head versus tail, dishes listed only once, the most
frequent dishes overall and per meal, each hall's always-on and rotating dinner dishes,
dishes served almost only at one hall, and how much merging near-duplicate spellings changes
the counts.

    uv run tools/experiments/dishes/01_frequency.py

Ported from analysis/dishes/01_frequency.py (old table). Changes of method:
  - Rows are the v1 default scope (shared.DEFAULT_SCOPE) instead of service_validity == 'ok'.
  - A hall's dinner "staples" are the v1 always-on dishes (is_always_on: listed in at least half
    of 20 or more services of that hall, term and meal) instead of "in at least half of the
    hall's dinners, all years pooled"; "rotating" is every other dish instead of "in under 25%".
  - The pipeline's dish_base_key is reported beside the two looser spellings (L1, L2).
  - "Official 2026" names are source_tier 1 rows from 2026-09-15 (neilmin and collector).
Writes dish_counts.csv (rows per dish_key) to data/build/experiments/dishes/.
"""
import pandas as pd

from common import OUT, count_services, load, norm_head, norm_name

pd.set_option("display.width", 250)

rows = load()
print(f"rows (default scope, no placeholders): {len(rows):,}   services: {count_services(rows):,}")

# ---- head and tail: how many rows each dish_key accounts for
counts = rows["dish_key"].value_counts()
total = counts.sum()
print(f"distinct dish_key: {len(counts):,}")
for top in [10, 50, 100, 300, 1000]:
    print(f"top {top} share of rows: {counts.head(top).sum() / total:.3f}")
listed_once = counts == 1
print(f"listed once: {listed_once.sum()} ({listed_once.mean():.3f} of keys, {listed_once.sum() / total:.4f} of rows)")
print(f"listed 5 times or fewer: {(counts <= 5).sum()} ({(counts <= 5).mean():.3f} of keys)")
cumulative_share = counts.cumsum() / total
for target in [0.5, 0.8, 0.9]:
    # The number of keys needed to reach the target share (the first key at or above it).
    print(f"keys for {target:.0%} of rows: {(cumulative_share < target).sum() + 1}")

print("\nTOP 40 overall")
print(counts.head(40).to_string())

# ---- per meal: the share of that meal's services that list the dish
for meal in ["Breakfast", "Lunch", "Dinner"]:
    meal_rows = rows[rows["meal"] == meal]
    n_services = count_services(meal_rows)
    print(f"\nTOP 15 {meal} (share of {n_services:,} services)")
    print((meal_rows["dish_key"].value_counts().head(15) / n_services).round(3).to_string())

# ---- per hall dinner: always-on dishes and the most frequent rotating ones
print("\nPer hall, dinner: always-on dishes (is_always_on) and the most frequent other (rotating) dishes")
dinners = rows[rows["meal"] == "Dinner"]
for hall, hall_rows in dinners.groupby("hall", sort=False):
    n_dinners = hall_rows["date"].nunique()
    always_on = hall_rows[hall_rows["is_always_on"]]["dish_key"].value_counts()
    rotating = hall_rows[~hall_rows["is_always_on"]]["dish_key"].value_counts()
    print(f"  {hall} (dinners: {n_dinners}): always-on: {list(always_on.index[:6])}")
    print(f"     top rotating: {list(rotating.index[:8])}")

# ---- dishes served (almost) only at one hall: at least 30 rows, at least 90% of them at one hall
by_hall = rows.groupby(["dish_key", "hall"]).size().rename("n").reset_index()
by_hall["total"] = by_hall["dish_key"].map(counts)
by_hall["share"] = by_hall["n"] / by_hall["total"]
exclusive = by_hall[(by_hall["total"] >= 30) & (by_hall["share"] >= 0.9)].sort_values("n", ascending=False)
print("\nHall-exclusive dishes (30 rows or more, 90% or more at one hall):")
for hall, hall_dishes in exclusive.groupby("hall"):
    print(f"  {hall}: {len(hall_dishes)}, e.g. {list(hall_dishes['dish_key'].head(8))}")

# ---- name lengths: some official scrapes cut names at 50 characters
key_length = rows["dish_key"].str.len()
print("\nlongest dish_key by source:", key_length.groupby(rows["source"]).max().to_dict())
print("rows whose dish_key is exactly 50 characters, by source:",
      (key_length == 50).groupby(rows["source"]).sum().to_dict())

# ---- near-duplicate spellings: how many keys merge under looser spellings
rows["L1"] = rows["dish_key"].map(norm_name)
rows["L2"] = rows["dish_key"].map(norm_head)
levels = [("dish_base_key", "pipeline: hall suffixes, NOT HALAL markers, accents, punctuation"),
          ("L1", "plus parentheticals, *notes*, plurals, stop words"),
          ("L2", "L1 plus dropping a 'with ...' tail")]
for level, description in levels:
    level_counts = rows[level].value_counts()
    cumulative = level_counts.cumsum() / level_counts.sum()
    print(f"\n{level} ({description}): distinct {len(level_counts):,} "
          f"({1 - len(level_counts) / len(counts):.3f} fewer than {len(counts):,}), "
          f"listed once {(level_counts == 1).sum()}, top-50 share {level_counts.head(50).sum() / level_counts.sum():.3f}, "
          f"keys for 80%: {(cumulative < 0.8).sum() + 1}")
    spellings = rows.groupby(level)["dish_key"].nunique().sort_values(ascending=False)
    merged = spellings[spellings > 1]
    print(f"  groups with more than one spelling: {len(merged)}, "
          f"share of rows in them {rows[level].isin(merged.index).mean():.3f}")
    for group in spellings.head(12).index:
        print(f"   [{group}] ->", rows[rows[level] == group]["dish_key"].value_counts().head(5).to_dict())

# ---- do the same names appear in different sources?
official_2026 = rows[(rows["source_tier"] == 1) & (rows["dt"] >= "2026-09-15")]
stanfood = rows[rows["source"] == "stanfood"]
entree = rows[rows["source"] == "entree_today"]
print()
for level in ["dish_key", "dish_base_key", "L1", "L2"]:
    official_names, stanfood_names, entree_names = set(official_2026[level]), set(stanfood[level]), set(entree[level])
    print(f"{level}: official 2026 names also in Stanfood {len(official_names & stanfood_names) / len(official_names):.3f} "
          f"(n={len(official_names)}); entree.today names also in Stanfood "
          f"{len(entree_names & stanfood_names) / len(entree_names):.3f} (n={len(entree_names)})")

counts.rename("rows").to_frame().to_csv(OUT / "dish_counts.csv")
print(f"\nwrote {OUT / 'dish_counts.csv'}")
