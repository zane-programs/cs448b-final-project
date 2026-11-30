"""Independent re-count: how much do Arrillaga's and Branner's dinner menus overlap, term by term?
(Did Branner leave the shared menu?)

For every date on which both halls have a dinner in the default scope: the Jaccard index of their
sets of dish names (shared names / names in either). Per term: the mean, the number of dates,
and the most common combination of sources on those dates.

    uv run tools/experiments/followup/verify_halls.py

Prints only.

Ported from analysis/_verify/v_halls.py (old table), the coordinator's re-computation of a number
from the halls angle. Changes of method:
- the scope is shared.DEFAULT_SCOPE instead of service_validity == 'ok' and not a placeholder.
- the periods are v1 terms instead of calendar quarters.
- the sources are those of the two halls' dinners; the old script took them from every hall's dinners.
"""
import pandas as pd

from experiments.followup.common import DEFAULT_SCOPE, menu, term_order

dinners = menu(f"{DEFAULT_SCOPE} AND meal = 'Dinner' AND hall IN ('Arrillaga', 'Branner')")
dinners["date"] = dinners["dt"].dt.strftime("%Y-%m-%d")
names = dinners.groupby(["date", "hall"])["dish_key"].apply(set).unstack().dropna()  # dates with both halls
pairs = pd.DataFrame({
    "jaccard": [len(arrillaga & branner) / len(arrillaga | branner) for arrillaga, branner in zip(names["Arrillaga"], names["Branner"])],
    "term": dinners.groupby("date")["term"].first().reindex(names.index).values,
    "sources": dinners.groupby("date")["source"].agg(lambda sources: "/".join(sorted(set(sources)))).reindex(names.index).values,
}, index=names.index)
summary = pairs.groupby("term").agg(j=("jaccard", "mean"), n=("jaccard", "size"),
                                    src=("sources", lambda sources: sources.mode().iloc[0])).round(2)
summary = summary.reindex([term for term in term_order(dinners) if term in summary.index])
print(summary.to_string())
