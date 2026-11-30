# 05 — The official Stanford systems: what they expose, and the daily collector

_2026-11-01/02 · technical pass over rdeapps.stanford.edu, rde.stanford.edu (dining.stanford.edu redirects
there) and related R&DE systems. All probing was polite (≤1 req/s, research UA, read-only GETs or the
site's normal form POST). Nothing was authenticated, and no protection was bypassed. Scripts are in the
session scratchpad; the collector is `collector/collect.py`._

## TL;DR

* **No historical menu data is reachable from the official menu app.** The 7-day limit is enforced by
  ASP.NET **EventValidation**: the server rejects *any* dropdown value it didn't render (an
  out-of-window date gets the same rejection as hall `Foo` or meal `Snack`). It isn't a date check
  that some other date format could slip past. **And behind that lock, the query itself filters the
  past.** A form legitimately loaded at 22:04 PT and submitted after midnight for the now-past day
  passes validation but returns an **empty** menu (21 dishes the night before). See §3a.
* **Hidden but exposed:** every dish has a **recipe/product code** (`idFeedback_<id>`) in a hidden
  feedback widget. Examples: `4860996`, variant `520454-02`, US Foods SKU `USF#7328065`, and
  named codes like `SoupoftheDay` and `CraveableGrains1`. One code covers the same recipe in up to 7
  halls, so it's a join key. There's also a disabled thumbs-up/down feedback UI, a hidden **Kosher**
  filter, **Halal/Kosher icons** (`H2.png`, `K2.png`) the template supports but no item uses now, and
  empty **description** and **"mindful"** fields.
* **`__VIEWSTATE` is encrypted** (no `FF01` LosFormatter header, high entropy, fixed 976 bytes).
  It can't be decoded, and it's small, so it holds no menu data. `__EVENTVALIDATION` is encrypted too.
* **No hidden API.** No UpdatePanels, no PageMethods, and `Svc.asmx` has **zero operations**. The
  item-detail, label and nutrition endpoints named in the shared `JavaScripts.js` (`viewLabelsItem`,
  `LabelsPrintMenu`, `ItemDetails.aspx`, `ExportCSV.aspx`) **don't exist in this app**. FriendlyUrls
  returns a clean 404, which tells us they're absent.
* **The one real historical official source is R&DE's Drupal file store:** the "Dining Hall
  Specials Calendar" and monthly-calendar PDFs stay online at `/sites/default/files/YYYY-MM/...`
  after they're unlinked (Dec 2024 and Dec 2025 checked). They list **dinner specials per hall**
  only, not full menus, but they fall *inside the 2025–26 gap*. See §5.
* **Collector built and run:** 253 requests in 308 s, 0 errors. 153 meal pages had menus and 99
  were "not served". That's **2,403 dish rows** (391 distinct item codes) for 2026-11-01 → 11-07,
  2.4 MB raw gz + 2.2 MB JSON per run; a second day's run worked and merged captures.

---

## 1. The menu app (`rdeapps.stanford.edu/dininghallmenu/`)

**Stack:** IIS / ASP.NET 4.x WebForms with FriendlyUrls (`/Menu` == `/Menu.aspx`). It uses
Bootstrap, jQuery 3.3.1 + 1.12 + jQuery UI, DataTables, and a ScriptManager (`ctl00$ctl09`).
Cookies are `ASP.NET_SessionId_Menu` and `__AntiXsrfToken`. Headers include `x-robots-tag: noindex`.
`/robots.txt` has `Disallow: /` for `*` and allows only SiteimproveBot. The host root `/` 302s to
rde.stanford.edu, and directory listing is off (403).

### 1.1 Request flow (verified in Playwright, `browser_network_requests`)
Loading the page makes exactly one document GET plus static assets. There's also a hidden
`RenewSession.aspx` iframe, an empty keep-alive page. Picking all three dropdowns triggers
`__doPostBack('GetMenu'+<field>)`, which is **one full-page POST** to `./` with `__EVENTTARGET=GetMenulstMealType`.
The POST also carries `__VIEWSTATE`, `__VIEWSTATEGENERATOR=5ABBD323`, `__EVENTVALIDATION` and the
three `ctl00$MainContent$lst*` values. No XHR or fetch happens at any point. In a separate
Playwright check I removed every `.hiddenClass` and clicked "Provide Feedback", a thumbs-up, a dish
name, a diet icon and the GF filter. That produced **zero network requests**: the thumbs-up only
writes `UP` into a local span, and the filters hide/show `li`s client-side (19 → 10 items). So there's
no modal, nutrition popup or detail fetch. Both the `btnRefresh=Refresh` path (`probe.py`)
and the `__EVENTTARGET=GetMenulstDay` path return identical menus.

**Gotcha found:** the **User-Agent must start with `Mozilla/5.0`**. With a non-browser UA, ASP.NET's
browser capabilities serve "down-level" markup with no `__EVENTTARGET` and no `__doPostBack`, and every
POST 302s to `ErrorPage.aspx`. This explains failures you'd otherwise blame on the date window.

### 1.2 Hidden form state
| field | finding |
|---|---|
| `__VIEWSTATE` | 1304 b64 chars → 976 bytes. It doesn't start with `FF 01` (LosFormatter/ObjectStateFormatter magic), has no printable strings, and looks random with different bytes per request. **Encrypted** (machineKey / `ViewStateEncryptionMode`), presumably MAC'd too. Size is the same on the blank page and on a 20-item menu page, so **no menu or item data is cached in it**. After a failed async postback it shrinks to 80 bytes. |
| `__EVENTVALIDATION` | 684 chars → 512 bytes, also encrypted. It holds hashes of the allowed dropdown values, which is what enforces the window (§3). |
| `__VIEWSTATEGENERATOR` | `5ABBD323` (page-class hash, constant). |
| HTML comments | none. |
| `data-*` attributes | none in the app markup. |

### 1.3 Per-dish markup: everything the server sends
Each dish is an `li.clsMenuItem`. Fields marked **hidden** are sent but `display:none` (`.hiddenClass`):

| element | content | visible? |
|---|---|---|
| `h3.clsLabel_Name` | dish name | yes |
| `span.clsMindful` | always empty (CSS styles it bold purple; probably a retired "Mindful" label; `.clsMindfulfooter` CSS exists, no element) | — |
| `span#idFeedback_<CODE>` + thumbs `img#idFeedback_thumpup_<CODE>` / `thumpdown_` | **hidden.** The recipe/product code (§1.4). "Provide Feedback" prompt is also `hiddenClass`; JS only toggles a local `UP`/`DOWN` text and **never submits anything** (no endpoint) | **hidden** |
| `.clsLabel_Description` | in a hidden row; empty for all 2,403 items | **hidden**, empty |
| `.clsLabel_Ingredients` | full ingredient string | yes |
| `.clsLabel_Allergens` | e.g. `EGG, FISH, SHELLFISH, WHEAT` (row hidden when empty) | yes |
| `.clsLabel_TraceAllergens` | "Made on shared equipment with …" | yes |
| `.clsLabel_Icons img` | `images/icons/GF2.png`, `V2.png`, `VGN2.png` with alt/title tooltips "Gluten Free/Vegetarian/Vegan". The icon row itself is in a `row hiddenClass` div; the badges are only shown via filters | **hidden row** |
| `li` classes | `clsGF_Row`, `clsV_Row`, `clsVGN_Row`, `clsDietCombo_{GF,V,VGN,GFV,GFVGN,}`, used by client-side filters | — |

Template/asset features that are present but unused now: a **Kosher filter** (`#MainContent_chkKOSHER`
and `.clsKOSHER_Row` handled in JS, checkbox not rendered); **Halal/Kosher icons** `images/icons/H.png`,
`K.png`, `H2.png`, `K2.png` (all 200); and a jQuery datepicker config (`minDate:0, maxDate:7`) for an
absent `.dateTextBox`. That last one is a leftover hinting the window was once 8 days.

### 1.4 The item code: the main hidden field
Over the full sweep there are 2,403 dish rows and 391 distinct codes. They break down as
`numeric` 1,726 (e.g. `4860996`, `123116546`, `1231112243`), `named` 617
(`SoupoftheDay` 81×, `CraveableGrains1`, `FlavForLegumes1`, `OvernightOats1`, `afdcpizza2`,
`ChefsChoiceEgg`, `boxlunch-evgr44`, `ThaiGrnCurChx1`…), `numeric_variant` 56 (`520454-02`,
`5121297-1`) and `usfoods_product` 4 (`USF#7328065`, which looks like a US Foods catalogue number).
* The same code means the same recipe across halls: 150 codes appear in 2–7 halls. A few names map
  to two codes (e.g. "Marinara Sauce" `4079962`/`3612835`), and code `0` is a placeholder used for 3
  different dishes.
* Mixed numeric and mnemonic codes suggest a recipe database where chefs make ad-hoc entries.
  Press reports (2009) say R&DE's menu-management back end is **Computrition**, and these look like
  its recipe numbers.
* **No public resource keys on them.** None of the label/detail endpoints exist (§1.5), and there's
  no public Computrition/NetMenu front end. US Foods product pages need a customer login.
  The codes are still valuable as a **stable dish key** across days, halls and our three archives.
  NeilMin and matmat202 don't capture them; matmat's "code" is its own hash.

### 1.5 Endpoints examined
FriendlyUrls makes existence testable: a nonexistent extensionless path returns a **404**, while any
`*.aspx` (even nonexistent) **302s to ErrorPage.aspx** because of customErrors.

| path | result |
|---|---|
| `/dininghallmenu/`, `/Menu`, `/Menu.aspx` | the app (same page; `Menu.aspx` is the real file) |
| `RenewSession.aspx` | 200, empty keep-alive |
| `ErrorPage.aspx` | 200, "An application error has occurred" (~800–875 B) |
| `Svc.asmx` / `?WSDL` | 200, ASMX help page whose **WSDL has an empty portType: no operations** (leftover from a shared template) |
| `JavaScripts.js` | shared R&DE library (catering/ordering apps): references `Svc.asmx/svc1`, `ExportCSV.aspx?Tag0..`, `ItemDetails.aspx?RECID=`, `UserFormAccess.aspx`, `DiningStaffAccess.aspx`, `LabelsPrintMenu?MENUID=`, `viewLabelsItem?Nbr=` |
| `viewLabelsItem`, `LabelsPrintMenu`, `ExportCSV`, `ItemDetails`, `Print`, `PrintMenu`, `NutritionLabel`, `Labels`, `Nutrition`, `Feedback`, `Items`, `Recipe(s)`, `Admin`, `Login`, `Default`, `Header`… (extensionless) | **404: not present in this app** (labels/export live in a different, presumably internal, R&DE app) |
| same with `.aspx` | 302 → ErrorPage (uninformative) |
| `trace.axd` | 302 → ErrorPage (tracing off) · `elmah.axd`, `web.config`, `Site.Master` → 404 |
| `Scripts/`, `images/` | 403 (no listing) |
| `bundles/MsAjaxJs`, `WebFormsJs`, `modernizr`, `Content/css` | stock Microsoft/Bootstrap bundles, no custom endpoints |
| async postback (`X-MicrosoftAjax: Delta=true`, `__ASYNCPOST=true`) | works but `updatePanelIDs` is empty, so the delta has **only hidden fields, no menu**. An out-of-window date gives `pageRedirect` → ErrorPage. |

Other apps on the host (Wayback CDX `rdeapps.stanford.edu/*`, 255 URLs): `MyMealPlan` (SUNet meal-plan
balance; login, 503 today), `camps`, `hrapps`. None of them serves menus. Wayback also shows the dining app
once had `bundles/Timer.js` and icon names `H.png`/`K.png`/`GF.png`/`V.png`/`VGN.png`, an older icon set.

## 2. Fields captured vs. other archives
The collector stores everything above, including fields the other archives drop: `item_id` (+ kind),
`diet_combo`, icon src/alt/title, raw `li` classes, the empty `description`/`mindful` and a
`hidden_text` audit field. That last one records any text that shows up inside `display:none` rows,
so we'll notice if R&DE starts sending hidden content. Raw HTML is kept for re-parsing.

## 3. The history limit: exact behaviour
Tested with fresh form state per test (2 requests each, ≥1.1 s apart), on 2026-11-01 (window 11/1–11/7):

| `lstDay` / other value | result |
|---|---|
| `11/1/2026` (today), `11/2/2026` | menu ✓ (button path and `GetMenulstDay` event path) |
| `10/31/2026` (yesterday) | 302 → `ErrorPage.aspx?aspxerrorpath=/dininghallmenu/Menu.aspx` (875 B) |
| `11/8/2026` (+7) | ErrorPage |
| `11/02/2026` (zero-padded, *same day as a valid option*) | ErrorPage |
| `2026-11-02`, `11/2/2026 - Monday` | ErrorPage |
| hall `Foo` (valid date) · meal `Snack` (valid date) | ErrorPage |
| async-postback path with yesterday | `pageRedirect` → ErrorPage |

**Interpretation.** Even a semantically valid date in a different format is rejected, and so are
nonsense hall and meal values. So the error comes from ASP.NET **EventValidation** ("Invalid postback
or callback argument"), not from menu-lookup logic. The server only accepts the exact option strings
it rendered, and it renders today + 6 days in `M/D/YYYY` format. So **no form variation reaches other
dates**, and nothing visible tells us whether the database behind it holds older menus (it certainly
does; R&DE plans on a multi-week cycle).

### 3a. Stale-form test: a tab left open past midnight (settles whether the back end serves the past)
This is ordinary user behaviour, using the server's own, legitimately issued tokens. At 22:04 PT on 11/1
I loaded the page and saved its form state and cookies (dropdown 11/1…11/7). I kept the session alive
the way the page's `RenewSession.aspx` iframe does (every 10 min). After the site's window rolled
(it had by 00:04 PT; the fresh dropdown read 11/2…11/8), I submitted the saved form:

| submit (00:05 PT 11/2) | result |
|---|---|
| saved state, same session, **day = 11/1 (now yesterday)**, Arrillaga Dinner | **passes EventValidation** (200, no ErrorPage, selections echoed, dropdown still shows 11/1–11/7 from ViewState) but **menu is empty**. The same query returned 21 dishes at 22:13 PT the night before. |
| saved state, same session, day = 11/2 (control) | menu ✓ (25 dishes) |
| saved state, **fresh session cookie**, day = 11/1 | ErrorPage. The ViewState/EventValidation is bound to the session (`ViewStateUserKey` ← `__AntiXsrfToken`, the standard WebForms template), so tokens can't be replayed across sessions. |

**Conclusion:** two independent locks exist. (1) EventValidation only accepts the rendered 7 dates.
(2) Even when (1) is legitimately satisfied, the **menu query itself returns nothing for a past date**:
the back-end view is filtered to today-and-later, or yesterday's published menu is removed at midnight.
So history is **not** recoverable from this app by any means short of an R&DE export, and replaying old
Wayback tokens would fail anyway (session-bound, and the query filters the past).

Things deliberately **not** tried: forging or tampering with `__EVENTVALIDATION`/`__VIEWSTATE`, or
replaying form tokens harvested from years-old Wayback snapshots to request old dates. Both mean
circumventing a server control, which is outside "public data + normal form use". If the project wants
history, the right route is asking R&DE (see `03-academic-institutional.md`).

### Hall/meal coverage in this week's sweep
Brunch is in the dropdown but **empty everywhere** (weekend service is listed under Breakfast/Lunch).
**EVGR is in the dropdown but has no meals all week.** Branner serves Lunch and Dinner on weekdays
only. Gerhard Casper serves Lunch and Dinner on weekdays, with breakfast daily. Arrillaga, FloMo,
Lakeside, Ricker, Stern and Wilbur serve all three meals 7 days. An "empty" meal page looks like the
blank page with the selections echoed back and no `.clsMenuHeader`.

## 4. Official ecosystem
* **dining.stanford.edu** → 301 to `rde.stanford.edu/dining-hospitality` (**Drupal 10**). `/jsonapi`,
  `/node/N?_format=json`, `/search/node` → 404. `/search?keys=` → redirects to a search page.
  `/rss.xml` → 200 (news feed; links e.g. `2026-08/2026 Holiday Menu.pdf`). `/sitemap.xml` → 200
  (~65 dining pages). **Standalone media pages `/media/N` are public** (e.g. `/media/1` = an image),
  but sampled IDs 50–12000 were 404, so the media IDs are sparse or non-sequential and weren't
  enumerated further. `live-dining-hall-menus` is just a meta-refresh to the rdeapps app. No embedded
  menu widget, iframe or JSON fetch was found on any dining page.
* **`dining-locations-hours`** carries hours text and a link to the current **"Dining Hall Specials
  Calendar"** PDF. **Cafés** page links Toast ordering for Ray's Grill
  (`toasttab.com/orderraysgrill`) and monthly café calendar PDFs. Retail cafés don't run a separate
  menu system with history; Toast shows only the live ordering menu.
* **Other official PDFs:** `2025-06/Kosher_Items_List.pdf` (static list of kosher products),
  `2024-10/2023_Vegetarian_Vegan_Guide`, `2025-01/FoodChoice ArchitecturePlaybook2025.pdf`, winter-hours
  PDFs.
* **Old nutrition portal:** `rde-web1.stanford.edu/dining/menu.do` (Java/Struts, cited by the Stanford
  Daily in 2015 as showing protein/carbs/fibre/fat/calories per serving). The host **no longer resolves**.
  Wayback has only 3 captures of it (2012, 2013, 2015), all landing pages, so it's of little use.
* **Back end:** Computrition (2009 FoodService Director piece: "menu management program" + iPhone app by
  Computrition). No public Computrition/NetMenu, CBORD NetNutrition, FoodPro or Nutrislice front end
  exists for Stanford. **Stanford Mobile** (App Store id1495906858) lists "explore campus dining"; no
  public dining API is documented, and the app couldn't be traffic-inspected from here.
  `mobile.stanford.edu` redirects to UIT's info page.

## 5. Historical official artefact: specials-calendar PDFs (gap filler)
R&DE posts a "Dining Hall Specials Calendar" (biweekly; **one dinner special per hall per week**) and,
earlier, a "Dining Halls Monthly Calendar" (events). Drupal never deletes the files when a newer one
replaces the link, so **old ones are still live**:

PDF links came from current pages plus Wayback snapshots (2024→) of `dining-locations-hours`, `cafes`,
`dining-hospitality` and `dining.stanford.edu`. Captures are sparse (Wayback coverage is thin and IA
was intermittently offline). **All 16 discovered files are still live (200)**:

| file (under `/sites/default/files/`) | content | in gap? |
|---|---|---|
| `2025-12/Dining Hall Specials Calendar_Dec_1-12.pdf` | per-hall dinner special, weeks of Dec 1 & 8 2025 | **yes, new** |
| `2025-11/Dining Hall Specials Calendar_H Frame Nov17-28.pdf` | same, Nov 17–28 2025 | yes (also in NeilMin's `data/specials/`) |
| `2025-05/May2025DiningHallsMonthlyCalendar.pptx (1).pdf` | events calendar (pop-ups, themed dinners, closures) | yes, events only |
| `2026-10/Dining Hall Specials Calendar_Oct26_Nov6.pdf` | current specials | no |
| `2024-11/December 2024 Dining Halls Monthly Calendar.pptx (1).pdf`, `2024-05/20240418_SD_Event_Calendar_MAY_22x28 (2).pdf`, `20230531_SD_Event_Calendar_June_22x28.pdf` | events calendars | no |
| `2026-08/2026 Holiday Menu.pdf` (31 MB) | holiday menu | no |
| hours/closure PDFs (2024 spring/summer/winter, 2025 Thanksgiving/winter, Wetzel's) | hours only | — |

Mirrored the menu-relevant ones to `external-datasets/rde-official-pdfs/` (with README).
**How to find more:** filenames are hand-made (`…Calendar_Oct26_Nov6`, `…_Dec_1-12`,
`…_H Frame Nov17-28`), so guessing them is unreliable. The productive routes are (a) every Wayback
capture of `dining-locations-hours` (≈40 since 2023; the Wayback agent can sweep all of them), and
(b) asking R&DE for the folder. The earliest specials poster known is Nov 2025; before that, the
pages linked monthly *events* calendars (2023-06, 2024-05, 2024-12, 2025-05).

## 6. Collector (`collector/collect.py`)
See `collector/README.md` for the full description and the launchd/cron examples (**not installed**).
* `uv run collector/collect.py`: discovers halls/days/meals from the dropdowns, POSTs every combo
  (≥1.2 s apart, retries with backoff, refreshes form state on ErrorPage), and saves
  `data/raw/<menu-date>/<Hall>__<Meal>__c<collected>.html.gz`. It then rebuilds
  `data/menus/<menu-date>.json` from all raw captures of that date, so the latest capture wins and
  `captures[]` and `n_distinct_versions` track menu revisions. It also writes
  `data/logs/collect-<date>.log` and appends to `data/runs.jsonl`.
* Idempotent: same-day captures are skipped on re-run; `--force` re-fetches; `--reparse` rebuilds
  JSON offline.
* **First run (2026-11-01 22:13 PT):** 253 requests in 308 s, 153 ok, 99 empty, 0 errors.
  Items by date: 11-01 304 · 11-02 369 · 11-03 358 · 11-04 361 · 11-05 346 · 11-06 361 · 11-07 304
  (2,403 dish rows, 391 distinct item codes). An immediate re-run made 1 request and skipped all 252
  captures; `--reparse` produced byte-identical JSON.
* **Second collection day (00:00 PT 11/2, 323 s, 0 errors):** window 11-02…11-08 (11-08: 311 items).
  The overlapping dates now hold 2 captures per meal; no revisions detected between 22:13 and 00:00.
  The window rolls **exactly at midnight PT**: at 00:00:02 the dropdown already started at 11/2.
  (`data/runs.jsonl` also shows a 23:59 `--days 1` run that some other session made.)
* **Size:** ≈ 2.4 MB of gzipped raw HTML per run (253 files), so ≈ 0.9 GB/year if run daily.
  JSON ≈ 0.3 MB per menu date, ≈ 120 MB/year. Raw can be pruned to one capture per date if
  needed, since JSON is re-derivable.
* Schedule it daily, early morning PT. The window rolls at midnight Pacific. Every run captures all
  7 days, so a missed run loses no *dates* as long as some run happens within 6 days. It does lose
  that day's final, same-day version: menus get revised as the day approaches, and the
  NeilMin history shows thousands of such changes.
