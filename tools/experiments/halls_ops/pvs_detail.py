"""What kind of change is it when a published menu changes before the day: a rename, an always-on
station item coming and going, or a real swap of one dish for another?

Within each service, every removed dish is paired with the most similar added one; a pair whose
names are at least 0.6 alike (difflib ratio or word Jaccard) is a rename or variant. A removed or
added dish that is always-on at that hall and meal in fall 2026 (v1's is_always_on) is station
churn. What remains is a substantive change.

    uv run tools/experiments/halls_ops/pvs_detail.py      (after planned_vs_served.py)

Writes _change_kinds.parquet and chart_data/planned_vs_served_decomposition.csv in
data/build/experiments/halls_ops/.

Ported from analysis/halls_ops/pvs_detail.py (old table). Changes of method: "staple" is v1's
is_always_on for the term 2026 Fall (was: in at least half of the hall-meal's official services from
2026-09-15, with no minimum number of services); every lead window lies in that term. Unused
helper code of the old script was dropped.
"""
import difflib
import re

import pandas as pd

from common import chart_output, connect, output, wide_display

wide_display()
compared = pd.read_parquet(output("_lead_compare.parquet"))
compared = compared[compared.full_window & compared.present_then & compared.present_final
                    & compared.source.isin(["collector", "neilmin"])]
con = connect()
always_on = set(con.execute("""
    SELECT hall, meal, dish_key FROM dish_presence WHERE term = '2026 Fall' AND is_always_on""").fetchall())


def words(name: str) -> set:
    return set(re.findall(r"[a-z]+", name))


def pair_changes(removed: list, added: list) -> list:
    """Pairs each removed dish with the most similar unused added dish; a pair at least 0.6 alike
    is a rename. Returns (kind, removed dish or None, added dish or None) for every change."""
    changes, used = [], set()
    for old in removed:
        best, best_score = None, 0
        for new in added:
            if new in used:
                continue
            common_words = words(old) & words(new)
            all_words = words(old) | words(new)
            score = max(difflib.SequenceMatcher(None, old, new).ratio(),
                        len(common_words) / len(all_words) if all_words else 0)
            if score > best_score:
                best, best_score = new, score
        if best is not None and best_score >= 0.6:
            used.add(best)
            changes.append(("rename/variant", old, best))
        else:
            changes.append(("removed", old, None))
    changes += [("added", None, new) for new in added if new not in used]
    return changes


rows = []
for r in compared.itertuples():
    for kind, old, new in pair_changes(list(filter(None, r.removed.split("|"))), list(filter(None, r.added.split("|")))):
        dish = old or new
        if kind != "rename/variant" and (r.hall, r.meal, dish) in always_on:
            kind = kind + "_staple"
        rows.append({"source": r.source, "date": r.date, "hall": r.hall, "meal": r.meal, "lead": r.lead,
                     "kind": kind, "removed": old, "added": new})
kinds = pd.DataFrame(rows)
kinds.to_parquet(output("_change_kinds.parquet"), index=False)
print("Change events by kind and lead (collector and NeilMin, services listed at both):")
print(kinds.groupby(["lead", "kind"]).size().unstack("kind").fillna(0).astype(int))

SERVICE = ["source", "date", "hall", "meal", "lead"]
kinds["substantive"] = kinds.kind.isin(["removed", "added"])
per_service = compared[SERVICE].copy()
per_service = per_service.join(kinds[kinds.substantive].groupby(SERVICE).size().rename("n_subst"), on=SERVICE) \
    .join(kinds[kinds.kind == "rename/variant"].groupby(SERVICE).size().rename("n_rename"), on=SERVICE) \
    .join(kinds[kinds.kind.str.endswith("_staple")].groupby(SERVICE).size().rename("n_staple"), on=SERVICE).fillna(0)
by_lead = per_service.groupby(["source", "lead"])
decomposition = by_lead.size().rename("n").to_frame()
for column in ["n_subst", "n_rename", "n_staple"]:
    decomposition["share_with_" + column[2:]] = by_lead[column].apply(lambda n: (n > 0).mean()).round(3)
    decomposition["mean_" + column[2:]] = by_lead[column].mean().round(2)
print("\nPer-service change decomposition by lead:")
print(decomposition)
decomposition.reset_index().to_csv(chart_output("planned_vs_served_decomposition.csv"), index=False)

lead_six = per_service[per_service.lead == 6]
print("\nBy hall, lead 6, share of services with a substantive (non-staple, non-rename) change:")
print(lead_six.groupby("hall").agg(n=("date", "size"), subst=("n_subst", lambda n: (n > 0).mean()),
                                   mean_subst=("n_subst", "mean")).round(2))
print("\nBy meal, lead 6:")
print(lead_six.groupby("meal").agg(n=("date", "size"), subst=("n_subst", lambda n: (n > 0).mean())).round(2))
per_service["weekday"] = pd.to_datetime(per_service.date).dt.day_name()
print("\nWeekday of service, lead 6:")
print(per_service[per_service.lead == 6].groupby("weekday").agg(
    n=("date", "size"), subst=("n_subst", lambda n: (n > 0).mean())).round(2))
print("\nTop renames (any lead -> final):")
print(kinds[kinds.kind == "rename/variant"].groupby(["removed", "added"]).size().sort_values(ascending=False).head(25))
print("\nTop substantive removals (lead 6):")
print(kinds[(kinds.kind == "removed") & (kinds.lead == 6)].removed.value_counts().head(25))
print("\nTop substantive additions (lead 6):")
print(kinds[(kinds.kind == "added") & (kinds.lead == 6)].added.value_counts().head(25))

print("\nBiggest night-before overhauls (lead 1 -> final):")
for r in per_service[per_service.lead == 1].sort_values("n_subst", ascending=False).head(15).itertuples():
    changes = kinds[(kinds.source == r.source) & (kinds.date == r.date) & (kinds.hall == r.hall)
                    & (kinds.meal == r.meal) & (kinds.lead == 1) & kinds.substantive]
    print(r.source, r.date, r.weekday, r.hall, r.meal, int(r.n_subst),
          "| OUT:", "; ".join(changes.removed.dropna()), "| IN:", "; ".join(changes.added.dropna()))
