# Menu collector (GitHub Action)

The official menu site (<https://rdeapps.stanford.edu/dininghallmenu/>) shows today and the next six days, never the past, and the pipeline counts a menu only when it was captured on the day it was served (an earlier capture is a forecast and is left out). So a day nobody captured is lost for good. Menus have been collected by an hourly job on the owner's laptop (`~/stanford-dining-data-exploration/collector/collect.py`); this folder is a second collector that runs on GitHub, so a day with the laptop off is not lost. It also keeps [Stanfood](https://stanfood.live) up to date, with its maintainer's agreement.

| file | what it does |
|---|---|
| `collect_official.py` | sweeps the official site: every hall × meal × day on offer, or a subset |
| `collect_stanfood.py` | fetches one day from Stanfood (today by default), or past days |
| `pull_collected.sh` | copies what the Action collected into `data/collected/`, where the pipeline reads it |
| `../../.github/workflows/collect-menus.yml` | the Action: runs both collectors three times a day and commits the files |
| `tests/` | tests on saved pages and responses (no network) |

## Commands

| shortcut | what it runs | what it does |
|---|---|---|
| `just collect-pull` | `tools/collector/pull_collected.sh` | Copies the `collected-data` branch into `data/collected/` for the next `just data-build` |
| `just collect-official --out DIR` | `uv run tools/collector/collect_official.py --out DIR` | One sweep of the official site into `DIR` (add `--only-hall Arrillaga`, `--only-meal Lunch`, `--only-date 2026-11-10`; each repeatable) |
| `just collect-stanfood --out DIR` | `uv run tools/collector/collect_stanfood.py --out DIR` | Today's Stanfood menu into `DIR` (`--date D`, repeatable, or `--from D` for every day from `D` to today) |
| `just collect-test` | `uv run --with requests --with beautifulsoup4 python -m pytest tools/collector/tests` | The collectors' tests |

The scripts declare their two libraries inline, so `uv` is all they need. You rarely run them by hand: the Action does. A local run is for checking something, into a scratch folder, never into `data/collected/` (the next pull replaces that folder).

## What runs, and when

The Action runs at **11:00, 17:00 and 22:30 Pacific Standard Time** (November to mid-March). GitHub's schedule is in UTC and ignores daylight saving, so from mid-March to early November each run comes an hour later (12:00, 18:00, 23:30). GitHub can also start a scheduled run late when it is busy. It can be run at any time from the Actions tab (Collect menus → Run workflow).

- **11:00**: the official site's whole window, today and six days ahead (about 253 requests, 5 to 6 minutes at 1.2 s apart), and Stanfood for today.
- **17:00 and 22:30**: today only, on both sites (37 requests to the official site). The 22:30 capture is the day's last.
- A manual run does the whole window.

Each run checks out `main` for the scripts and the `collected-data` branch for the files, runs both collectors, appends a line to `runs.jsonl`, and commits to `collected-data` if anything changed, with a message such as `Collected 2026-11-10 (Pacific): official 150 ok, 102 empty, 0 error; stanfood 1 day(s), 345 rows`. Nothing is ever committed to `main`. One run never overlaps another.

## The `collected-data` branch

An orphan branch (no history in common with `main`), created by the first run:

```
official/menus/YYYY-MM-DD.json                        one file per menu date, the laptop collector's format
official/raw/YYYY-MM-DD/<Hall>__<Meal>__cYYYY-MM-DD.html.gz   the page behind each same-day capture
stanfood/raw/YYYY-MM-DD.json                          the day's response, the Stanfood mirror's format
runs.jsonl                                            one line per run: both collectors' summaries
```

**Official day files** are what `collect.py` writes to `data/menus/` (checked byte for byte by rewriting all 16 laptop files), so the pipeline's `collector` adapter reads them unchanged. Per hall and meal ("slot") a file holds the menu as last captured, `latest_capture` (the date of that capture; a slot is a same-day capture when it equals the file's date), and `captures[]`, one entry per collection day with its status, item count and a fingerprint of the menu. Each entry here also records `collected_at`, the Pacific time of the capture, which the laptop's files do not have.

What a new capture of a slot replaces, exactly (`record_capture()` in `collect_official.py`):

- `captures[]` keeps one entry per collection day. A capture made on a day that already has an entry replaces that entry, so the 22:30 capture replaces the 11:00 one; earlier days' entries are kept, and `n_distinct_versions` is recounted from them.
- The slot's menu (`status`, `header`, `latest_capture`, `items`, `page_notes`) becomes the new capture's, unless the new capture is older than the one shown. So a forecast never replaces a same-day capture.
- A slot whose request failed is left as it was.

**Raw pages.** Only the pages behind same-day captures are kept: they are the evidence for what the pipeline counts, about 0.21 MB a day gzipped (measured on three days of the laptop's pages). Every page of a full sweep would be 1.5 MB a run. The two encrypted form tokens (`__VIEWSTATE`, `__EVENTVALIDATION`) are blanked before saving: they change on every response and hold no menu data, and without them an unchanged menu saves identical bytes, so the second and third runs of a day add almost nothing to the branch.

**Stanfood files** are the app's response saved exactly as the mirror in `external-datasets/stanfood/raw/` stores it (a re-fetch of 2026-10-30 was byte-identical to the mirror's file). One request per day collected; photos are not downloaded.

## Getting the files into the pipeline

```sh
just collect-pull      # tools/collector/pull_collected.sh
just data-build        # uv run tools/pipeline/build.py
```

`pull_collected.sh` fetches `collected-data` from `origin` into `origin/collected-data` and unpacks its files into `data/collected/` at the top of the checkout, replacing what was there. The branch you are on is not touched. The pipeline reads `data/collected/` when it exists (`DINING_COLLECTED_DIR` points it elsewhere) and is unchanged when it does not. How it merges the two archives, slot by slot for the official site and day by day for Stanfood, is in `agents/data-pipeline.md` §3.1.

## Backfilling Stanfood

The Stanfood mirror ends on 2026-11-01, and the Action fetches only today. Stanfood keeps past days, so the gap can be fetched later, once: in the Actions tab, run Collect menus with **stanfood_from** set to `2026-11-02`. That run fetches every day from then to today (one request per day) and commits them like any other run. The same works for any day a run missed. The pipeline dates the attributes of an Action file by the file's own date; for backfilled days the true retrieval date is in that run's `runs.jsonl` line.

## After the first push (once)

Scheduled workflows run only from the repository's **default branch**. So:

1. Push `main` (with `.github/workflows/collect-menus.yml`) to GitHub, and make sure `main` is the default branch (Settings → General → Default branch).
2. Run it once by hand: Actions → Collect menus → Run workflow. This creates the `collected-data` branch.
3. Check that run (below). From then on it runs on schedule.

If the push step fails with a 403, allow the Action to write: Settings → Actions → General → Workflow permissions → Read and write.

What to check on the first run:

- The job is green, and the official step's last line reads like `official 2026-11-10: 253 requests; slots 150 ok, 102 empty, 0 error`.
- The `collected-data` branch exists, has no `main` history, and holds `official/menus/` (seven day files), `official/raw/<today>/` (about 36 pages), `stanfood/raw/<today>.json` and a one-line `runs.jsonl`.
- `just collect-pull && just data-build` runs, and `data/build/1_inputs.json` lists `data/collected/...` files.
- The run took about 6 minutes; the 17:00 and 22:30 runs about 1 to 2 minutes each. GitHub bills each run rounded up to the minute, so about 10 minutes a day, about 300 a month, of the 2,000 free minutes a month for private repositories.
- After the first 17:00 run: a second commit, and today's slots in `official/menus/<today>.json` now have a later `collected_at`.

## When a run fails

A failed collector fails the job (a red mark in the Actions tab, and GitHub's usual email), but whatever either collector saved is still committed. Open the run and read the failed step's log.

- **Official, exit 1**: some slots failed after retries; their names are listed in the log. The rest are saved, and the next run tries again. Nothing to do unless it repeats.
- **Official, exit 2**: the run stopped with one line saying why, for example `site changed: the menu page has no __EVENTVALIDATION field`, or three slots in a row refused. Open the site in a browser. If it looks different, the form flow has changed and `collect_official.py` needs updating (its comments say what each step expects; the site's traps are described in `~/stanford-dining-data-exploration/research/05-official-site.md`). If the line says the site's window and the clock disagree about today, it was a run right at midnight; the next run is fine.
- **Stanfood, exit 1**: the day could not be fetched. The next run fetches today again; a day that was missed entirely can be backfilled as above.
- **The push failed**: see the 403 note above. Nothing was lost except that run's capture; the next run collects again.

The laptop collector is independent of all this and keeps running; the pipeline uses whichever archive has the better capture of each slot.
