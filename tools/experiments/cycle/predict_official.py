"""predict.py's predictors on official data only: 20 October to 20 November 2026.

That window is the second pass through the 2026-27 cycle (so one cycle ago is inside the same
cycle), all from the official site, and ends before the Thanksgiving break schedule. Prints
precision, recall and main-dish hit per meal and predictor, dinner recall by hall, and for
Arrillaga and Wilbur dinner the distribution of per-service recall of one_cycle_ago.

Run predict.py first.

    uv run tools/experiments/cycle/predict_official.py

Ported from analysis/cycle/predict_official.py (old table).
"""
import pandas as pd

from common import OUT

per_service = pd.read_csv(OUT / "predict_services.csv")
window = per_service[(per_service["date"] >= "2026-10-20") & (per_service["date"] <= "2026-11-20")]


def scores(group: pd.DataFrame) -> pd.Series:
    return pd.Series({"services": len(group),
                      "precision": group["hits"].sum() / group["n_predicted"].sum(),
                      "recall": group["hits"].sum() / group["n_actual"].sum(),
                      "main_dish_hit": group["main_dish_hit"].mean()})


print(window.groupby(["meal", "predictor"]).apply(scores, include_groups=False).round(2))
dinner = window[window["meal"] == "Dinner"]
print(dinner.groupby(["hall", "predictor"]).apply(scores, include_groups=False)["recall"].unstack().round(2))

strict = dinner[(dinner["predictor"] == "one_cycle_ago") & dinner["hall"].isin(["Arrillaga", "Wilbur"])]
recall = strict["hits"] / strict["n_actual"]
print("Arrillaga + Wilbur dinner, one cycle ago: services", len(strict),
      "| share with recall 1:", round((recall == 1).mean(), 2),
      "| share with recall >= 0.75:", round((recall >= 0.75).mean(), 2))
