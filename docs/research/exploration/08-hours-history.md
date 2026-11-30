# 08 - Hall hours history (R&DE published hours, 2020 -> 2026-11)

Data: `external-datasets/hours-history/hours.csv` (+ closures.csv, README.md there). Run 2026-11-01.

## Sources
1. Wayback captures of R&DE's hours page (`rde.stanford.edu/dining/dining-locations-hours`, moved to `/dining-hospitality/dining-locations-hours` by 2023-10). 52/52 new-path captures, 124 of 704 old-path captures (>=14-day sample), 9+ per-hall Casper pages.
2. matmat202 `data/site.json` history (43 commits, 2026-10-17 -> 11-01; only 2 distinct hours versions, see below).
3. eiiot/dining.stanf.org `app/diningHalls.ts` (commits 2024-09-26 -> 10-02): a hand-typed table, not an archive.
4. Stanford Daily: 2023-10-05 "Hot breakfast disappears at select dining halls"; 2025-10-19 "Why Casper Dining ended weekend brunch"; 2022-10-04 "On the menu: updated campus dining options for 2022".
5. User reports (2026-11-01): Casper weekday L+D only since at least AY2025-26; Casper served weekend meals in AY2024-25.

## Gerhard Casper
| Capture range | Published schedule |
|---|---|
| 2021-09 -> 2022-06 | Mon-Fri Breakfast 7:30-9:00, Lunch 11:00-1:30, Dinner 5:00-7:00 (8:00 from fall 2022); Sat-Sun Brunch 10:30-1:30 + Dinner. Closed in summer and between quarters. |
| 2022-10 -> 2024-05 | same, dinner to 8:00. Oct 2023 label "Continental Breakfast" (Daily 2023-10-05: Casper, Ricker, FloMo dropped hot breakfast for "enhanced continental"). |
| 2024-09-12 -> 2025-06-13 | Mon-Fri Breakfast 7:30-9:00 ("Opens for Continental Breakfast on 09/20"), Lunch 11:00-1:30, Dinner 5:00-8:00; Sat-Sun "Brunch/Lunch" 10:30-1:30 + Dinner 5:00-8:00. Summer 2025: "Closes after Dinner service June 11th". |
| **2025-10-10 -> 2026-10-05** | **Mon-Fri Lunch 11:00-1:30 + Dinner 5:00-8:00 only.** No Breakfast, no weekend. Same Fall 2026 ("Fall Hours Begin Friday, September 18th"). |

Answers:
- **Breakfast / weekend ever published?** Yes. Every archived capture from 2021-09 through 2025-06-13 lists weekday Breakfast (hot until fall 2023, then continental, still labeled "Breakfast" in 2024-25) and weekend Brunch + Dinner. So the site's 13-item Casper Breakfast is a leftover of services that ended after Spring 2025; for 2022-05 -> 2025-06 weekday breakfast and weekend meals are *published* services (whether a dish list was served on a given day is a separate question).
- **Weekday-only since?** Between **2025-06-13** (last capture with breakfast+weekend) and **2025-10-10** (first capture without; Fall 2025). Wayback has no Casper/hours capture in that window (checked the CDX for `rde.stanford.edu/dining-hospitality*` 2025-06-14..10-09; the Casper page has none; Branner/FloMo/Wilbur/home captures from Aug-Sep 2025 carry no Casper info). Daily (2025-10-19) confirms R&DE closed Casper on weekends "for the 2025-26 school year", ending weekend brunch, tied to expanded Branner hours. User confirms AY2024-25 weekend service. So the switch is effectively the **start of AY2025-26 (Fall 2025)**; exact day unknown.
- **Breakfast in 2024-25?** Published yes (weekday 7:30-9:00 through 2025-06-13). Whether it was actually served is not verifiable from archives; the user does not know. Weekday breakfast disappeared in the same Fall-2025 change.
- Casper summers: not listed on the Aug-2024 summer capture (summer 2024 status unverified; the 2024-05-18 capture does show a Summer Casper block); closed summer 2025 after June 11.

## EVGR
- Weekday only (Mon-Fri) in every capture. Lunch 11:00-1:00 and Dinner 5:30-8:00 (2021-01 -> 2022-10); lunch to 1:30 from spring 2022; dinner 5:00-8:00 by Fall 2022; **dinner shortened to 5:00-7:00 from Fall 2023** (2023-10-14 capture).
- Fall 2024 capture (2024-09-12/24) lists Dinner only (pre-opening notices; Lunch absent); lunch back by 2024-12-05 (11:00-1:30) and through 2025-06-13.
- **From Fall 2025 (2025-10-10) onward: Dinner 5:00-7:00 only, no lunch** (and Fall 2025-Spring 2026 same). EVGR Pub (Thu-Sat 5pm-12am in 2023; "Wed-Sun" in Daily 2022) is separate and excluded.
- Never weekend service in the archive.

## Branner
- Mon-Fri Lunch 11:00-1:30 + Dinner 5:00-7:00 in **every** capture from 2021-09 through 2026-10 (unchanged). Never breakfast, never weekend in R&DE pages. Closed until a few days into each quarter (e.g. "Opens for Lunch on 09/20", Sept 2024). The Daily (2025-10-19) says Branner "expanded" meal options and hours, and is now allergen-free, but the R&DE page shows no change in published times; matmat202's first commit had Branner weekend L+D, removed next day (placeholder).

## Other halls (weekend/breakfast pattern)
Arrillaga, Lakeside, Wilbur, Stern, FloMo, Ricker: weekday Breakfast/Lunch/Dinner; weekend Brunch (labeled "Brunch" until mid-2024, "Brunch/Lunch" since 2024) + Dinner, throughout. Weekend brunch starts 9:00/9:30 (AFDC, Lakeside) or 10:30 (others) to 1:30. Summer 2024 listed weekend "Breakfast 7:00-9:30" + Lunch 10:30-1:30 for AFDC/FloMo/Stern (published as such).

## Using this to flag menu services
- Weekend "Breakfast" is not a published meal outside Summer 2024 (7:00-9:30 at AFDC/FloMo/Stern/Lakeside); weekend Breakfast on the menu site = Brunch served under the Breakfast tab or phantom (published weekend slot = Brunch).
- Casper: flag Breakfast always from 2025-10 (likely from 2025-09 start of AY) and all weekend from the same point; EVGR: flag Lunch from Fall 2025; Branner: flag Breakfast and weekends always.
- Dates between quarters/holidays: see closures.csv; not fully covered.

## Gaps / not done
- Old-path captures not downloaded (580 of 704) - hours only changed rarely, but quarter-change dates for 2022-23 are bounded loosely. Gaps in coverage listed in the dataset README.
- R&DE seasonal hours PDFs (e.g. `rde.stanford.edu/sites/default/files/Dining/PDF/20221129_Winter_Hours_8.5x11.pdf`, `2025-11/2025_SDHA_Thanksgiving Hours_Dining.pdf`) surfaced in search but not downloaded/parsed.
- eiiot's repo has no history before 2024-09-26, so no earlier hours.
