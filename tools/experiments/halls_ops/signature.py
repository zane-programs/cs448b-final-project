"""Which dishes are most over-represented at one hall compared with all the other halls?

Primary window: the official site's fall 2026 (neilmin and the collector, 2026-09-15 to 11-20).
Robustness: Stanfood, AY25-26.
    lift = (services at the hall listing the dish / services at the hall)
           / ((services at other halls listing it + 0.5) / services at other halls)
    exclusive_share = the share of all hall-services listing the dish that are at this hall

    uv run tools/experiments/halls_ops/signature.py

Writes chart_data/signature_dishes.csv in data/build/experiments/halls_ops/.

Ported from analysis/halls_ops/signature.py (old table). Changes: the windows are chosen by v1's
source_tier and source; services are those in v1's default scope.
"""
import pandas as pd

from common import SHORT, chart_output, menu, wide_display

wide_display()
frame = menu(columns="date, hall, meal, dish_key, dish_name, source, source_tier")


def signature_dishes(rows: pd.DataFrame, label: str, min_listed: int = 5) -> pd.DataFrame:
    rows = rows.drop_duplicates(["date", "hall", "meal", "dish_key"])
    services_at = rows[["hall", "date", "meal"]].drop_duplicates().groupby("hall").size()
    listings = rows.groupby(["dish_key", "hall"]).size().unstack("hall").fillna(0)
    total = listings.sum(axis=1)
    result = []
    for hall in listings.columns:
        services_elsewhere = services_at.drop(hall).sum()
        share_here = listings[hall] / services_at[hall]
        share_elsewhere = (total - listings[hall] + 0.5) / services_elsewhere  # +0.5: no division by zero
        table = pd.DataFrame({
            "period": label, "hall": hall, "dish_key": listings.index, "n_at_hall": listings[hall].astype(int),
            "n_other_halls": (total - listings[hall]).astype(int), "hall_services": services_at[hall],
            "share_of_hall_services": share_here.round(3), "lift": (share_here / share_elsewhere).round(1),
            "exclusive_share": (listings[hall] / total).round(3)})
        result.append(table[table.n_at_hall >= min_listed])
    result = pd.concat(result).reset_index(drop=True)
    # the most frequent spelling within the window
    spelling = rows.groupby("dish_key").dish_name.agg(lambda names: names.value_counts().index[0])
    result["dish"] = result.dish_key.map(spelling)
    return result


fall = frame[(frame.source_tier == 1) & frame.dt.between("2026-09-15", "2026-11-20")]
fall_signature = signature_dishes(fall, "Fall 2026 official")
stanfood = frame[(frame.source == "stanfood") & (frame.ay == 2025)]
stanfood_signature = signature_dishes(stanfood, "AY25-26 Stanfood", min_listed=10)
signatures = pd.concat([fall_signature, stanfood_signature])


def names_its_hall(row) -> bool:
    """A dish named after the hall ("Branner panini") is trivially a signature; it is left out."""
    return any(word.lower() in row.dish.lower() for word in [row.hall.split()[0], SHORT[row.hall]])


signatures["names_hall"] = signatures.apply(names_its_hall, axis=1)
signatures = signatures.sort_values(["period", "hall", "lift", "n_at_hall"], ascending=[True, True, False, False])
top = signatures[~signatures.names_hall].groupby(["period", "hall"]).head(10)
top.to_csv(chart_output("signature_dishes.csv"), index=False)
for (label, hall), dishes in top.groupby(["period", "hall"]):
    print(f"\n## {label} | {hall}  (hall services={dishes.hall_services.iloc[0]})")
    print(dishes[["dish", "n_at_hall", "n_other_halls", "share_of_hall_services", "lift", "exclusive_share"]].to_string(index=False))

# Persistence: of the fall-2026 top 10 per hall, how many does Stanfood AY25-26 also list, and
# how many there are still at least 80% exclusive to the hall?
fall_top = top[top.period == "Fall 2026 official"][["hall", "dish_key"]]
also = fall_top.merge(stanfood_signature[["hall", "dish_key", "exclusive_share", "n_at_hall"]], on=["hall", "dish_key"], how="left")
print("\nFall-2026 signature dishes also seen in AY25-26 Stanfood (exclusive_share there):")
print(also.groupby("hall").agg(n=("dish_key", "size"), seen=("n_at_hall", lambda s: s.notna().sum()),
                               excl_ge_0_8=("exclusive_share", lambda s: (s >= 0.8).sum())))
