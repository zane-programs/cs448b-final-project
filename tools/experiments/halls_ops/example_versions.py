"""Every captured version of a few services whose menu changed before the day: one row per
service x collection day x dish, with `in_final` marking the dishes of the last capture.

    uv run tools/experiments/halls_ops/example_versions.py      (after parse_captures.py)

Writes chart_data/planned_vs_served_examples.csv in data/build/experiments/halls_ops/.
The services were picked by the old run, from its printed lists; the notes are its descriptions
and were not re-checked here (the printed table below shows how many dishes each capture had).

Ported from analysis/halls_ops/example_versions.py (old table). Changes: hall names are canonical
(parse_captures.py already applied halls.csv). Placeholder names are kept, as before.
"""
import pandas as pd

from common import chart_output, output

items = pd.read_parquet(output("_captures_items.parquet"))
meta = pd.read_parquet(output("_captures_meta.parquet"))
SHOW = [("2026-11-18", "Wilbur", "Dinner", "Thanksgiving dinner planned for Wed, moved to Thu; bibimbap moved the other way"),
        ("2026-11-19", "Wilbur", "Dinner", "receives the turkey dinner on the day before"),
        ("2026-11-19", "Lakeside", "Dinner", "NY steak (planned 6 days) -> tri tip on the day"),
        ("2026-11-08", "Florence Moore", "Dinner", "whole Indian dinner rewritten on the day"),
        ("2026-11-23", "Ricker", "Lunch", "Thanksgiving-week Monday: 22-dish lunch listed once, then pulled"),
        ("2026-11-23", "Ricker", "Dinner", "Thanksgiving-week Monday: 21-dish dinner listed once, then pulled"),
        ("2026-11-12", "Lakeside", "Breakfast", "listed for 6 days, empty on the day"),
        ("2026-11-10", "Lakeside", "Dinner", "night-before overhaul")]

rows = []
for date, hall, slot, note in SHOW:
    captures = meta[(meta.date == date) & (meta.hall == hall) & (meta.slot == slot)].sort_values("collected")
    of_service = items[(items.date == date) & (items.hall == hall) & (items.slot == slot)]
    final = set(of_service[of_service.collected == captures.collected.max()].name)
    for capture in captures.itertuples():
        lead = (pd.Timestamp(date) - pd.Timestamp(capture.collected)).days
        dishes = of_service[of_service.collected == capture.collected].sort_values("order")
        if dishes.empty:
            rows.append({"date": date, "hall": hall, "meal": slot, "note": note, "collected": capture.collected,
                         "lead_days": lead, "status": capture.status, "dish": None, "in_final": None})
        for dish in dishes.itertuples():
            rows.append({"date": date, "hall": hall, "meal": slot, "note": note, "collected": capture.collected,
                         "lead_days": lead, "status": capture.status, "dish": dish.name, "in_final": dish.name in final})
examples = pd.DataFrame(rows)
examples.to_csv(chart_output("planned_vs_served_examples.csv"), index=False)
print(examples.groupby(["date", "hall", "meal", "lead_days"]).dish.count().unstack("lead_days"))
