"""How could a Muslim student tell whether a meat dish is halal, and how did that change?

Meat entrees here are lunch and dinner rows whose NAME names chicken, beef, lamb or other meat, or
turkey, and not pork (common.families). Each gets one signal, in this order: marked NOT halal in
its name or ingredients; the published halal tag; "halal" in its name or ingredients only; no signal.
Every source's own rows are read (not one source per service), so every scrape counts.
1. Weekly shares of each signal, for entree.today, the official scrapes of 2025-26 and Stanfood
   (entree.today monthly).
2. Official fall 2026 (neilmin, collector) by hall, before and from 2026-10-20 (when the tag
   stopped); the share of lunches and dinners with no identifiable halal meat entree; the daily
   Grilled Chicken's signal.
3. Halal-tagged rows whose ingredients list pork, gelatin or alcohol, or say "not halal".

    uv run tools/experiments/followup/halal.py

Writes data/build/experiments/followup/chart_data/halal_signal_weekly.csv and halal_tag_contradictions.csv.

Ported from analysis/followup/halal.py (old table). Changes of method:
- the rows are v1's source_rows (each source's own rows), lunch and dinner, no placeholder names,
  and without the services v1 leaves out (forecast menus and known defects: source_coverage.outcome
  is 'selected' or 'lower_priority'). As in the old script, no schedule filter is applied.
- the tag is is_halal through shared.is_true (the old script also read 'halal' in diet_flags,
  which v1 dropped; it held the same tag).
- the November 2025 week of official rows (maleeka_sql) is not a v1 source, so the old
  contradictions from it (Pork Vindaloo, Char Siu Pork, Pork Chile Verde, Chick'n Bulgogi) cannot
  appear.
- when neilmin and the collector list the same fall 2026 service, the collector's row is kept
  (v1's priority); the old script kept whichever row came first.
- added: section 2 is also printed in the three phases research/10 (I8) reports (to 10-19,
  10-20 to 11-01, from 11-02), which the old script did not print.
"""
import re

import numpy as np
import pandas as pd

from experiments.followup.common import CHART_DATA, connect, families, is_true

pd.set_option("display.width", 250)
pd.set_option("display.max_rows", 200)
pd.set_option("display.max_colwidth", 110)

con = connect()
rows = con.execute("""
    SELECT r.source, r.date, r.hall, r.meal, r.dish_key, r.dish_name, r.ingredients, r.is_halal, r.position
    FROM source_rows r
    JOIN source_coverage c USING (date, hall, meal, source)
    WHERE c.outcome IN ('selected', 'lower_priority')   -- no forecasts, no known defects
      AND r.meal <> 'Breakfast'
      AND NOT is_placeholder(r.dish_key)
    ORDER BY r.date, r.hall, r.meal, r.source, r.position
""").df()
con.close()
rows["date"] = pd.to_datetime(rows["date"]).dt.strftime("%Y-%m-%d")
rows["halal_tag"] = is_true(rows["is_halal"])

family_of_key = {key: families(key) for key in rows["dish_key"].unique()}
rows["fams"] = rows["dish_key"].map(family_of_key)
meat = rows[rows["fams"].map(lambda found: bool(set(found) & {"chicken", "beef", "lamb_other", "turkey"}) and "pork" not in found)].copy()

NOT_HALAL = re.compile(r"not[ -]?halal|non[- ]?halal|\bnon halal\b")
text = (meat["dish_name"].fillna("") + " | " + meat["ingredients"].fillna("")).str.lower()
meat["text_not"] = text.str.contains(NOT_HALAL)
meat["text_halal"] = text.str.replace(NOT_HALAL, "", regex=True).str.contains(r"\bhalal\b", regex=True)
meat["signal"] = np.select([meat["text_not"], meat["halal_tag"], meat["text_halal"]],
                           ["marked NOT halal", "halal tag", "halal in text only"], "no signal")

# 1. Weekly, by group of sources.
meat["week"] = pd.to_datetime(meat["date"]).dt.to_period("W-SUN").dt.start_time.dt.strftime("%Y-%m-%d")
meat["grp"] = np.where(meat["source"].eq("stanfood"), "stanfood",
                       np.where(meat["source"].eq("entree_today"), "entree_today (Arrillaga)", "official scrapes 2025-26"))
weekly = meat.groupby(["grp", "week", "signal"]).size().unstack(fill_value=0)
weekly = weekly.div(weekly.sum(axis=1), axis=0).round(3)
weekly["rows"] = meat.groupby(["grp", "week"]).size()
weekly = weekly[weekly["rows"] >= 15]
for group in ["entree_today (Arrillaga)", "official scrapes 2025-26", "stanfood"]:
    if group == "entree_today (Arrillaga)":  # monthly is enough for the long entree.today series
        group_rows = meat[meat["grp"] == group]
        table = group_rows.assign(month=group_rows["date"].str[:7]).groupby(["month", "signal"]).size().unstack(fill_value=0)
        table = table.div(table.sum(axis=1), axis=0).round(3)
    else:
        table = weekly.loc[group]
    print(f"\n== {group}")
    print(table.to_string())
weekly.reset_index().to_csv(CHART_DATA / "halal_signal_weekly.csv", index=False)

# 2. Official fall 2026, by hall, before and from 2026-10-20. One row per service and dish: the
# collector's where both scrapes list it (v1's source priority).
official = meat[meat["source"].isin(["collector", "neilmin"]) & (meat["date"] >= "2026-09-15")].copy()
official["priority"] = official["source"].map({"collector": 0, "neilmin": 1})
official = official.sort_values("priority").drop_duplicates(["date", "hall", "meal", "dish_key"])
official["phase"] = np.where(official["date"] < "2026-10-20", "before 10-20", "from 10-20")
by_hall = official.groupby(["hall", "phase", "signal"]).size().unstack(fill_value=0)
by_hall = by_hall.div(by_hall.sum(axis=1), axis=0).round(2)
print("\n== Fall 2026 by hall, meat entrees by signal")
print(by_hall.to_string())


def meals_without_halal_meat(frame: pd.DataFrame, phase_column: str) -> None:
    """Print the share of lunches and dinners with no meat entree that carries a halal signal."""
    has_halal = frame.groupby([phase_column, "date", "hall", "meal"])["signal"].apply(
        lambda signals: signals.isin(["halal tag", "halal in text only"]).any())
    print("share of lunches/dinners with no identifiable halal meat entree:",
          (1 - has_halal.groupby(level=0).mean()).round(3).to_dict(), "| meals:", has_halal.groupby(level=0).size().to_dict())
    print("meat entrees with a halal signal:",
          frame.groupby(phase_column)["signal"].apply(lambda signals: round(signals.isin(["halal tag", "halal in text only"]).mean(), 3)).to_dict())


print("\n== two phases (the old script's)")
meals_without_halal_meat(official, "phase")
grilled = official[official["dish_key"] == "grilled chicken"]
print("grilled chicken signal by phase:", grilled.groupby("phase")["signal"].value_counts(normalize=True).round(2).to_dict())

# The three phases of research/10 I8: tag; nothing; "[Halal]" typed into the ingredients.
official["phase3"] = np.select([official["date"] < "2026-10-20", official["date"] < "2026-11-02"],
                               ["1: to 10-19 (tag)", "2: 10-20 to 11-01"], "3: from 11-02")
print("\n== three phases (as research/10 I8 reports them)")
meals_without_halal_meat(official, "phase3")

# 3. Contradictions: halal-tagged rows whose ingredients list pork, gelatin or alcohol, or say "not halal".
ALCOHOL = (r"\bwine\b(?! vinegar)(?!-vinegar)|\bsherry\b(?! vinegar)|shaoxing|\bmirin\b(?! seasoning)|\bsake\b|\bbeer\b|bourbon|"
           r"\brum\b|brandy|cognac|\bmarsala\b|vodka|whiskey|liqueur|kahlua")
PORK = r"\bpork\b|(?<!turkey )bacon|\bham\b|\blard\b|pancetta|prosciutto|chorizo(?! soy)|pepperoni|salami|gelatin"
tagged = rows[rows["halal_tag"] & rows["ingredients"].notna()]
tagged_text = tagged["ingredients"].str.lower()
says_not = tagged_text.str.contains(NOT_HALAL)
has_pork = tagged_text.str.contains(PORK, regex=True)
has_alcohol = tagged_text.str.contains(ALCOHOL, regex=True)
bad = tagged[says_not | has_pork | has_alcohol].copy()
bad["issue"] = np.select([says_not[bad.index], has_pork[bad.index]], ["says 'not halal' in its own ingredients", "pork/gelatin"], "alcohol")
bad["hit"] = tagged_text[bad.index].str.extract("(" + PORK + "|" + ALCOHOL + "|" + NOT_HALAL.pattern + ")", expand=False)
examples = bad.drop_duplicates(["dish_key", "issue"])[["dish_name", "hall", "date", "source", "issue", "hit"]]
print(f"\n== halal-TAGGED items whose ingredients contradict it: {bad['dish_key'].nunique()} dishes, {len(bad)} rows")
print(examples.sort_values("issue").to_string(index=False))
examples.to_csv(CHART_DATA / "halal_tag_contradictions.csv", index=False)
