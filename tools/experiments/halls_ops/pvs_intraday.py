"""Does the menu change during the service day itself? NeilMin's git history (about four scrapes a
day) gives the menu as of 23:00 the evening before, 07:00, 11:00 and 16:00 on the day, compared
with NeilMin's final file (its last scrape of the day). Also: which served menus were not yet
published six days ahead, and how early each served menu first appeared.

    uv run tools/experiments/halls_ops/pvs_intraday.py      (after planned_vs_served.py)

Reads external-datasets/NeilMin__better-stanford-dining-menu/recovered/menu_revisions.csv.gz
(not in the repository) and _lead_compare.parquet. Writes nothing.

Ported from analysis/halls_ops/pvs_intraday.py (old table). Changes: hall labels by halls.csv and
the v1 placeholder rule. Names are compared as published (not by dish key), as before.
"""
import pandas as pd

from common import canonical_hall, extra_input, is_placeholder_name, output, wide_display

wide_display()
revisions = pd.read_csv(extra_input("external-datasets/NeilMin__better-stanford-dining-menu/recovered/menu_revisions.csv.gz"))
revisions["hall"] = revisions.hall.map(canonical_hall)
revisions = revisions[~revisions.dish.map(is_placeholder_name)].copy()
for column in ["first_seen_version", "last_seen_version"]:
    revisions[column] = pd.to_datetime(revisions[column], utc=True, format="mixed") \
        .dt.tz_convert("America/Los_Angeles").dt.tz_localize(None)
revisions = revisions[revisions.date >= "2026-09-16"]  # the history starts in the evening of 2026-09-15

rows = []
for date, day in revisions.groupby("date"):
    service_day = pd.Timestamp(date)
    versions = sorted(set(day.first_seen_version) | set(day.last_seen_version))
    final = day[day.in_final].groupby(["hall", "meal"]).dish.agg(frozenset)
    last_version = max(versions)
    for checkpoint, cutoff in [("prev_evening_23h", service_day - pd.Timedelta(hours=1)),
                               ("day_07h", service_day + pd.Timedelta(hours=7)),
                               ("day_11h", service_day + pd.Timedelta(hours=11)),
                               ("day_16h", service_day + pd.Timedelta(hours=16))]:
        before = [v for v in versions if v <= cutoff]
        if not before:
            continue
        version = before[-1]
        current = day[(day.first_seen_version <= version) & (day.last_seen_version >= version)] \
            .groupby(["hall", "meal"]).dish.agg(frozenset)
        for (hall, meal), final_dishes in final.items():
            dishes = current.get((hall, meal), frozenset())
            rows.append({"date": date, "hall": hall, "meal": meal, "checkpoint": checkpoint, "version": version,
                         "final_version": last_version, "present": len(dishes) > 0, "identical": dishes == final_dishes,
                         "removed": "|".join(sorted(dishes - final_dishes)), "added": "|".join(sorted(final_dishes - dishes))})
checkpoints = pd.DataFrame(rows)
checkpoints = checkpoints[checkpoints.present]
print("NeilMin: share of services whose menu at the checkpoint equals the final file (its last scrape of the day):")
print(checkpoints.groupby(["checkpoint", "meal"]).identical.mean().unstack("meal").round(3))
print("hour of the final version:",
      pd.Series([v.hour for v in checkpoints.final_version.drop_duplicates()]).describe().round(1).to_dict())
# Edits made around or after the meal opened: breakfast after 07h, lunch after 11h, dinner after 16h.
late = checkpoints[((checkpoints.meal == "Breakfast") & (checkpoints.checkpoint == "day_07h"))
                   | ((checkpoints.meal == "Lunch") & (checkpoints.checkpoint == "day_11h"))
                   | ((checkpoints.meal == "Dinner") & (checkpoints.checkpoint == "day_16h"))]
print("\nEdits after the meal opened (about: B after 07h, L after 11h, D after 16h): changed services",
      (~late.identical).sum(), "of", len(late))
print(late[~late.identical][["date", "hall", "meal", "version", "final_version", "removed", "added"]].to_string())

compared = pd.read_parquet(output("_lead_compare.parquet"))
not_yet = compared[compared.full_window & ~compared.present_then & compared.present_final & (compared.lead == 6)]
print("\nServices not yet published at lead 6 but served (by source, hall, meal):")
print(not_yet.groupby(["source", "hall", "meal"]).size())
earliest = compared[compared.full_window & compared.present_final & compared.present_then] \
    .groupby(["source", "date", "hall", "meal"]).lead.max()
print("\nEarliest lead at which a served menu was visible (share of services):")
print(earliest.groupby(level="source").value_counts(normalize=True).unstack().round(3))
