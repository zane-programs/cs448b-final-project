"""What did the halls serve on candidate holiday and event dates that they served at no other
time? A "one-off" dish is one whose every listing falls within 3 days. For each candidate date
range, prints the one-off dishes listed in it, with how many halls, which dates and which halls.

    uv run tools/experiments/dishes/05c_event_dates.py

Ported from analysis/dishes/05c_event_dates.py (old table). Change of method: rows are the v1
default scope (which, like the old script's choice, keeps services whose schedule is unknown).
The candidate dates are the old script's, unchanged.
"""
import pandas as pd

from common import load

rows = load()
span = rows.groupby("dish_key")["dt"].agg(["min", "max"])
one_off = set(span[(span["max"] - span["min"]).dt.days <= 3].index)
rows["one_off"] = rows["dish_key"].isin(one_off)

# label -> (first date, last date), inclusive
CANDIDATES = {
    "Lunar New Year 2025": ("2025-01-27", "2025-01-31"), "Lunar New Year 2026": ("2026-02-15", "2026-02-19"),
    "Lunar New Year 2024": ("2024-02-08", "2024-02-12"), "Mardi Gras 2025": ("2025-03-03", "2025-03-05"),
    "Mardi Gras 2026": ("2026-02-16", "2026-02-18"), "Pi Day 2025": ("2025-03-13", "2025-03-14"),
    "Pi Day 2026": ("2026-03-12", "2026-03-13"), "Super Bowl 2026 (Levi's)": ("2026-02-08", "2026-02-08"),
    "Big Game 2024": ("2024-11-22", "2024-11-23"), "Big Game 2025": ("2025-11-21", "2025-11-22"),
    "Halloween 2024": ("2024-10-31", "2024-10-31"), "Halloween 2025": ("2025-10-31", "2025-10-31"),
    "Dia de Muertos 2024": ("2024-10-31", "2024-11-02"), "Dia de Muertos 2025": ("2025-10-30", "2025-11-02"),
    "Diwali 2025": ("2025-10-16", "2025-10-24"), "Juneteenth 2025": ("2025-06-18", "2025-06-20"),
    "Juneteenth 2026": ("2026-06-18", "2026-06-23"), "MLK 2025": ("2025-01-20", "2025-01-20"),
    "MLK 2026": ("2026-01-19", "2026-01-19"), "Black History Month 2025": ("2025-02-01", "2025-02-28"),
    "Easter 2025": ("2025-04-20", "2025-04-20"), "Easter 2026": ("2026-04-05", "2026-04-05"),
    "Valentines 2025": ("2025-02-14", "2025-02-14"), "Valentines 2026": ("2026-02-13", "2026-02-14"),
    "Indigenous Peoples Day 2025": ("2025-10-13", "2025-10-13"), "Ramadan/Eid 2025": ("2025-03-28", "2025-03-31"),
    "Eid 2026": ("2026-03-19", "2026-03-21"), "Nowruz 2025": ("2025-03-19", "2025-03-21"),
    "Nowruz 2026": ("2026-03-19", "2026-03-21"), "Hispanic Heritage 2025": ("2025-09-15", "2025-09-19"),
    "Cinco 2026": ("2026-05-04", "2026-05-07"), "Spring Faire 2025": ("2025-05-15", "2025-05-15"),
    "Spring Faire 2024": ("2024-05-16", "2024-05-16"), "Student appreciation 2024-12-05": ("2024-12-05", "2024-12-05"),
    "Thanksgiving 2024 (stanfood)": ("2024-11-26", "2024-11-28"), "Easter 2024": ("2024-03-31", "2024-03-31"),
    "2024-06-06": ("2024-06-06", "2024-06-06"), "2024-06-11": ("2024-06-11", "2024-06-11"),
    "2025-02-21": ("2025-02-21", "2025-02-21"), "Juneteenth 2026?": ("2026-06-23", "2026-06-23"),
}
for label, (first, last) in CANDIDATES.items():
    in_range = rows[(rows["dt"] >= first) & (rows["dt"] <= last) & rows["one_off"]]
    dishes = in_range.groupby("dish_key").agg(
        halls=("hall", "nunique"),
        dates=("dt", lambda days: ",".join(sorted(set(days.dt.strftime("%m-%d"))))),
        hall_list=("hall", lambda halls: ",".join(sorted(set(hall[:6] for hall in halls)))),
    ).sort_values("halls", ascending=False, kind="stable")
    print(f"\n## {label} [{first}..{last}] one-off dishes={len(dishes)}")
    if len(dishes):
        print("   " + " || ".join(f"{key} ({dish.halls}h {dish.dates} {dish.hall_list})"
                                  for key, dish in dishes.head(14).iterrows()))
