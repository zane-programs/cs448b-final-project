"""Which words in dish names rose or vanished between two academic years inside one source
(Stanfood, ay 2024 vs ay 2025), how a few words spread month by month, when "craveable grains"
reached each hall, and what changed on Arrillaga's lunch and dinner menus around 2026-01-29.

The unit for a word is a service (date, hall, meal) whose menu has at least one dish name
containing that word; shares are of all Stanfood services in the year.

    uv run tools/experiments/dishes/03b_tokens.py

Ported from analysis/dishes/03b_tokens.py (old table). Change of method: Stanfood's own rows come
from common.source_rows_in_scope() (the v1 default scope applied per source) instead of the old
service_validity == 'ok'. Academic years are numbered by their starting year (ay 2025 = AY25-26).
"""
import re

import numpy as np
import pandas as pd

from common import count_services, source_rows_in_scope

pd.set_option("display.width", 250)

stanfood = source_rows_in_scope(sources=["stanfood"])
STOP_WORDS = {"with", "and", "the", "of", "in", "a", "on"}
stanfood["words"] = stanfood["dish_key"].map(lambda key: set(re.findall(r"[a-z][a-z'\-]+", key)) - STOP_WORDS)


def word_share(frame: pd.DataFrame) -> tuple[pd.Series, int]:
    """(share of the frame's services that list each word at least once, number of services)."""
    n_services = count_services(frame)
    per_service = frame[["date", "hall", "meal", "words"]].explode("words").drop_duplicates()
    return per_service["words"].value_counts() / n_services, n_services


before, n_before = word_share(stanfood[stanfood["ay"] == 2024])
after, n_after = word_share(stanfood[stanfood["ay"] == 2025])
words = pd.concat([before.rename("ay2024"), after.rename("ay2025")], axis=1).fillna(0)
words["services_2024"] = (words["ay2024"] * n_before).round()
words["services_2025"] = (words["ay2025"] * n_after).round()
words = words[(words["services_2024"] + words["services_2025"]) >= 40]   # common enough to compare
# log2 of the ratio of shares; one service is added to each side so a word absent in one year
# gets a finite value.
words["log2_ratio"] = np.log2((words["ay2025"] + 1 / n_after) / (words["ay2024"] + 1 / n_before))
print(f"Stanfood services: ay 2024 = {n_before:,}, ay 2025 = {n_after:,}")

shown = words[["ay2024", "ay2025", "log2_ratio"]] * [100, 100, 1]   # shares as % of services
print("\nRISING words (Stanfood ay 2024 -> ay 2025), % of services:")
print(shown.sort_values("log2_ratio", ascending=False).head(35).round(2).to_string())
print("\nFALLING words:")
print(shown.sort_values("log2_ratio").head(35).round(2).to_string())

for word in ["craveable", "gochujang", "jackfruit", "tempeh", "beyond", "hot", "overnight", "chia", "pho"]:
    with_word = stanfood[stanfood["words"].map(lambda found: word in found)]
    if word == "craveable":
        print("\nfirst date per hall for 'craveable':",
              {hall: day.strftime("%Y-%m-%d") for hall, day in with_word.groupby("hall")["dt"].min().sort_values().items()})
    monthly = with_word[["ym", "date", "hall", "meal"]].drop_duplicates().groupby("ym").size()
    print(f"{word}: services per month", monthly.to_dict())

# What did "craveable grains" and "flavor forward legumes" replace? Arrillaga lunch + dinner,
# two months before 2026-01-29 against two months after: how often each dish is listed per service.
arrillaga = stanfood[(stanfood["hall"] == "Arrillaga") & stanfood["meal"].isin(["Lunch", "Dinner"])]
before_switch = arrillaga[(arrillaga["dt"] >= "2025-12-01") & (arrillaga["dt"] < "2026-01-29")]
after_switch = arrillaga[(arrillaga["dt"] >= "2026-01-29") & (arrillaga["dt"] < "2026-03-29")]


def per_service_rate(frame: pd.DataFrame) -> pd.Series:
    n_services = len(frame[["date", "meal"]].drop_duplicates())
    return frame["dish_key"].value_counts() / n_services


rates = pd.concat([per_service_rate(before_switch).rename("before"), per_service_rate(after_switch).rename("after")],
                  axis=1).fillna(0)
rates["change"] = rates["after"] - rates["before"]
print("\nArrillaga lunch + dinner, 2025-12-01 to 2026-01-28 vs 2026-01-29 to 03-28: largest drops")
print(rates.sort_values("change").head(12).round(2).to_string())
print("largest gains")
print(rates.sort_values("change", ascending=False).head(8).round(2).to_string())
