"""Do the dinner specials that R&DE announced in its PDF calendars appear on the menus?

For each announced special (hall, date range), the dish on that hall's menus in that range whose
name shares the most words (4 letters or more, a few common words left out) with the special.
Verdict: 'match' if 2 or more words are shared (or 1 when the special has 2 words or fewer),
'partial' if 1, 'absent' if none, 'no data' if the menu has no rows. Then prints the full dinner
list of a few event nights.

The specials are NeilMin's transcription of the PDFs (a file outside this repository, below) plus
rows transcribed by hand from two PDFs by the old experiment (listed in the code).

    uv run tools/experiments/dishes/05b_pdf_specials_check.py

Needs, outside the repository (read with extra_input(); see README.md here):
    external-datasets/NeilMin__better-stanford-dining-menu/recovered/gap_specials_from_pdfs.csv

Ported from analysis/dishes/05b_pdf_specials_check.py (old table). Change of method: the menu is
every row of the v1 `menu` view (the old script also took every row, valid or not, placeholders
included); v1 has no forecast menus, so a special is checked only against menus captured on or
after their day. Writes pdf_specials_check.csv to data/build/experiments/dishes/.
"""
import re

import pandas as pd

from common import OUT, extra_input, load

pd.set_option("display.width", 300)
pd.set_option("display.max_colwidth", 60)

specials = pd.read_csv(extra_input("external-datasets/NeilMin__better-stanford-dining-menu/recovered/gap_specials_from_pdfs.csv"))
# Transcribed by the old experiment from 2025-12_Dining_Hall_Specials_Calendar_Dec_1-12.pdf and
# 2026-10_..._Oct26_Nov6.pdf: (first date, last date, hall, special), all at dinner.
TRANSCRIBED = [
    ("2025-12-01", "2025-12-05", "Arrillaga", "Beef Nihari, Naan Bread, Basmati Rice"),
    ("2025-12-01", "2025-12-05", "Stern", "Pollo Saltado"),
    ("2025-12-01", "2025-12-05", "Wilbur", "Wil'Burger - Cheddar, Burger Sauce, Onion Rings"),
    ("2025-12-01", "2025-12-05", "Gerhard Casper", "Potato Dorado Tacos with Cilantro Avocado Crema"),
    ("2025-12-01", "2025-12-05", "Florence Moore", "Hoisin Braised Pork, Vietnamese Herb Salad"),
    ("2025-12-01", "2025-12-05", "Lakeside", "Lemon Pepper Chicken Wings"),
    ("2025-12-01", "2025-12-05", "Ricker", "Kalua Pork Sliders with Hurricane Fries; Hot Honey Fried Chickenless Sandwich"),
    ("2025-12-01", "2025-12-05", "Branner", "Roasted Rosemary Dijon Mustard Rubbed Chicken with Corn Squash Succotash"),
    ("2025-12-08", "2025-12-10", "Arrillaga", "Tuna Poke"),
    ("2025-12-08", "2025-12-10", "Stern", "Seared Polenta Cakes with Roasted Red Bell Pepper Puree"),
    ("2025-12-08", "2025-12-10", "Wilbur", "Filipino BBQ Chicken Skewers with Garlic Rice and Pickled Papaya"),
    ("2025-12-08", "2025-12-10", "Gerhard Casper", "Chicken ala King and Buttered Biscuit"),
    ("2025-12-08", "2025-12-10", "Florence Moore", "Indonesian Laksa, Tofu Puffs, Crispy Shallots"),
    ("2025-12-08", "2025-12-10", "Lakeside", "Poul Nan Sos Creole Stewed Chicken with Spinach Rice"),
    ("2025-12-08", "2025-12-10", "Ricker", "Grilled NY Strip Sandwich Truffle Chips; Crispy Shitake Bacon Sandwich"),
    ("2025-12-08", "2025-12-10", "Branner", "Lemongrass Chicken Bun Bowl"),
    ("2026-10-26", "2026-10-30", "Stern", "Quesadilla Bar"),
    ("2026-10-29", "2026-10-29", "Stern", "Dia de Muertos Dinner"),
    ("2026-10-26", "2026-10-30", "Arrillaga", "Honey Citrus Glazed Pork Belly"),
    ("2026-10-26", "2026-10-30", "Wilbur", "Tomato Soup with Grilled Cheese"),
    ("2026-10-26", "2026-10-30", "Gerhard Casper", "Mujadara with Tahini Yogurt Sauce"),
    ("2026-10-26", "2026-10-30", "Florence Moore", "Street Tacos Beef or Chicken"),
    ("2026-10-26", "2026-10-30", "Lakeside", "Fried Oyster Po Boy"),
    ("2026-10-26", "2026-10-30", "Ricker", "Jook Toppings Station"),
    ("2026-10-26", "2026-10-30", "Branner", "Wendy's Pork Posole"),
    ("2026-11-02", "2026-11-06", "Stern", "Posole"),
    ("2026-11-02", "2026-11-06", "Arrillaga", "Sweet And Sour Braised Chicken"),
    ("2026-11-02", "2026-11-06", "Wilbur", "Champurrado with Pan Dulce"),
    ("2026-11-02", "2026-11-06", "Gerhard Casper", "Cheesy Ramen with Chili Crisp and Egg"),
    ("2026-11-02", "2026-11-06", "Florence Moore", "Miso-Sesame Soba Noodles"),
    ("2026-11-04", "2026-11-05", "Florence Moore", "Diwali Dinner"),
    ("2026-11-02", "2026-11-06", "Lakeside", "Boudin Bombs"),
    ("2026-11-02", "2026-11-06", "Ricker", "Loaded Pastrami Fries"),
    ("2026-11-02", "2026-11-06", "Branner", "Marry Me Potato Gnocchi Sauteed Kale"),
]
transcribed = pd.DataFrame([(first, last, hall, "Dinner", special) for first, last, hall, special in TRANSCRIBED],
                           columns=["date_from", "date_to", "hall", "meal", "special"])
specials = pd.concat([specials[["date_from", "date_to", "hall", "meal", "special"]], transcribed], ignore_index=True)
# Leave out notes in parentheses, rows for every hall, and rows naming several halls.
specials = specials[~specials["special"].str.startswith("(") & specials["hall"].ne("ALL")
                    & ~specials["hall"].str.contains(";")]

rows = load(where="true")
rows["day"] = rows["dt"].dt.strftime("%Y-%m-%d")
COMMON_WORDS = set("with and the or of in on from bar station sauce rice dinner fresh style served dish".split())


def words(text: str) -> set[str]:
    """Words of 4 letters or more, lower-cased, without COMMON_WORDS."""
    return {word for word in re.findall(r"[a-z]{4,}", text.lower().replace("’", "'")) if word not in COMMON_WORDS}


results = []
for _, special in specials.iterrows():
    menu_rows = rows[(rows["hall"] == special["hall"]) & (rows["day"] >= special["date_from"])
                     & (rows["day"] <= special["date_to"])]
    special_words = words(special["special"])
    if menu_rows.empty:
        results.append({**special, "n_menu_rows": 0, "best": "", "overlap": 0, "verdict": "no data"})
        continue
    shared = menu_rows["dish_key"].drop_duplicates().map(lambda key: len(special_words & words(key)))
    best = menu_rows.loc[shared.idxmax(), "dish_key"]
    overlap = int(shared.max())
    best_rows = menu_rows[menu_rows["dish_key"] == best]
    if overlap >= 2 or (overlap == 1 and len(special_words) <= 2):
        verdict = "match"
    elif overlap == 1:
        verdict = "partial"
    else:
        verdict = "absent"
    results.append({**special, "n_menu_rows": len(menu_rows), "best": best, "overlap": overlap,
                    "best_dates": ",".join(day[5:] for day in sorted(best_rows["day"].unique())),
                    "best_meals": ",".join(sorted(best_rows["meal"].unique())),
                    "src": menu_rows["source"].mode()[0], "verdict": verdict})

checked = pd.DataFrame(results)
print(checked[["date_from", "hall", "special", "src", "best", "overlap", "best_dates", "best_meals", "verdict"]].to_string())
print("\nverdicts:", checked["verdict"].value_counts().to_dict())
checked.to_csv(OUT / "pdf_specials_check.csv", index=False)

# Full dinner lists of some event nights (Dia de Muertos at Stern, Diwali at Florence Moore, ...).
for hall, day in [("Stern", "2026-10-29"), ("Florence Moore", "2026-11-04"), ("Florence Moore", "2026-11-05"),
                  ("Arrillaga", "2024-11-28"), ("Arrillaga", "2024-11-21"), ("Florence Moore", "2025-11-20"),
                  ("Stern", "2025-05-08"), ("Wilbur", "2025-05-22")]:
    dinner = rows[(rows["hall"] == hall) & (rows["day"] == day) & (rows["meal"] == "Dinner")]
    print(f"\n{hall} {day} dinner ({', '.join(dinner['source'].unique())}):", " | ".join(dinner["dish_key"]))
print(f"\nwrote {OUT / 'pdf_specials_check.csv'}")
