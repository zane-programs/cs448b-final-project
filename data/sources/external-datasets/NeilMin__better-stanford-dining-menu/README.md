# NeilMin/better-stanford-dining-menu — mirror

- **Source:** https://github.com/NeilMin/better-stanford-dining-menu (live site stanford-dining.neilmin.com)
- **Cloned:** 2026-11-01 (local evening; HEAD commit time 2026-11-02T02:01:15Z), full history, `git clone` of all branches (only `main` exists)
- **HEAD:** `f3d56e2ee3169826a23ac9721a4f19e0bacc9553` ("data: pictures drawn on free runners, 2026-11-02"), 428 commits, first commit 2026-09-15T22:37:59-07:00
- **Layout:** `repo/` = the git clone (untouched working tree; code NOT run). `recovered/` = data extracted from git history by `pipeline/mine_git_history.py` + a hand transcription of gap-period PDFs.
- **Repo metadata (gh api, 2026-11-01):** 0 stars, 0 forks, no license, 1 maintainer, no releases, no tags. Actions: 372 runs; 48 artifacts (all unexpired, 2026-09-26 → 11-02): `github-pages` (built site = live window only), `shard-*` (dish images), `briefs`, `bakeoff-*` (image-model trials). **None holds menu data that is not in git** — not downloaded.

## Data coverage

| what | coverage |
|---|---|
| `data/menus/archive/YYYY/MM/YYYY-MM-DD.json` | **2026-09-15 → 2026-10-31**, 47 consecutive days, no missing dates (final snapshot of each day) |
| `data/menus/live/YYYY-MM-DD.json` | 2026-11-01 → 2026-11-07 (today + 6, provisional, overwritten 4×/day) |
| Halls | 8: arrillaga, branner, florencemoore, gerhardcasper, lakeside, ricker, stern, wilbur. **EVGR never** (in R&DE dropdown but no menu; config marks it inactive) |
| Meals | Breakfast, Lunch, Dinner. **No Brunch** — R&DE files weekend brunch under Lunch. Branner: Lunch/Dinner only, weekdays only (38–39 of 54 days). Gerhard Casper: no data on weekends; Breakfast on 41/54 days (dropped by R&DE 2026-09-18 → ~09-28). Stern Breakfast 51/54 |
| Counts | 54 dated files; 18,584 dish rows (16,193 in archive); ~343 dishes/day (270–400); 1,164 hall-meal services; 1,212 distinct dish names; 1,340 entries in `data/dishes.json` catalog, 1,316 generated images |

Also in `data/`: `specials.json` + `specials/*.pdf` (R&DE dinner-specials posters: Sep 14 → Nov 6 2026 parsed; **plus 3 un-parsed older posters from the 2025–26 gap**: Nov 17–28 2025, Mar 2–13 2026, Aug 3–14 2026 — transcribed into `recovered/gap_specials_from_pdfs.csv`), `stations.json` (per hall/meal station frequencies over 54 days), `hours_snapshot.json` (text of R&DE hours page), `source.json`, `zh.json` (Chinese translations), `briefs.json` (image prompts), `logos/`.

## Schema (`data/menus/*/*.json`)

```json
{"date": "2026-10-15", "scraped_at": "2026-10-15T16:05:26-07:00",
 "halls": {"arrillaga": {"Breakfast": [
   {"name": "Steel Cut Oatmeal", "recipe_id": "3849426", "description": "", "ingredients": "steel cut oats",
    "allergens": [], "trace_allergens": [], "tags": ["gluten-free","vegan","halal"], "order": 0}, ...]}}}
```
`allergens` / `trace_allergens` ∈ {COCONUT, EGG, FISH, MILK, PEANUTS, SESAME, SHELLFISH, SOY, TREENUTS, WHEAT} (+ R&DE placeholder `TRACEALLERGENS` on 91 rows). `tags` ∈ {vegan, gluten-free, vegetarian, halal, kosher}.

## Recovered from git history (`recovered/`)

- **No extra days.** The first commit (2026-09-15 22:37 PDT) already contains 09-15…09-21; nothing earlier ever existed in the repo, and every date that was ever in `live/` (or the pre-2026-09-17 flat `data/menus/`) made it into `archive/`.
- **896 distinct historical versions** of the 54 day-files (1–23 per date). `history_summary.csv` lists per date how many versions existed and how many dishes appear only in superseded versions.
- **2,464 dish-entries that R&DE listed in an earlier forecast but removed/replaced before the day** (`menu_revisions.csv.gz`, `in_final=False`), e.g. Gerhard Casper Breakfast on 09-21…09-23 and Stern Breakfast on 09-25…09-27 were on the menu days ahead and then withdrawn. Useful for "planned vs served" analysis; NOT merged into `data/unified/dishes`.
- `gap_specials_from_pdfs.csv`: 35 rows of hall × week dinner specials for Nov 2025, Mar 2026, Aug 2026 (summer: only Stern, FloMo, Ricker listed; Thanksgiving week 2025 most halls closed).

## Caveats

- `description` is always empty; 942 rows have no ingredients (stations like "Burger Bar", "Chef's Choice …").
- **Halal tag disappears on 2026-10-20** for every hall (both this repo and matmat202 agree): upstream stopped emitting it; treat halal after that date as unknown.
- A day's archive file is its *last* scrape (up to 4/day); R&DE edits menus intraday, so earlier versions differ (see above).
- Hall-specific variants exist (e.g. Branner allergen-free versions with same name) — key on (date, hall, meal, name).
- Hobby project, could vanish: this mirror is the backup.
