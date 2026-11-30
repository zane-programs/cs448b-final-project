# cycle: how menus repeat

These scripts ask whether the halls' menus follow a fixed rotation, and how it behaves. They look at
how long the rotation is and when its length changed (21, 28 and 35 days), whether all halls share one
calendar, what happens to it over breaks, how much of a service an earlier menu predicts, whether
dishes keep to a weekday, which days break the pattern, and how much of a menu is staples rather than
rotating dishes. Nearly every script compares the *rotating* dishes of two services (the dishes
that are not `is_always_on`), because station items listed every day would make any two days look
alike. These are agent-run experiments (see `../README.md`). Their numbers are leads to check, not
findings.

Run any script from the repository root, for example `uv run tools/experiments/cycle/lag_profile.py`.
Output goes to `data/build/experiments/cycle/` (chart-ready tables in its `chart_data/`).
`CYCLE_SCHEDULED_ONLY=1` reruns a script on the services the schedule positively lists
(`schedule_status = 'scheduled'`) and writes to `data/build/experiments/cycle/scheduled_only/`, the
counterpart of the old scripts' `CYCLE_VALID=ok` check. `common.py` holds the folder's helpers:
loading, rotating-dish sets, hall-day sets, overlap measures and the cycle model (regime dates found by
the old `cycle_clock.py`, kept unchanged).

## Scripts

Order matters where a script reads another's output: `lineage_summary` needs `cycle_lineage`,
`transition_perhall` needs `transition`, `predict_official` needs `predict`, `key_numbers` needs
`return_intervals` and `weekday`, and `chart_tables` needs `lag_profile`, `term_period` and
`return_intervals`.

| script | question | status |
|---|---|---|
| `lag_profile.py` | How much of a service's rotating menu was served L days earlier, L = 1..70, per source group? | ported with changes: the old `stanfood_matched` group (per-row `official_match`) is now Stanfood rows with `seen_in_official` (per dish) |
| `return_intervals.py` | How many days pass before a rotating dish returns to the same hall and meal? | ported |
| `cycle_clock.py` | Do all halls follow one cycle calendar, and how does it pause over breaks? | ported |
| `cycle_lineage.py` | When the cycle changed length, did the new cycle keep the old days or start a new menu? | ported |
| `lineage_summary.py` | Summary of the above: share of new cycle days in the same old slot, or one week on | ported |
| `transition.py` | Week by week, which of lags 21 / 28 / 35 repeats the menu best? | ported |
| `transition_perhall.py` | The same as a compact grid per hall | ported; the date range is now optional |
| `term_period.py` | Within each hall and term, which lag repeats best? | ported with changes: uses the v1 `term` (the old quarter split each summer at 1 August) |
| `year_over_year.py` | Is fall 2026's cycle a revised copy of fall 2025's (lag 364 against controls)? | ported |
| `predict.py` | How much of a service do yesterday's menu, last week's, one cycle ago's and the cycle model predict? | ported |
| `predict_official.py` | The same on official data only, 20 Oct to 20 Nov 2026 | ported |
| `cycle_model_eval.py` | Does the pause-aware cycle day predict the menu all year, or does it drift? | ported with changes: a seeded sample of the different-day pairs (the old one used `hash()`, which changes from run to run) |
| `cross_hall.py` | Hall A on day d against hall B on day d + k: which offset matches best? | ported |
| `bestmatch.py` | For each hall-day, which earlier day of the same hall matches it best? | ported |
| `loose_halls.py` | At halls that repeat less on the 35-day grid, where else did their dishes appear? | ported |
| `repeat_weeks.py` | Were weeks of the 2024-25 cycle repeated (in May and June 2025)? | ported |
| `weekday.py` | Do dishes keep to a day of the week? Which dishes are weekly items? | ported |
| `specials.py` | Which days break the cycle at several halls, and which dishes are campus-wide one-day dishes? | ported |
| `winter2024.py` | Arrillaga, winter 2024: which fall 2023 day does each day repeat? | ported |
| `official_35_check.py` | Does official data inside the Stanfood-only year confirm the 35-day cycle? | **partly ported**: the old check rested on maleeka (an official scrape of 8 to 14 Nov 2025), which is not a v1 source; only deanbarrow's single service remains. Compared per service, not per hall-day |
| `evgr_offset.py` | Did EVGR run one day behind the other halls in 2024-25, in Stanfood and in official data? | ported |
| `composition.py` | How much of a menu is staples, rotating dishes and one-offs, each fall (two-cycle windows)? | ported; keeps its own window-based staple rule; the `sources` column is now read from the data |
| `chart_tables.py` | Builds the tidy tables in `chart_data/` from the outputs above | ported; the calendar no longer carries `official_match` |
| `key_numbers.py` | Single numbers and named examples, gathered in one place | ported with changes: the Thanksgiving menus print lunch and dinner separately |
| `show_menu.py` | Prints one hall's menus for a date range | ported |

## What changed from the old table

Every script above was run to completion on the v1 tables as built on 2026-11-29. `predict`,
`predict_official` and `cycle_clock` were also run with `CYCLE_SCHEDULED_ONLY=1`. The old values come
from the old scripts' saved outputs (`analysis/cycle/out_*.txt` and CSVs) and from section A of
`research/10-explainer-angles.md`. The old scripts were not rerun.

Across the folder, the v1 tables give nearly the same results. Four things in the port cause the
differences that appear:

- **Scope.** `in_default_scope` keeps `weekend_breakfast` services, which the old default filter
  dropped (`weekend_breakfast_likely_brunch`), and it sets aside summer services that the curated
  schedule marks `unscheduled`. Wilbur's whole summer 2026 (16 June to 14 September, 91 lunches and
  91 dinners) and Ricker from 17 August 2026 are among them. The old filter kept those menus.
- **Sources.** maleeka (official, one week of November 2025) is gone. That week is Stanfood in v1.
- **Staple rule.** `is_always_on` against the old per-quarter rule differs on 1.2% of in-scope rows
  (checked by applying both to the v1 rows). Its effect is small everywhere.
- **Later data**, up to 29 November 2026.

| claim (research/10 §A) | script | old | new | cause of the change |
|---|---|---|---|---|
| A1 Arrillaga's 21-day cycle: peak lag per term until fall 2023, Jaccard at the peak | term_period | lag 21 in every term, 0.57–0.76 (0.53 in the second half of summer 2023) | lag 21 in every term, 0.57–0.86 | v1 terms keep each summer whole (the old blocks split at 1 August); the 0.86 and 0.81 are the summer terms |
| A1 switch to 28 days on 29 Jan 2024 | winter2024 | best fall match collapses from 29 Jan 2024 | identical, row for row | — |
| A1 the 35-day cycle of fall 2025 matches the old 28-day cycle | lineage_summary | mean best Jaccard 0.06 | 0.06 | — |
| A1 pooled lag profile, peak (all halls) | lag_profile | AY24-25 28: 0.51; AY25-26 35: 0.48; AY26-27 35: 0.42 | 0.51; 0.48; 0.48 | AY26-27: the summer 2026 Stanfood services left the scope (Stanfood pairs at lag 7 fell from 434 to 277), so the year weighs more on official data (lag 35: 0.59) |
| A1 official 2025-11 scrape against Stanfood: ±35 against ±28 | official_35_check | 0.52 (54) against 0.06 (91) | cannot be reproduced: maleeka is not in v1. deanbarrow's one service: 1.00 (1 pair) against 0.08 (2) | source dropped |
| A1 fall 2026 official, Arrillaga, lag 35 ("dinner 0.85") | lag_profile detail | dinner overlap 0.73; lunch Jaccard 0.85 | dinner 0.73; lunch 0.84 | — (the 0.85 in research/10 is the lunch Jaccard, not dinner, in the old output too) |
| A2 every hall pair best aligned at offset 0 ("211/211") | cross_hall | 211/211 is not in the saved outputs. Comparable: excluding EVGR, 224/224 hall-pair × meal × year cells peak at 0 or ± one cycle | 224/224 | — (EVGR's cells peak at −1 or −29 in both) |
| A2 halls agree on the cycle day | cycle_clock | mean agreement 0.997–1.0 per regime | 1.0 in every regime (also scheduled-only) | — |
| A2 same cycle day against different cycle day, AY25-26 | cycle_model_eval | 0.52 (one cycle apart) against 0.016 | 0.51 against 0.017 | — |
| A2 fall against spring, fall against fall, same cycle day, AY25-26 | cycle_model_eval | 0.50, 0.53 | 0.49, 0.53 | — |
| A3 21-day pause over winter break | cycle_clock | shift 7 (L = 28) from 6 Jan 2025; shift 14 (L = 35) from 4 Jan 2026 | identical | — |
| A3 "January best match is 49 days back (2025), 56 (2026)" | bestmatch | most common best-match lag in January: 77 (2025), 91 (2026); 49 and 56 are second | the same: 77, then 49; 91, then 56 | — (every leading lag is 21 days plus whole cycles. Neither table makes 49 / 56 the most common) |
| A3 a new cycle starts on move-in Monday | cycle_clock | shift 0 from 20 Sep 2025 and 15 Sep 2026 (anchors 15 and 14 Sep) | the same | — |
| A3 Harissa Braised Chicken dates, Arrillaga dinner | key_numbers | 12 Monday dates | identical | — |
| A4 official 20 Oct–20 Nov 2026, dinner recall: one cycle ago / yesterday / last week | predict_official | 0.45 / 0.08 / 0.08 | 0.45 / 0.08 / 0.08 | — |
| A4 by hall (Stern, Arrillaga, Wilbur, Branner; the other four) | predict_official | 0.81, 0.70, 0.60, 0.50; 0.21–0.29 | identical | — |
| A4 breakfast, last week predicts | predict_official | 0.93 (116 services) | 0.90 (164 services); scheduled-only 0.94 (116) | weekend breakfasts are now in scope (checked by the scheduled-only run) |
| A4 Arrillaga dinner, one cycle ago, each year ("0.66–0.73") | predict (chart_data/predictability.csv) | 0.56–0.73 (AY25-26 0.557: the claim did not hold in the old output either) | 0.56–0.73 (AY24-25 0.663 → 0.618, 196 → 224 services) | not checked |
| A4 returns at the shared-cycle halls exactly 35 days (AY25-26 on) | key_numbers | 34.9% (19,962 gaps) | 34.1% (18,034) | fewer summer 2026 services (schedule rule) |
| A5 Breakfast Fried Rice on Tuesday | key_numbers | 94.5% of 454 | 93.2% of 444; 94.5% of 438 without weekend breakfasts | weekend breakfasts in scope (checked by query) |
| A5 Chilaquiles on Monday / Breakfast Taco Bar on Wednesday / Breakfast Burrito on Friday | key_numbers | 92.5% / 93.6% / 90.6% | 86.1% / 88.8% / 89.6%; without weekend breakfasts 92.1% / 93.1% / 90.4% | weekend breakfasts in scope (checked by query) |
| A5 rotating dishes always on the same weekday (AY25-26, shared-cycle halls) | key_numbers | 59.7% of 1,984 | 60.5% of 1,969 | — |
| A6 week-ahead menus against day-of menus | (not in this folder) | | | It rests on forecast captures and other folders' scripts. The v1 `menu` view has no forecasts |
| A7 fall 2024 dinner: items, staple / rotating / once | composition | 9.9; 31% / 54% / 15% | 9.96; 31% / 54% / 15% | — |
| A7 fall 2026 dinner: items, staple share | composition | 16.6; 50% | 16.6; 50% | — |

Other changes seen while comparing saved outputs:

- `return_intervals`: Wilbur AY26-27 dinner gaps fell from 547 to 232 and Ricker's from 550 to 341,
  with Ricker's share at exactly 35 days going from 0.218 to 0.123. Wilbur's whole summer 2026 and
  Ricker from 17 Aug 2026 are `unscheduled` in v1 (checked in `services`). Other halls and years
  agree to about ±0.01.
- `cycle_clock`: AY25-26 covers 180 dates instead of 245, for the same reason (summer 2026). The
  lone shift-18 date (25 Mar 2026) is gone, and the runs are otherwise unchanged.
- `cycle_model_eval`: AY25-26 pairs 7 to 9 cycles apart fall from about 0.36 to 0.21. Those pairs
  need a date late in the year, and most summer 2026 services left the scope. This is likely the
  cause but was not isolated.
- `lag_profile`: the `official` group has no AY25-26 row now. The old row came from maleeka's
  single week.
- `composition`: fall 2024 breakfast service days rose from 40 to 54 (weekend breakfasts in scope);
  dishes per lunch or dinner service are within 0.25 of the old values, and the class shares
  within 0.05.
- `loose_halls`: Wilbur AY26-27 same-hall overlap 35 days earlier rose from 0.48 to 0.69, and its
  other-hall-same-day share fell from 0.85 to 0.76. AY26-27 starts on 1 August, and Wilbur's August
  and September 2026 services are `unscheduled` in v1. The other halls are within about ±0.05.
- `repeat_weeks`: the pooled means agree (repeat weeks 0.37 and 0.27 against 0.11 for other weeks;
  old 0.37, 0.24, 0.10), and so does the official-only check (lag 63: 0.41, old 0.40). Single halls
  move by up to 0.13 (Wilbur, May 5-11: 0.53 → 0.66). Each of those cells rests on a few hall-days
(59 in all for the May week, 31 for the June week).
- `weekday`: 329 weekly items instead of 345; Breakfast Fried Rice is weekly in 12 hall-years
  instead of 14, and Stern dropped out. The cause was not checked; weekend breakfasts are the likely
  one, since the rule allows at most 10% on any other weekday.
- `term_period`: Arrillaga fall 2026 now peaks at lag 70 (0.75, 6 pairs) just ahead of lag 35
  (0.73, 40 pairs). Lag 70 now has enough pairs because the data runs later.
- `key_numbers`: the old script printed the first 12 rows of Arrillaga's lunch and dinner together,
  so for Thanksgiving 2025 it showed only the lunch (Thai Basil Chicken). The dinner both years was
  Citrus Brined Roasted Turkey with Jackfruit Wellington.
- `specials` lists the same five event days and the same campus one-day dates. `winter2024` is
  identical row for row. `year_over_year` (lag 364: exact 0.119, old 0.124), `evgr_offset` and
  `cycle_lineage` agree with the old outputs to about ±0.03.

## Files outside the repository

None. Every script reads only the v1 tables through `experiments.shared`.
