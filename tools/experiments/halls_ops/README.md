# halls_ops: halls, menu size, planned versus served menus, phantom services

**Exploratory experiments, not the article's analysis** (see `../README.md`). This angle looked at
the dining system as an operation rather than at its dishes: how alike the halls' menus are on the
same day and which hall is the "template"; which dishes are a hall's own; how many dishes a
service lists, by hall, source and term; how many hours a week the halls publish and how many
services the menus show; services the official site lists but the hall's schedule says do not
happen ("phantoms"); and how a menu published up to six days ahead changes before it is served,
from three archives of the official site (this project's collector, NeilMin's git history,
matmat202's snapshots).

Run from the repository root (`just experiment halls_ops/<script>.py` is the same as
`uv run tools/experiments/halls_ops/<script>.py`). Output goes to
`data/build/experiments/halls_ops/` (intermediate tables) and its `chart_data/` (chart-ready
tables). Some scripts read another's output, so run them in this order:

```sh
uv run --with requests --with beautifulsoup4 tools/experiments/halls_ops/parse_captures.py
uv run tools/experiments/halls_ops/planned_vs_served.py   # then pvs_cycle, pvs_detail, pvs_intraday, example_versions
uv run tools/experiments/halls_ops/similarity.py          # then similarity_checks, afdc_partners
uv run tools/experiments/halls_ops/ops_calendar.py        # then ops_check
uv run tools/experiments/halls_ops/chart_tables.py        # after similarity and ops_calendar
# independent: phantoms, signature, menu_size, menu_size_check
```

`parse_captures.py` needs BeautifulSoup for the collector's parser, which the project
environment does not install; the `--with` flags add it for that run only.

## Scripts

| script | question | status |
|---|---|---|
| `common.py` | helpers shared by the folder: hall order and short names, the v1 dish key and placeholder rule, `source_group`, Jaccard, the old "listed in half" staple rule | ported with changes: the old `load()` is gone (scripts call `menu()` or query the tables); "staple" is `is_always_on` except where a script needs its own rule |
| `parse_captures.py` | what the official site listed for each service on each capture day, not only the last | ported with changes: parser imported from `tools/collector/collect.py` (unedited); still needs the raw pages, because the v1 tables and the repository's menu files keep only the latest capture's dishes |
| `planned_vs_served.py` | how a menu published up to six days ahead differs from the served one | ported with changes: v1 dish key and placeholder rule; NeilMin's and matmat202's histories still read from outside (v1 has neither the revisions nor matmat202) |
| `pvs_cycle.py` | is the six-day plan closer to the menu of 35 days earlier than the served menu is? | ported with changes: served menus from v1's `menu` (default scope) |
| `pvs_detail.py` | is a change a rename, station churn or a real swap? | ported with changes: staple = `is_always_on` in 2026 Fall |
| `pvs_intraday.py` | does the menu change during the service day (NeilMin's scrapes)? | ported (inputs outside the repository, as before) |
| `example_versions.py` | every captured version of eight chosen services | ported |
| `phantoms.py` | which published services the hall's schedule rules out | ported with changes: `schedule_status = 'unscheduled'` replaces the two old validity reasons, which cannot be told apart any more; forecasts counted separately |
| `ops_calendar.py` | published hours and services per week per term; services per week seen in the menus; which halls serve in breaks | partly ported: the services half reads `services`; the hours half still reads the hours archive, because v1's schedule has no opening times |
| `ops_check.py` | services per hall in a typical full week of each term; day-by-day grids of the Thanksgiving and spring breaks | ported with changes: default scope instead of `service_validity == 'ok'`; services left out listed by `schedule_status` |
| `chart_tables.py` | the chart-ready tables built from the other scripts' outputs | ported with changes: writes new files instead of rewriting its inputs in place |
| `afdc_partners.py` | which halls share Arrillaga's rotating dishes, by period | ported with changes: the maleeka week (2025-11) is gone, so that period has no row |
| `similarity.py` | same-day Jaccard between halls, dishes served at one hall only, the "template" hall | ported with changes: rotating = not `is_always_on`; source groups from `source_tier`; v1 terms |
| `similarity_checks.py` | robustness: Stanfood copying, Branner by month, allergen-free dishes, Stanfood vs official on the same dates | ported with changes: `source_rows` replaces `all_source_rows`; a missing allergen field is no longer counted as "no allergen" |
| `signature.py` | which dishes are over-represented at one hall | ported |
| `menu_size.py` | dishes per service by hall, meal, source, term; weekday/weekend; end of term; Thanksgiving week | ported with changes: size = `n_offerings - n_placeholders` in the default scope (menus of 3 dishes or fewer are left out) |
| `menu_size_check.py` | is Stanfood's jump in menu size from AY24-25 to AY25-26 real? | partly ported: the maleeka window cannot be checked (not a v1 source); forecasts are excluded from the official windows |

Nothing was left unported. Each script's docstring states its own changes.

## What changed from the old table

All scripts were run on 2026-11-29 against the tables in `data/build/` as built then. "Old" is the
saved log or chart table of the old run (`~/stanford-dining-data-exploration/analysis/halls_ops/`)
and the figures `research/10-explainer-angles.md` cites from it.

| figure | old | new | cause of a material change |
|---|---|---|---|
| Collector captures re-parsed | 7,028 | 7,280 (menu dates 11-01 to 12-05) | later data |
| Six-days-ahead menu identical to the served one (collector / NeilMin / matmat202) | 0.563 / 0.594 / 0.660 | 0.578 / 0.594 / 0.660 | collector: one more served day (424 services at lead 6, was 403); NeilMin and matmat202 read the same files |
| One day ahead identical (same three) | 0.777 / 0.834 / 0.898 | 0.788 / 0.834 / 0.898 | as above |
| Services with a substantive change, collector, lead 6 to lead 1 | 0.422 to 0.215 | 0.408 to 0.205 | as above, and staple = `is_always_on` (station churn share at lead 6: 0.186, now 0.191) |
| Substantive change at lead 6 by meal (B / L / D) | 0.13 / 0.53 / 0.53 | 0.13 / 0.52 / 0.52 | none material |
| Same, Ricker / Arrillaga | 0.69 / 0.14 | 0.69 / 0.14 | none |
| Changed services: J(plan, 35 days earlier) vs J(served, 35 days earlier) | 0.563 vs 0.478 (616 services) | 0.578 vs 0.493 (587) | 45 of the 47 services that lost their earlier menu point at Ricker 2026-08-17 to 09-14, which v1's curated schedule marks `unscheduled` (summer) |
| Share of those where the plan matches 35 days earlier better | 0.487 | 0.454 | same as above |
| Fall 2026 official services; Casper phantoms; Casper's share | 1,714; 73; 0.382 | 1,600; 68; 0.386 | v1 keeps no forecasts (134 collector services, 11-30 to 12-05, are forecasts only) and no matmat202 rows |
| Casper phantom breakfasts | 68, 09-28 to 12-04 | 63, 09-28 to 11-29 (plus 6 forecast-only, 11-30 to 12-05) | no forecasts in `services` |
| Other halls' phantoms (five 2026-09-15 breakfasts) | 1 each | 0 | the curated schedule marks 09-15 to 09-17 `unknown` (fall hours began 09-18), not `unscheduled` |
| Stanfood services ruled out by the schedule | 738 (495 closed + 243 outside hours) of 16,157 | 1,485 `unscheduled` of 16,389 | curated schedule; the largest groups are Branner in the academic year (404) and Wilbur in summer (295) |
| Rotating dinner dishes served at one hall only (fall 2026 official) | 0.747 | 0.748 | none |
| Arrillaga closest to all others, fall 2026 dinners / lunches / breakfasts | 0.53 / 0.69 / 0.98 | 0.53 / 0.70 / 0.95 | none material |
| Fall 2026 dinner, mean pairwise J | 0.173 | 0.171 | none |
| Core-6 halls, fall 2026 breakfast J (days) | 0.508 (53) | 0.586 (76) | v1's default scope keeps `weekend_breakfast`; the old `ok` filter dropped weekend breakfasts |
| Stanfood vs neilmin, same dates: breakfast J; correlation across pairs | 0.487 / 0.408; 0.972 | 0.563 / 0.471; 0.977 | weekend breakfasts kept, as above |
| Branner fall 2026, share of dishes with no top allergen | 0.704 | 0.704 | none (other halls move by up to 0.03: rows of unscheduled services are left out) |
| Fall-2026 signature dishes still at least 80% exclusive in Stanfood AY25-26 (Wilbur / Stern) | 0 / 5 | 0 / 7 | default scope; Wilbur still has none |
| Published hall-meal-hours per week, Fall 2023 to Fall 2026; services per week | 434 to 361; 153 to 134 | 434 to 361; 153 to 134 | same hours archive |
| Neilmin vs Stanfood, same services 09-21 to 10-31: mean dishes | 15.1 vs 15.0 (789 services) | 14.5 vs 14.4 (853) | the 64 added services are weekend breakfasts (about 7.4 dishes), kept by the default scope; the 789 scheduled ones still give 15.1 vs 15.0 |
| flammingfrost / kevintran vs Stanfood, mean dishes | 10.7 vs 10.4 (188 services) / 10.5 vs 10.2 (370) | 10.4 vs 10.2 (198) / 10.3 vs 10.2 (136) | kevintran: its forecast rows (captured days ahead) are excluded; flammingfrost: 10 more services pass the v1 schedule rule (not checked further) |
| maleeka vs Stanfood, 2025-11-08 to 14 | 11.9 vs 13.0 | not computed | maleeka is not a v1 source |
| End of term, Stanfood weekday dishes relative to weeks 2 to 6, final week (B / D / L) | 1.127 / 1.004 / 0.956 | 1.095 / 0.999 / 0.952 | none material |
| Thanksgiving week 2026 (11-21 to 11-29), services counted | Ricker 9 on 6 days; Florence Moore 5 on 4 days (old cut-off 11-28) | Ricker breakfast every day and all meals 11-28/29; Florence Moore breakfast and lunch on 11-21/22, all meals 11-28/29 (`ops_check.py`) | weekend breakfasts kept; one more day of data |

What no longer holds, or cannot be checked: the two old phantom reasons (`hall_closed_per_hours`,
`outside_published_hours`) cannot be separated on v1; the five 2026-09-15 breakfast "phantoms"
are not phantoms under the curated schedule; the maleeka comparison is gone. Every other figure
above holds within a few points.

## Files outside the repository

`extra_input()` reads these from `~/stanford-dining-data-exploration` (or `DINING_EXPLORATION_DIR`);
a script stops with a message naming the file when it is absent.

| script | file |
|---|---|
| `parse_captures.py` | `data/raw/` (the collector's raw pages, one per capture; 71 MB) |
| `planned_vs_served.py` | `external-datasets/NeilMin__better-stanford-dining-menu/recovered/menu_revisions.csv.gz`, `external-datasets/matmat202__stanford-dining-menus/recovered/site_snapshots_all.csv.gz` |
| `pvs_intraday.py` | `external-datasets/NeilMin__better-stanford-dining-menu/recovered/menu_revisions.csv.gz` |
| `ops_calendar.py` | `external-datasets/hours-history/hours.csv` |

`pvs_cycle.py`, `pvs_detail.py` and `example_versions.py` read only what `planned_vs_served.py`
and `parse_captures.py` wrote, so they need those inputs indirectly; `ops_check.py` and
`chart_tables.py` likewise depend on `ops_calendar.py`. The old pipeline's
`all_source_rows.parquet` and `coverage.csv` are no longer read: `source_rows`,
`source_coverage` and `services` replace them.
