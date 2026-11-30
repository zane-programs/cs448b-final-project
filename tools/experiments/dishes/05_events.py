"""Which dates break the routine? Finds special occasions as rare dishes (listed on 4 dates or
fewer) that appear on the same date, especially in several halls at once, and probes holiday
word lists (Thanksgiving, Lunar New Year, Diwali ...) among dishes listed on 6 dates or fewer.

    uv run tools/experiments/dishes/05_events.py

Ported from analysis/dishes/05_events.py (old table). Changes of method: rows are the v1 default
scope; the old script dropped forecast menus after 2026-11-29 by hand, and v1 has none. The
number of dates per dish is counted inside that scope, as before (not dishes.n_dates, which
counts every kept row), because the rarity thresholds were set on this count.
Writes event_dates_all.csv to data/build/experiments/dishes/.
"""
import re

import pandas as pd

from common import OUT, load

pd.set_option("display.max_colwidth", 260)
pd.set_option("display.width", 400)

rows = load()
rows["n_dates"] = rows["dish_key"].map(rows.groupby("dish_key")["date"].nunique())
rare = rows[rows["n_dates"] <= 4]


def joined(values) -> str:
    return ",".join(sorted(set(values)))


# Per date and rare dish: how many halls list it.
per_dish = rare.groupby(["date", "dish_key"]).agg(
    halls=("hall", "nunique"), hall_list=("hall", joined), meals=("meal", joined)).reset_index()
halls_open = rows.groupby("date")["hall"].nunique().rename("halls_open")
events = per_dish.groupby("date").agg(
    n_rare=("dish_key", "size"),
    n_rare_multi=("halls", lambda halls: (halls >= 3).sum()),     # rare dishes in 3 halls or more
    max_halls=("halls", "max"),
    examples=("dish_key", lambda dishes: " | ".join(list(dishes)[:12])),
).join(halls_open)

print("rare dishes per date: median", events["n_rare"].median(), " 90th percentile", events["n_rare"].quantile(0.9))
print("\nDates with 3 or more halls open, most rare dishes shared by 3 or more halls first:")
print(events[events["halls_open"] >= 3].sort_values(["n_rare_multi", "n_rare"], ascending=False).head(45).to_string())
print("\nDates with fewer than 3 halls (Arrillaga-only years before 2024-03), most rare dishes first:")
print(events[events["halls_open"] < 3].sort_values("n_rare", ascending=False).head(15).to_string())
events.reset_index().to_csv(OUT / "event_dates_all.csv", index=False)

# Word lists for holidays, among dishes listed on 6 dates or fewer.
PROBES = {
    "thanksgiving": "turkey|stuffing|cranberr|pumpkin pie|green bean casserole|gravy",
    "lunar new year": "dumpling|longevity|nian gao|tang yuan|year cake|potsticker|lion|jiaozi|tteokguk|banh chung|whole fish",
    "diwali": "diwali|gulab|jalebi|ladoo|laddu|kheer|barfi|halwa|paneer",
    "dia de muertos": "pan de muerto|champurrado|tamale|mole|atole|calabaza en tacha|bebida caliente",
    "pi day": "\\bpie\\b|pi day",
    "st patricks": "shamrock|irish|corned beef|colcannon|soda bread|guinness",
    "mardi gras": "king cake|beignet|jambalaya|muffuletta",
    "passover/jewish": "matzo|brisket|kugel|latke|challah|hamantasch|rugelach|sufganiyot",
    "nowruz/persian": "shirin polo|ghormeh|sabzi|kuku|tahdig|persian|jeweled",
    "oktoberfest": "bratwurst|pretzel|schnitzel|sauerkraut|ratsherrenpfanne|spätzle|spaetzle|german",
    "juneteenth/soul": "red velvet|strawberry soda|hibiscus|juneteenth|red drink",
    "ramadan/eid": "eid|iftar|dates|harira|biryani",
    "cinco de mayo": "cinco|tres leches|churro|horchata|agua fresca",
    "native american heritage": "three sisters|fry bread|frybread|wild rice|indigenous",
}
for occasion, pattern in PROBES.items():
    hits = rows[rows["dish_key"].str.contains(re.compile(pattern)) & (rows["n_dates"] <= 6)]
    if hits.empty:
        print(f"\n[{occasion}] none")
        continue
    per_date = hits.groupby("date").agg(halls=("hall", "nunique"),
                                        dishes=("dish_key", lambda dishes: " | ".join(sorted(set(dishes))[:8])))
    print(f"\n[{occasion}]")
    print(per_date.sort_values("halls", ascending=False).head(8).to_string())
print(f"\nwrote {OUT / 'event_dates_all.csv'}")
