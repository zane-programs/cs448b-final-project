# 02 - Code hosts & dataset hubs (searched 2026-11-01)

Method: `gh search code` on rdeapps.stanford.edu, dininghallmenu, lstLocations, lstMealType, MainContent$lstDay, clsMenuItem, btnRefresh, hall-name strings ("Gerhard Casper Dining", "Florence Moore Dining", ...); `gh search repos` (20 varied queries, sort updated+created); `gh search commits`; forks API; Software Heritage origin search; GitLab API; Hugging Face API; one web search for Kaggle/gist/Devpost.
Older-system fingerprints (FoodPro, netnutrition, stanford.campusdish.com, dining.stanford.edu, btnRefresh) returned nothing relevant on GitHub code search.

## HIGHLIGHTS: new stored data (all mirrored in external-datasets/)
| Source | Dates | Halls | Notes |
|---|---|---|---|
| FlammingFrost/Dining-Hall-Explorer | 2025-03-17 -> 03-29 (13 d) | all 9 | full ingredients/allergens/trace/diet JSON, per meal incl. Brunch. IN GAP |
| maleeka-raddygala/Dining_hall_rec | 2025-11-08 -> 11-14 (7 d) | 7 (no Casper/EVGR) | Postgres INSERT dump, full allergens. IN GAP |
| kevintran-git/stanford_food | 2025-05-06 -> 05-29 (git-history snapshots) | up to 9 | full; already mirrored by another agent as kevintran-stanford_food. IN GAP |
| mayahg/entree.today (fork) | api.json history 2023-05-23 -> 2024-09-29 (476 dates) | Arrillaga | dish names only (entrees/sides); 24 dates absent from FoodsFinal.csv recoverable; also older Foods.csv 2022-05-11 -> 2023-02-11 |
| davidmaemoto/StanfordNutrition | 2 snapshots 2024-01-15, 2024-04-11 | all 9 | calories/macros per dish, no ingredients/allergens |
| Deanbarrow10/savor | 2026-02-15 Wilbur Lunch only | 1 | one day in gap; rest synthetic |

Total gap coverage found here is tiny (~40 days of 2025 out of ~21 months); the ~2025-01..2026-09 gap remains mostly unfilled. Nothing found pre-2022 or non-Arrillaga before 2025.

## All candidates examined
- https://github.com/FlammingFrost/Dining-Hall-Explorer - FastAPI hackathon app; STORES data, 2025-03-17..29, 9 halls. Last push 2025-04-03; no later data.
- https://github.com/maleeka-raddygala/Dining_hall_rec - "RedPlate" hall ranking; STORES SQL dumps 2025-11-08..14.
- https://github.com/kevintran-git/stanford_food - menu page; STORES JSON overwritten 8 commits 2025-05-06..26.
- https://github.com/mayahg/entree.today - fork of noah-schechter's entree.today (commits author noah-schechter; upstream brandonlieu2001/entree.today stops 2024-02-07, fork runs to 2024-09-29). STORES (see above). Upstream repo itself: Foods.csv only 2022-05..2023-02, 654 commits; scraper uses Firestore (secret), so Firestore is the real DB (not public).
- https://github.com/davidmaemoto/StanfordNutrition - Selenium nutrition scraper, 2 snapshots (2024).
- https://github.com/Deanbarrow10/savor (fork Wenjix/savor) - food-waste hackathon; one day.
- https://github.com/NeilMin/better-stanford-dining-menu, matmat202/stanford-dining-menus, jjang-07/stanford-dining, eiiot/dining.stanf.org - already known. Neither NeilMin nor matmat202 has forks.
- https://github.com/twosodium/stanfordhungry (2024-08..10) - scraper, no data files.
- https://github.com/Timothy2105/stanfood-prototype (2024-06..12) - RN app + scraper, no data files.
- https://github.com/andrewtclim/lunch_buddy (2026-03..05) - ML recsys; scraper + `scraper_prod_log.txt` (log only); large experiment JSON not menu data. Not mirrored.
- https://github.com/tigerstrake/Stanford-Dining (2026-05..10) - only two HTML test fixtures (wilbur_lunch 2026-05-11, hours 2026-09-25); no real store.
- https://github.com/anishanne/stanford-dining-mcp (2026-02) - live-scrape MCP, no data.
- https://github.com/EndoHealth/campus-dining-api (2026-06..07) - multi-school API, official-html provider, no data.
- https://github.com/varundesai10/stanford-menu-bot (2024-10) - bot, no data.
- https://github.com/fuermosi777/stanford-menu (2026-05) - email-menu script, no data.
- https://github.com/rayanical/dining-bot (+dinio, dining-bot-publish) - not Stanford-specific enough / no data checked in tree.
- https://github.com/Josssiiiah/PlateShare (2022-08) - Expo app, no data. jkeck/stanford_menus (2018) = Ruby gem for Stanford *Libraries* nav menus (irrelevant). diveesh/the-menu-stanford (2015) - iOS app, no data files seen.
- https://github.com/rhaque1234/WasteRA, afschamp/Plasticlist-analysis, anandupender/ford, siyagoel/Serena, GhostOf0days/Reddit-Data-Scraper - mention rdeapps/Stanford food but not menu stores.
- Other-school hits (Cornell/UCLA etc.) ignored.

## Dead ends
- Hugging Face datasets search (stanford dining / menu): 0 results. GitLab public search: 0. Software Heritage origin search for stanford+dining/arrillaga/rdeapps: nothing relevant (no archived deleted dining repos found; search is keyword-limited and unreliable). Kaggle/Gist/Devpost: one web search, nothing Stanford-specific (not exhaustive; Kaggle/Devpost are JS-heavy).
- GitHub commit search "rdeapps", "arrillaga menu": only the above.
- Not checked: private repos, student GitHub orgs not indexed by search, Firestore backing entree.today (private).
