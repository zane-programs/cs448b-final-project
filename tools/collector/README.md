# Menu collectors

Two scripts gather menus. Both run on the laptop; nothing runs on GitHub.

| file | what it does | where it writes |
|---|---|---|
| `collect.py` | sweeps the official R&DE menu site every hour (a launchd job) | the laptop archive, `~/stanford-dining-data-exploration/data/` |
| `collect_stanfood.py` | fetches days from [Stanfood](https://stanfood.live), by hand, with its maintainer's permission | `data/collected/stanfood/` in this repository |
| `tests/` | tests of `collect_stanfood.py` on saved responses (no network): `just data-test` | |

How the menus reach the pipeline:

```sh
just data-sync     # copy the parsed menus from the laptop archive into data/sources/ (tracked)
just data-build    # rebuild the tables
```

The laptop archive stays outside the repository on purpose: an hourly job should not write into
a git checkout, and its raw pages (71 MB and growing) are not something to track. `just data-sync`
copies only the parsed day files, `data/menus/*.json`.

**`collect.py` here is the versioned copy** of `~/stanford-dining-data-exploration/collector/collect.py`
as of 2026-11-29. The launchd job still runs that original file. To run this copy instead, change
the script path in `~/Library/LaunchAgents/edu.stanford.dining-collector.plist` to this file and
reload the job; it writes to the same archive (`DATA_DIR` at the top of the script), so nothing
else changes. Until then, a fix made in one copy has to be made in the other.

## The official site: `collect.py`

`collect.py` sweeps the official R&DE menu site
(<https://rdeapps.stanford.edu/dininghallmenu/>) for **every hall × meal × day in the
7-day window** (today + 6 days, read from the site's own dropdowns, so new halls/meals
are picked up automatically), stores every raw response, and rebuilds parsed JSON.

Because the site keeps nothing in the past, **today's menu is gone tomorrow**. Run it
at least once a day. Each run re-captures the next 6 days too, so menu revisions are
recorded (see `captures` / `n_distinct_versions` in the JSON).

## Run

```bash
just collect                 # uv run tools/collector/collect.py: ~255 requests, ~5–6 min at 1.2 s/request
just collect --reparse       # offline: rebuild data/menus/*.json from data/raw
just collect --halls Arrillaga,Stern --days 2 -v   # subset/debug
```

Paths below are inside the laptop archive, `~/stanford-dining-data-exploration/`.

Dependencies (`requests`, `beautifulsoup4`) are declared inline (PEP 723), so `uv run`
handles them. Exit code is 0 on success and 1 if any combination still failed after retries.

## Output

```
data/raw/<menu-date>/<Hall>__<Meal>__c<collected-date>.html.gz  raw POST response (also kept for empty meals)
data/raw/_index/<collected-date>.html.gz                         landing page (dropdown lists)
data/menus/<menu-date>.json                                      parsed; built from ALL raw captures of that date
data/logs/collect-<collected-date>.log                           per-day log (DEBUG level)
data/runs.jsonl                                                  one summary line per run
```

`data/menus/<date>.json` → `halls.<Hall>.meals.<Meal>` has `status`
(`ok` = menu, `empty` = the hall doesn't serve that meal that day), `header`,
`latest_capture`, `captures[]` (each capture's date, item count and content fingerprint),
and `items[]`. Each item has:

| field | source on the page |
|---|---|
| `order` | position on the page |
| `name` | `h3.clsLabel_Name` |
| `item_id` | **hidden**: id of the hidden thumbs-up/down feedback widget (`idFeedback_<id>`). A recipe/product code: numeric (`4860996`), variant (`520454-02`), US Foods product (`USF#7328065`), or named (`afdcpizza2`, `SoupoftheDay`). Stable key for joining across days/halls. |
| `item_id_kind` | `numeric` / `numeric_variant` / `usfoods_product` / `named` |
| `description` | `.clsLabel_Description` (in a hidden row; empty so far) |
| `ingredients` | `.clsLabel_Ingredients` |
| `allergens`, `trace_allergens` | `.clsLabel_Allergens`, `.clsLabel_TraceAllergens` ("Made on shared equipment with") |
| `mindful` | `.clsMindful` (empty so far) |
| `diet` | `gluten_free`/`vegetarian`/`vegan`/`halal`/`kosher`, from the row CSS classes (`clsGF_Row`…) and icon images (`GF2`/`V2`/`VGN2`/`H2`/`K2.png`). As on the site, vegan items are **not** also flagged vegetarian. |
| `diet_combo` | the `clsDietCombo_*` class (e.g. `GFVGN`) |
| `icons`, `css_classes` | the raw icon `src/alt/title` and `li` classes, in case new codes appear |
| `hidden_text` | any text found inside `display:none` rows (empty so far — logged so we notice if R&DE starts sending hidden content) |

## Behaviour

* **Rate-limited** (min 1.2 s between requests, `--interval` ≥ 1.0), one connection.
* **Retries**: network errors/5xx/429 back off 5 → 10 → 20 s (4 attempts); an
  `ErrorPage.aspx` redirect or a response whose selected dropdowns don't match the request
  triggers a fresh GET of the form state and one retry.
* **Idempotent/resumable**: a capture is keyed by (menu date, hall, meal, Pacific collection
  date). Re-running the same day skips captures already on disk (`--force` to re-fetch); the
  JSON is always rebuilt deterministically from the raw files, so an interrupted run can just
  be restarted.
* **User-Agent must start with `Mozilla/5.0`** — with a non-browser UA, ASP.NET serves the
  down-level rendering (no `__EVENTTARGET`) and every POST bounces to `ErrorPage.aspx`.
* Storage: 253 files ≈ 2.4 MB gzipped per run (≈ 0.9 GB/year daily); JSON ≈ 0.3 MB per menu date.
* The window rolls at exactly 00:00 Pacific.

## Schedule — INSTALLED 2026-11-02

**One** launchd agent, `edu.stanford.dining-collector` (`~/Library/LaunchAgents/edu.stanford.dining-collector.plist`),
runs **every hour at :15**. Each run:
1. fetches every (menu date, hall, meal) in the 7-day window not yet captured today — after the day's first complete
   sweep this is a no-op costing **1 request / ~8 s**;
2. from **22:00 Pacific** on, also re-fetches *today's* menus if the saved capture is older than 60 min
   (`--refresh-today-after`, `--refresh-max-age`) → refreshed at 22:15 and 23:15, the final versions before the
   midnight rollover.

Design: a single job means there is nothing to queue — launchd coalesces any number of missed slots of a job into
one run on wake, and if a run is already in progress (e.g. a manual run) a new one **exits immediately** instead of
waiting and duplicating the same requests (`flock` on `data/.collector.lock`, non-blocking). Freshness checks make
any extra run near-free.

Logs: `data/logs/launchd.{out,err}`, `data/logs/collect-<date>.log`, `data/runs.jsonl`.
Disable: `launchctl bootout gui/$(id -u)/edu.stanford.dining-collector`.

### Sleep / offline behaviour
* **Asleep at a slot** → launchd runs the job once on wake (missed slots coalesce). **Powered off** → slot skipped.
* **Wake without network** (bag, Wi-Fi reconnecting) → the run waits for `rdeapps.stanford.edu:443` (poll 15 s, up to
  `--wait-network` = 600 s), then exits **75** with a `"status": "offline"` line in runs.jsonl. The next hourly slot retries,
  so the day is collected within ~1 h of being awake and online.
* **Network drops mid-sweep** → after 3 consecutive failures the run re-checks connectivity; if still down after the
  wait, it aborts (exit 75, `"status": "aborted_offline"`), keeping everything already saved. Next run fills in the rest.
* **Sleep mid-request** → the process is frozen and resumes; the in-flight request times out (45 s) and is retried.
* **Run frozen across midnight** (fixed 2026-11-29) → the site answers requests for the just-expired date with an
  *empty* menu, and the late-night refresh used to overwrite that day's good capture with it (lost the day-of version
  of 25 meals on 11-03, 11-21, 11-22). Now any request for a date that has expired, before or during the request, is
  skipped/discarded (`expired` count in runs.jsonl). The 63 bad files are in `data/raw/_quarantine_expired/`; the
  pipeline fills those meals from NeilMin's day-of scrape (`dedupe` lets a final complete official scrape beat a
  provisional capture).
* Residual risk: if the Mac is asleep/offline from ~22:00 through midnight (or off), the final same-day revision is missed
  (earlier captures of that day from the prior 6 days still exist).

### Original instructions (reference)

Pick a time when the day's menu is published and before it rolls off; early morning
Pacific works (e.g. 06:15). The machine must be awake; launchd runs a missed job at next wake.

**launchd** — save as `~/Library/LaunchAgents/edu.stanford.dining-collector.plist`, then
`launchctl load ~/Library/LaunchAgents/edu.stanford.dining-collector.plist`:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0">
<dict>
  <key>Label</key><string>edu.stanford.dining-collector</string>
  <key>ProgramArguments</key>
  <array>
    <string>/opt/homebrew/bin/uv</string>  <!-- check with: which uv -->
    <string>run</string>
    <string>/Users/YOU/stanford-dining-data-exploration/collector/collect.py</string>
  </array>
  <key>WorkingDirectory</key><string>/Users/YOU/stanford-dining-data-exploration</string>
  <key>StartCalendarInterval</key>
  <array>
    <dict><key>Hour</key><integer>6</integer><key>Minute</key><integer>15</integer></dict>
    <dict><key>Hour</key><integer>18</integer><key>Minute</key><integer>15</integer></dict>
  </array>
  <key>StandardOutPath</key><string>/Users/YOU/stanford-dining-data-exploration/data/logs/launchd.out</string>
  <key>StandardErrorPath</key><string>/Users/YOU/stanford-dining-data-exploration/data/logs/launchd.err</string>
</dict>
</plist>
```

(The second, 18:15 slot is optional: it only re-fetches if the first run failed, because
captures already on disk for that day are skipped.)

**cron** alternative (`crontab -e`):

```
15 6 * * * cd /Users/YOU/stanford-dining-data-exploration && /opt/homebrew/bin/uv run collector/collect.py >> data/logs/cron.log 2>&1
```

## Stanfood: `collect_stanfood.py`

Stanfood keeps past days and serves any of them through the public query its own page uses, so
a missed day can be fetched later (unlike the official site). One request per day, 1.2 s apart;
photos are not downloaded.

```sh
just collect-stanfood --from 2026-11-12    # every day from then to today
just collect-stanfood --date 2026-11-20    # one day (repeatable)
just collect-stanfood                      # today
```

Each day is saved as `data/collected/stanfood/raw/YYYY-MM-DD.json`, the response exactly as the
mirror in `data/sources/external-datasets/stanfood/raw/` stores it. A day fetched again replaces
its file. The pipeline's `stanfood` adapter reads both folders; where both have a date the file
in `data/collected/` wins (`tools/pipeline/ingest/stanfood.py`).

**Stanfood currently ends at 2026-11-11.** The mirror was retrieved once, on 2026-11-01; the days
2026-11-02 to 11-11 were fetched by the GitHub Action described below. Nothing has fetched it
since. The command above fills the gap.

## The GitHub Action (retired)

From 2026-11-10 a scheduled GitHub Action also collected the official site and Stanfood, three
times a day, onto a `collected-data` branch, as a second collector for days the laptop was off.
Its last successful run was on 2026-11-11: every run from 2026-11-12 failed because the account
was out of Actions minutes, and the workflow and its collector were removed on 2026-11-29.
What it gathered is kept in `data/collected/` (a copy of that branch's last commit): official
day files for 2026-11-10 to 11-17, Stanfood for 2026-11-02 to 11-11, and its `runs.jsonl`. The
raw pages behind its same-day captures are not tracked on `main` (nothing reads them); they are
on the `collected-data` branch. The pipeline's `collector` adapter still merges those
official files with the laptop's, slot by slot (`tools/pipeline/ingest/collector.py`,
`slot_rank`). The removed code is on the `v1-d3-scene` branch (`tools/collector/collect_official.py`,
`.github/workflows/collect-menus.yml`).
