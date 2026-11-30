# 01 - Web archives (README lead #5)

## Bottom line
Web archives yielded **no historical menu data for the official site**, nothing in the 2025-01 -> 2026-09 gap, and nothing pre-2022
beyond hall/date-window metadata. The hoped-for "each Wayback snapshot = a day's menu" does not hold: the GET page is an empty form.
Only 5 entree.today homepage captures contain a menu, all inside already-held dates.

## Why the official-site snapshots are empty
`/dininghallmenu/` GET returns hall, day, meal dropdowns with a blank selected value and no menu markup (verified on all 74 distinct captures:
0 dish elements). The menu is rendered only on POST (VIEWSTATE + Refresh). Crawlers don't POST. The snapshots do document the form over time:
- Day-dropdown window: 6 options (e.g. 3/27-4/1/2020) until ~Oct 2022; 7 options (today+6) since 2022-10-17 capture.
- Hall list: 8 halls + `YME` (2020-03), EVGR added by 2020-12, `YME` removed by 2022-01-22. 9 halls since (a label-text change in Jul-2025 captures only).
- Meals constant: Breakfast/Lunch/Dinner/Brunch.
- Menu app has existed on the host since at least 2020-03-27 (first capture); earlier URL space on host is /camps, /MyMealPlan, /HRApps (unrelated).

## CDX enumeration (web.archive.org, run 2026-11-01)
| Pattern | Captures | Notes |
|---|---|---|
| rdeapps.stanford.edu/* (whole host) | 2,231 (2017:62 2018:66 2019:9 2020:221 2021:226 2022:282 2023:73 2024:154 2025:790 2026:348) | by app: dininghallmenu 1,423; camps 271; MyMealPlan 252; robots.txt 142; HRApps 97 |
| rdeapps.stanford.edu/dininghallmenu* | 1,424 (2020:88 2021:110 2022:104 2023:64 2024:104 2025:718 2026:236) | mostly JS/CSS/PNG assets + revisits |
| ...dininghallmenu/ page, status 200 | 75 captures / 74 distinct timestamps / 74 distinct digests | 2020:5 2021:8 2022:5 2023:4 2024:8 2025:34 2026:11. All downloaded, all empty forms. 2025 snapshots span 2025-01-14..2025-12-07 (approx 1-2/month), 2026: Jan, May, Sep, Oct. |
| entree.today/* | 48 (2018:1 2022:3 2023:2 2024:27 2025:13 2026:2) | only paths: / , /hamm (3), about assets, FinalFinal50.png, output.css, .well-known probes (404). **No CSV/JSON/hall pages captured; FoodsFinal.csv never captured**, no /data, no sitemap. |
| dining.stanford.edu/* | ~0 useful | only robots.txt and a /schwab page; 2001-2020 root = 302 redirects. CDX for this host also repeatedly 504'd, so enumeration is weaker than the others. |
| rde.stanford.edu/* | thousands (Drupal site, 2012-2026) | dining pages are /dining-hospitality/* prose (locations, hours, meal plans, alumni cafe). No menu paths found; filter-by-menu query timed out (504), so not exhaustively checked. |
| hds.stanford.edu, web.stanford.edu/dept/hds/ | 1998-2015 stubs | Housing & Dining Services era; no menu pages seen. |
| stanford.nutrislice.com, stanford.campusdish.com, hdining/foodpro/menus/netnutrition/diningmenu.stanford.edu | 0 | no captures (several queries returned Wayback 'temporarily offline' pages; the ones that answered were empty) |

Pre-2020 menu system: **not identified**. No candidate hostname had captures; a web search found nothing naming NetNutrition/FoodPro for Stanford. A Stanford Review piece (stanfordreview.org/dining-fresh-or-foul/, undated) says online menus were new and showed only selected items. Treat as open.

## entree.today captures (14 html captures; raw saved)
- Menu-bearing homepage captures: 2022-09-26 (Lunch), 2024-07-31 x2 (Lunch, identical), 2024-08-25 (Brunch), 2024-08-26 UTC (Dinner), 2024-12-23 (stale 12-13 dinner). Parsed to menus.csv (68 rows). No new dates vs FoodsFinal.csv.
- 2025-03-12 onward: sunset/About page ("operated from May 11, 2022 to December 13, 2024 ... 160,109 ingredients ... 21,972 dishes ... 875 days").
- /hamm: weekly student-run Hammarskjold dinner free text (captured 2025-06-16, 2025-07-20, 2026-02-15; page content is identical in all 3 - the June 2025 week, i.e. stale).
- Lead for the author-tracing agent: the page's counter.dev tracking snippet has `user:"NoahSchechter"`, plausibly the entree.today owner (unconfirmed).

## Common Crawl and archive.today
- Common Crawl: `index.commoncrawl.org/collinfo.json` listed 129 crawls, but all CDX queries then 504'd or got connection refused (my threaded attempt may have tripped rate limits). **No CC data obtained - unresolved, retry later.** Even if CC has any, the same argument applies: crawlers GET the empty form.
- archive.ph / archive.today: connection failed from this environment (curl status 000). Not checked.

## Dead ends / recommendations
1. Wayback cannot backfill the gap. Don't spend more effort there for the official site.
2. The 2025 monthly empty-form captures only confirm the form/hall roster.
3. Retry Common Crawl and archive.ph from another network; also retry rde.stanford.edu menu-path CDX with smaller queries.
