"""Does the menu bear out the chef's claim (Stanford Daily, 2025-11-10): "Last year we only did
[salmon] once every two weeks, whereas now we have it at least once a week"?

For three fall windows (2024, 2025, 2026) at Arrillaga and at all halls: the distinct days per
ISO week with a salmon-named dish, and the services with one. Fall 2024 and 2025 are read from
Stanfood only, so the two years come from one source; fall 2026 from the official site (neilmin,
collector). Then salmon services as a share of all Stanfood services in fall 2024 and 2025, and
Arrillaga's fall 2024 from entree.today.

    uv run tools/experiments/context/salmon_and_specials.py

Writes data/build/experiments/context/salmon_check.csv.

Ported from analysis/context/scripts/salmon_and_specials.py (old table). Changes of method:
- rows are the v1 `menu` view in shared.DEFAULT_SCOPE instead of service_validity == 'ok' and not
  a placeholder. Like the old table, `menu` keeps one source per service, so Stanfood counts only
  where it is the kept source (Arrillaga in fall 2024 was entree.today's).
- `own_collector` is `collector`. Despite its name the script checks salmon only.
"""
import pandas as pd

from experiments.shared import DEFAULT_SCOPE, menu, out_dir

rows = menu(DEFAULT_SCOPE, columns="date, hall, meal, dish_name, source")
rows["date"] = rows["dt"].dt.strftime("%Y-%m-%d")
is_salmon = rows["dish_name"].str.contains("salmon", case=False)

# Fixed windows, the weeks of instruction of each fall (the old script's dates).
WINDOWS = {"Fall 2024 (AY24-25)": ("2024-09-23", "2024-12-13"),
           "Fall 2025 (AY25-26)": ("2025-09-22", "2025-12-12"),
           "Fall 2026 (AY26-27)": ("2026-09-21", "2026-11-20")}

results = []
for hall in ["Arrillaga", "ALL"]:
    for window, (first, last) in WINDOWS.items():
        sources = ["neilmin", "collector"] if "2026" in window else ["stanfood"]
        for source in sources:
            in_window = rows["date"].between(first, last) & (rows["source"] == source)
            if hall != "ALL":
                in_window &= rows["hall"] == hall
            window_rows = rows[in_window]
            if window_rows.empty:
                continue
            salmon = window_rows[is_salmon[in_window]]
            weeks = window_rows["dt"].dt.isocalendar().week.nunique()
            results.append(dict(hall=hall, term=window, source=source, service_days=window_rows["date"].nunique(), weeks=weeks,
                                salmon_days=salmon["date"].nunique(),
                                salmon_days_per_week=round(salmon["date"].nunique() / weeks, 2),
                                salmon_hall_meals=len(salmon.drop_duplicates(["date", "hall", "meal"])),
                                top=" | ".join(salmon["dish_name"].value_counts().index[:3])))
results = pd.DataFrame(results)
print(results.to_string(index=False))
results.to_csv(out_dir("context") / "salmon_check.csv", index=False)

# Normalised: services with salmon as a share of all Stanfood services (all halls).
print()
for window, (first, last) in list(WINDOWS.items())[:2]:
    in_window = rows["date"].between(first, last) & (rows["source"] == "stanfood")
    services = rows[in_window].drop_duplicates(["date", "hall", "meal"])
    salmon_services = rows[in_window & is_salmon].drop_duplicates(["date", "hall", "meal"])
    print(window, "stanfood all halls: hall-meals", len(services), "with salmon", len(salmon_services),
          "share", round(len(salmon_services) / len(services), 3))
in_window = rows["date"].between("2024-09-23", "2024-12-13") & (rows["source"] == "entree_today") & (rows["hall"] == "Arrillaga")
arrillaga = rows[in_window]
salmon = rows[in_window & is_salmon]
print("Arrillaga Fall 2024 entree_today: service days", arrillaga["date"].nunique(),
      "weeks", arrillaga["dt"].dt.isocalendar().week.nunique(),
      "salmon days", salmon["date"].nunique(), list(salmon["dish_name"].unique()[:4]))
