"""Do the "indulgent" vegetable labels from Turnwald, Boles and Crum (JAMA Internal Medicine 2017;
a study at Stanford in autumn 2016) still appear on Stanford menus?

For each of the study's seven indulgent labels, dish names are searched for its distinctive
words; per label: rows, days, first and last date, halls, and the most common matching names.

    uv run tools/experiments/context/turnwald_labels_in_menu.py

Writes data/build/experiments/context/turnwald_labels_in_menu.csv.

Ported from analysis/context/scripts/turnwald_labels_in_menu.py (old table). Changes of method:
rows are in_default_scope instead of service_validity == 'ok' (weekend breakfasts and services
of unknown schedule are in; placeholders were kept before and still are).
"""
import pandas as pd

from experiments.shared import menu, out_dir

rows = menu("in_default_scope", columns="date, hall, meal, dish_name, source")
rows["date"] = rows["dt"].dt.strftime("%Y-%m-%d")

# The study's label, and a pattern for its distinctive words in a dish name.
LABELS = {
    "Twisted citrus-glazed carrots": r"twisted.*carrot|citrus.glazed carrot",
    "Sweet sizzlin' green beans and crispy shallots": r"sizzlin.*green bean|green beans?.*crispy shallot",
    "Dynamite chili and tangy lime-seasoned beets": r"dynamite|lime.seasoned beet|tangy.*beet",
    "Slow-roasted caramelized zucchini bites": r"caramelized zucchini|zucchini bites",
    "Zesty ginger-turmeric sweet potatoes": r"ginger.turmeric|zesty.*sweet potato",
    "Twisted garlic-ginger butternut squash wedges": r"twisted.*squash|garlic.ginger butternut",
    "Rich buttery roasted sweet corn": r"buttery roasted|buttery.*corn",
}
results = []
for label, pattern in LABELS.items():
    found = rows[rows["dish_name"].str.contains(pattern, case=False, na=False, regex=True)]
    results.append(dict(study_label=label, n_rows=len(found), n_days=found["date"].nunique(),
                        first=found["date"].min(), last=found["date"].max(),
                        halls=";".join(sorted(found["hall"].unique())),
                        names=" | ".join(found["dish_name"].value_counts().index[:3])))
results = pd.DataFrame(results)
print(results.to_string(index=False))
results.to_csv(out_dir("context") / "turnwald_labels_in_menu.csv", index=False)
