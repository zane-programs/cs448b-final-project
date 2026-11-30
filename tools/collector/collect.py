# /// script
# requires-python = ">=3.10"
# dependencies = ["requests>=2.31", "beautifulsoup4>=4.12"]
# ///
"""Daily collector for the Stanford R&DE dining hall menu site.

Sweeps every hall x meal x day offered by https://rdeapps.stanford.edu/dininghallmenu/
(the site only serves today + next 6 days), saves each raw response gzipped, and
rebuilds one parsed JSON file per menu date from *all* raw captures of that date.

    uv run tools/collector/collect.py              # normal daily run
    uv run tools/collector/collect.py --reparse    # rebuild data/menus/*.json from data/raw only (no network)
    uv run tools/collector/collect.py --force      # re-download even if today's capture exists

This is the versioned copy of ~/stanford-dining-data-exploration/collector/collect.py (as of
2026-11-29). It differs from that file in one thing: where it writes by default (DATA_DIR below).

Layout (inside the data folder, which --data-dir names; `data/` below is that folder):
    data/raw/<menu-date>/<Hall>__<Meal>__c<collected-date>.html.gz   one per capture
    data/raw/_index/<collected-date>.html.gz                          the landing page (dropdown lists)
    data/menus/<menu-date>.json                                       parsed; latest capture wins
    data/logs/collect-<collected-date>.log, data/runs.jsonl           logs + one summary line per run

Idempotent: a capture is keyed by (menu date, hall, meal, collection date in Pacific time);
re-running the same day skips captures already on disk (unless --force) and the JSON is always
rebuilt deterministically from the raw files.
"""
from __future__ import annotations

import argparse
import datetime as dt
import fcntl
import gzip
import hashlib
import json
import logging
import random
import re
import socket
import sys
import time
from pathlib import Path
from zoneinfo import ZoneInfo

import requests
from bs4 import BeautifulSoup

URL = "https://rdeapps.stanford.edu/dininghallmenu/"
# NB: the UA must look like a browser ("Mozilla/5.0 ..."). With a non-Mozilla UA, ASP.NET treats
# the client as a down-level browser, omits __EVENTTARGET/__doPostBack, and every POST fails
# with a redirect to ErrorPage.aspx.
USER_AGENT = "Mozilla/5.0 (compatible; StanfordDiningResearch/1.0; student data-viz research collector)"
PACIFIC = ZoneInfo("America/Los_Angeles")
HOST = "rdeapps.stanford.edu"
EX_TEMPFAIL = 75  # offline: nothing wrong with the site, try again next slot
# Where the archive lives. It is outside the repository on purpose: an hourly job should not write
# into a git checkout. `just data-sync` copies the parsed menus from here into data/sources/.
DATA_DIR = Path("~/stanford-dining-data-exploration/data").expanduser()


def network_up(timeout: float = 5) -> bool:
    try:
        socket.create_connection((HOST, 443), timeout=timeout).close()
        return True
    except OSError:
        return False


def wait_for_network(max_wait: float, poll: float = 15) -> bool:
    """Block until HOST:443 is reachable (e.g. Wi-Fi still reconnecting after wake) or max_wait elapses."""
    deadline = time.monotonic() + max_wait
    first = True
    while True:
        if network_up():
            return True
        if first:
            log.warning("network/%s unreachable; waiting up to %.0fs", HOST, max_wait)
            first = False
        if time.monotonic() >= deadline:
            return False
        time.sleep(poll)
SCHEMA_VERSION = 1
FIELD_LOC = "ctl00$MainContent$lstLocations"
FIELD_DAY = "ctl00$MainContent$lstDay"
FIELD_MEAL = "ctl00$MainContent$lstMealType"
RAW_RE = re.compile(r"^(?P<hall>[^_]+)__(?P<meal>[^_]+)__c(?P<collected>\d{4}-\d{2}-\d{2})\.html\.gz$")

log = logging.getLogger("collector")


# ----------------------------------------------------------------------------- HTTP
class Client:
    def __init__(self, min_interval: float = 1.2, max_retries: int = 4, timeout: float = 45):
        self.s = requests.Session()
        self.s.headers.update({"User-Agent": USER_AGENT, "Accept-Language": "en-US,en;q=0.8"})
        self.min_interval, self.max_retries, self.timeout = min_interval, max_retries, timeout
        self._last = 0.0
        self.n_requests = 0
        self.state: dict[str, str] | None = None  # hidden form fields from the latest good page

    def _wait(self):
        delta = time.monotonic() - self._last
        if delta < self.min_interval:
            time.sleep(self.min_interval - delta)
        self._last = time.monotonic()

    def request(self, method: str, data: dict | None = None) -> requests.Response:
        for attempt in range(1, self.max_retries + 1):
            self._wait()
            self.n_requests += 1
            try:
                r = self.s.request(method, URL, data=data, timeout=self.timeout)
                if r.status_code >= 500 or r.status_code == 429:
                    raise requests.HTTPError(f"HTTP {r.status_code}")
                return r
            except (requests.ConnectionError, requests.Timeout, requests.HTTPError) as e:
                if attempt == self.max_retries:
                    raise
                backoff = min(120, 5 * 2 ** (attempt - 1)) + random.uniform(0, 2)
                log.warning("%s failed (%s); retry %d/%d in %.0fs", method, e, attempt, self.max_retries - 1, backoff)
                time.sleep(backoff)
        raise AssertionError("unreachable")

    def load_index(self) -> str:
        r = self.request("GET")
        r.raise_for_status()
        self.state = hidden_fields(BeautifulSoup(r.text, "html.parser"))
        if "__EVENTVALIDATION" not in self.state:
            raise RuntimeError("landing page has no __EVENTVALIDATION (site changed or UA rejected?)")
        return r.text

    def fetch_menu(self, hall: str, day: str, meal: str) -> tuple[str, str]:
        """Return (status, html). status in {'ok', 'empty', 'error'}."""
        for attempt in (1, 2):
            if self.state is None:
                self.load_index()
            data = dict(self.state)
            data.update({FIELD_LOC: hall, FIELD_DAY: day, FIELD_MEAL: meal,
                         "__EVENTTARGET": "", "__EVENTARGUMENT": "",
                         "ctl00$MainContent$btnRefresh": "Refresh"})
            r = self.request("POST", data)
            if "ErrorPage.aspx" in r.url or r.status_code != 200:
                log.warning("error page for %s/%s/%s (attempt %d) -> refreshing form state", hall, day, meal, attempt)
                self.state = None
                continue
            soup = BeautifulSoup(r.text, "html.parser")
            sel = selected_values(soup)
            if sel != (hall, day, meal):
                log.warning("response echoes %s, expected %s; retrying", sel, (hall, day, meal))
                self.state = None
                continue
            self.state = hidden_fields(soup)  # carry the fresh state forward, like a browser would
            return ("ok" if soup.select_one(".clsMenuHeader") else "empty"), r.text
        return "error", ""


# ----------------------------------------------------------------------------- parsing
def hidden_fields(soup) -> dict[str, str]:
    return {i["name"]: i.get("value", "") for i in soup.select("input[type=hidden]") if i.get("name")}


def options(soup, field_id: str) -> list[tuple[str, str]]:
    return [(o.get("value", ""), o.get_text(strip=True)) for o in soup.select(f"#{field_id} option") if o.get("value")]


def selected_values(soup) -> tuple[str | None, ...]:
    out = []
    for fid in ("MainContent_lstLocations", "MainContent_lstDay", "MainContent_lstMealType"):
        o = soup.select_one(f"#{fid} option[selected]")
        out.append(o.get("value") if o else None)
    return tuple(out)


def us_to_iso(d: str) -> str:
    return dt.datetime.strptime(d.strip(), "%m/%d/%Y").date().isoformat()


def iso_to_us(d: str) -> str:
    x = dt.date.fromisoformat(d)
    return f"{x.month}/{x.day}/{x.year}"


def _split_list(s: str) -> list[str]:
    return [p.strip() for p in s.split(",") if p.strip()]


def _row_hidden(el) -> bool:
    row = el.find_parent(class_="row")
    return bool(row and "hiddenClass" in (row.get("class") or []))


def _label_text(span, prefix_cls: str) -> str:
    if span is None:
        return ""
    span = BeautifulSoup(str(span), "html.parser").span  # copy
    for p in span.select(f".{prefix_cls}"):
        p.decompose()
    return " ".join(span.get_text(" ", strip=True).split())


ICON_FLAGS = {"GF": "gluten_free", "V": "vegetarian", "VGN": "vegan", "H": "halal", "K": "kosher"}


def parse_menu(html: str) -> dict:
    soup = BeautifulSoup(html, "html.parser")
    out: dict = {"header": None, "header_date": None, "header_meal": None, "header_hall": None,
                 "items": [], "page_notes": []}
    h = soup.select_one(".clsMenuHeader")
    if h:
        lines = [t.strip() for t in h.get_text("\n").split("\n") if t.strip()]
        out["header"] = " | ".join(lines)
        m = re.search(r"(\d{1,2}/\d{1,2}/\d{4})", lines[0]) if lines else None
        out["header_date"] = us_to_iso(m.group(1)) if m else None
        if len(lines) > 1 and " at " in lines[1]:
            out["header_meal"], out["header_hall"] = [x.strip() for x in lines[1].split(" at ", 1)]
    for order, li in enumerate(soup.select("li.clsMenuItem")):
        classes = li.get("class") or []
        name_el = li.select_one(".clsLabel_Name")
        fb = li.select_one('span[id^="idFeedback_"]:not([id*="thump"])')
        item_id = fb["id"][len("idFeedback_"):] if fb else None
        desc_el = li.select_one(".clsLabel_Description")
        ingr_el = li.select_one(".clsLabel_Ingredients")
        alg_el = li.select_one(".clsLabel_Allergens")
        tr_el = li.select_one(".clsLabel_TraceAllergens")
        mindful_el = li.select_one(".clsMindful")
        icons = [{"src": i.get("src"), "alt": i.get("alt"), "title": i.get("title")}
                 for i in li.select(".clsLabel_Icons img")]
        icon_codes = sorted({Path(i["src"] or "").stem.rstrip("0123456789") for i in icons if i["src"]})
        row_flags = sorted({c[3:-4] for c in classes if c.startswith("cls") and c.endswith("_Row")})
        combo = next((c[len("clsDietCombo_"):] for c in classes if c.startswith("clsDietCombo_")), None)
        flags = {v: False for v in ICON_FLAGS.values()}
        for code in set(icon_codes) | set(row_flags):
            if code in ICON_FLAGS:
                flags[ICON_FLAGS[code]] = True
            elif code == "KOSHER":
                flags["kosher"] = True
        # anything inside a display:none (hiddenClass) container that still carries text = hidden-but-sent
        hidden_text = {}
        for el, key in ((desc_el, "description"), (ingr_el, "ingredients"), (alg_el, "allergens"),
                        (tr_el, "trace_allergens"), (mindful_el, "mindful")):
            if el is not None and _row_hidden(el):
                txt = _label_text(el, "clsSectionName" if key == "ingredients" else "clsSectionNameAllegens")
                if txt:
                    hidden_text[key] = txt
        trace_raw = _label_text(tr_el, "clsSectionNameAllegens")
        item = {
            "order": order,
            "name": name_el.get_text(" ", strip=True) if name_el else None,
            "item_id": item_id,  # recipe/product code from the hidden feedback widget
            "item_id_kind": classify_item_id(item_id),
            "description": " ".join(desc_el.get_text(" ", strip=True).split()) if desc_el else "",
            "ingredients": _label_text(ingr_el, "clsSectionName"),
            "allergens": _split_list(_label_text(alg_el, "clsSectionNameAllegens")),
            "trace_allergens": _split_list(trace_raw),
            "mindful": mindful_el.get_text(" ", strip=True) if mindful_el else "",
            "diet": flags,
            "diet_combo": combo,
            "icons": icons,
            "css_classes": classes,
            "hidden_text": hidden_text,
        }
        out["items"].append(item)
    # any other prose inside the menu area (footers like clsMindfulfooter / clsSharedFacility)
    for cls in ("clsMindfulfooter", "clsSharedFacility"):
        for el in soup.select(f".{cls}"):
            t = el.get_text(" ", strip=True)
            if t:
                out["page_notes"].append({"class": cls, "text": t})
    return out


def classify_item_id(item_id: str | None) -> str | None:
    if not item_id:
        return None
    if re.fullmatch(r"\d+", item_id):
        return "numeric"
    if re.fullmatch(r"\d+-\d+", item_id):
        return "numeric_variant"
    if item_id.upper().startswith("USF#"):
        return "usfoods_product"
    return "named"


def fingerprint(items: list[dict]) -> str:
    key = [(i["item_id"], i["name"], i["ingredients"], i["allergens"], i["trace_allergens"]) for i in items]
    return hashlib.sha1(json.dumps(key, ensure_ascii=False).encode()).hexdigest()[:12]


# ----------------------------------------------------------------------------- storage
def raw_path(data: Path, menu_date: str, hall: str, meal: str, collected: str) -> Path:
    return data / "raw" / menu_date / f"{hall}__{meal}__c{collected}.html.gz"


def write_gz(path: Path, text: str):
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    with gzip.open(tmp, "wt", encoding="utf-8", compresslevel=9) as f:
        f.write(text)
    tmp.replace(path)


def read_gz(path: Path) -> str:
    with gzip.open(path, "rt", encoding="utf-8") as f:
        return f.read()


def rebuild_menu_json(data: Path, menu_date: str, hall_names: dict[str, str]) -> dict:
    """Deterministically rebuild data/menus/<date>.json from every raw capture of that date."""
    folder = data / "raw" / menu_date
    by_key: dict[tuple[str, str], list[tuple[str, Path]]] = {}
    for p in sorted(folder.glob("*.html.gz")):
        m = RAW_RE.match(p.name)
        if m:
            by_key.setdefault((m["hall"], m["meal"]), []).append((m["collected"], p))
    halls: dict = {}
    n_items = 0
    for (hall, meal), caps in sorted(by_key.items()):
        caps.sort()
        captures, latest = [], None
        for collected, p in caps:
            parsed = parse_menu(read_gz(p))
            status = "ok" if parsed["header"] else "empty"
            captures.append({"collected_on": collected, "status": status, "n_items": len(parsed["items"]),
                             "fingerprint": fingerprint(parsed["items"]) if parsed["items"] else None,
                             "raw": str(p.relative_to(data))})
            latest = (collected, p, parsed, status)
        collected, p, parsed, status = latest
        if parsed["header_date"] and parsed["header_date"] != menu_date:
            log.error("header date %s != folder %s in %s", parsed["header_date"], menu_date, p)
        h = halls.setdefault(hall, {"name": hall_names.get(hall) or parsed.get("header_hall") or hall, "meals": {}})
        if parsed.get("header_hall"):
            h["name"] = parsed["header_hall"]
        h["meals"][meal] = {
            "status": status,
            "header": parsed["header"],
            "latest_capture": collected,
            "n_distinct_versions": len({c["fingerprint"] for c in captures if c["fingerprint"]}),
            "captures": captures,
            "page_notes": parsed["page_notes"],
            "items": parsed["items"],
        }
        n_items += len(parsed["items"]) if status == "ok" else 0
    doc = {
        "schema_version": SCHEMA_VERSION,
        "date": menu_date,
        "weekday": dt.date.fromisoformat(menu_date).strftime("%A"),
        "source": URL,
        "n_items": n_items,
        "halls": halls,
    }
    out = data / "menus" / f"{menu_date}.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    tmp = out.with_suffix(".json.tmp")
    tmp.write_text(json.dumps(doc, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    tmp.replace(out)
    return doc


def load_hall_names(data: Path) -> dict[str, str]:
    idx = sorted((data / "raw" / "_index").glob("*.html.gz"))
    if not idx:
        return {}
    soup = BeautifulSoup(read_gz(idx[-1]), "html.parser")
    return dict(options(soup, "MainContent_lstLocations"))


# ----------------------------------------------------------------------------- main
def setup_logging(data: Path, collected: str, verbose: bool):
    (data / "logs").mkdir(parents=True, exist_ok=True)
    fmt = logging.Formatter("%(asctime)s %(levelname)s %(message)s")
    log.setLevel(logging.DEBUG)
    fh = logging.FileHandler(data / "logs" / f"collect-{collected}.log", encoding="utf-8")
    fh.setFormatter(fmt)
    fh.setLevel(logging.DEBUG)
    sh = logging.StreamHandler(sys.stderr)
    sh.setFormatter(fmt)
    sh.setLevel(logging.DEBUG if verbose else logging.INFO)
    log.addHandler(fh)
    log.addHandler(sh)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--data-dir", type=Path, default=DATA_DIR)
    ap.add_argument("--force", action="store_true", help="re-download captures that already exist today")
    ap.add_argument("--reparse", action="store_true", help="no network; rebuild all JSON from data/raw")
    ap.add_argument("--halls", help="comma-separated subset of hall values (default: all in dropdown)")
    ap.add_argument("--meals", help="comma-separated subset of meals (default: all in dropdown)")
    ap.add_argument("--days", type=int, default=None, help="only the first N days of the window")
    ap.add_argument("--interval", type=float, default=1.2, help="min seconds between requests (>=1.0)")
    ap.add_argument("--refresh-today-after", default="22:00",
                    help="from this Pacific time on, re-fetch TODAY's menus if the saved capture is older than "
                         "--refresh-max-age (final same-day version before midnight rollover); 'never' disables")
    ap.add_argument("--refresh-max-age", type=float, default=60, help="minutes (default 60)")
    ap.add_argument("--wait-network", type=float, default=600,
                    help="seconds to wait for connectivity at start / after a mid-run drop (default 600)")
    ap.add_argument("-v", "--verbose", action="store_true")
    a = ap.parse_args(argv)
    data: Path = a.data_dir
    collected = dt.datetime.now(PACIFIC).date().isoformat()
    setup_logging(data, collected, a.verbose)

    if a.reparse:
        names = load_hall_names(data)
        dates = sorted(p.name for p in (data / "raw").iterdir() if re.fullmatch(r"\d{4}-\d{2}-\d{2}", p.name))
        for d in dates:
            doc = rebuild_menu_json(data, d, names)
            log.info("rebuilt %s: %d items", d, doc["n_items"])
        return 0

    # one run at a time (hourly job + last-call job can both fire right after a wake)
    data.mkdir(parents=True, exist_ok=True)
    # Coalesce: if a run is already in progress it will produce the same responses, so don't queue
    # behind it — just exit. (launchd itself already coalesces missed slots of this job into one run.)
    lock = open(data / ".collector.lock", "w")
    try:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except BlockingIOError:
        log.info("another collector run is in progress; coalescing (exiting without fetching)")
        return 0

    started = time.time()
    if not wait_for_network(a.wait_network):
        log.error("still offline after %.0fs; exiting (next scheduled run will retry)", a.wait_network)
        with open(data / "runs.jsonl", "a", encoding="utf-8") as f:
            f.write(json.dumps({"collected_on": collected, "finished_at": dt.datetime.now(PACIFIC).isoformat(timespec="seconds"),
                                "status": "offline", "seconds": round(time.time() - started), "requests": 0}) + "\n")
        return EX_TEMPFAIL
    c = Client(min_interval=max(1.0, a.interval))
    index_html = c.load_index()
    write_gz(data / "raw" / "_index" / f"{collected}.html.gz", index_html)
    soup = BeautifulSoup(index_html, "html.parser")
    halls = options(soup, "MainContent_lstLocations")
    days = [v for v, _ in options(soup, "MainContent_lstDay")]
    meals = [v for v, _ in options(soup, "MainContent_lstMealType")]
    if a.halls:
        halls = [h for h in halls if h[0] in a.halls.split(",")]
    if a.meals:
        meals = [m for m in meals if m in a.meals.split(",")]
    if a.days:
        days = days[: a.days]
    log.info("window %s..%s (%d days), %d halls, %d meals -> %d combos",
             days[0], days[-1], len(days), len(halls), len(meals), len(days) * len(halls) * len(meals))

    now_pt = dt.datetime.now(PACIFIC)
    refresh_today = a.refresh_today_after != "never" and \
        now_pt.strftime("%H:%M") >= a.refresh_today_after and now_pt.date().isoformat() == collected
    stats = {"ok": 0, "empty": 0, "error": 0, "skipped": 0, "expired": 0}
    errors = []
    consecutive_fail, aborted = 0, False
    for day in days:
        if aborted:
            break
        menu_date = us_to_iso(day)
        for hall, _hall_name in halls:
            if aborted:
                break
            for meal in meals:
                p = raw_path(data, menu_date, hall, meal, collected)
                if p.exists() and not a.force:
                    stale_today = (refresh_today and menu_date == collected
                                   and time.time() - p.stat().st_mtime > a.refresh_max_age * 60)
                    if not stale_today:
                        stats["skipped"] += 1
                        continue
                # Expiry guard: once a menu date has rolled out of the window (midnight Pacific), the site
                # still accepts a form loaded earlier but answers with an EMPTY menu. A run frozen by sleep
                # across midnight would otherwise overwrite the good capture with that empty page.
                if dt.datetime.now(PACIFIC).date().isoformat() > menu_date:
                    stats["expired"] += 1
                    log.warning("skipping %s/%s/%s: date expired mid-run", menu_date, hall, meal)
                    continue
                try:
                    status, html = c.fetch_menu(hall, day, meal)
                except Exception as e:  # network gave up after retries
                    status, html = "error", ""
                    log.error("giving up on %s/%s/%s: %s", hall, day, meal, e)
                if dt.datetime.now(PACIFIC).date().isoformat() > menu_date:  # rolled over during the request
                    stats["expired"] += 1
                    log.warning("discarding %s/%s/%s response: date expired during request", menu_date, hall, meal)
                    continue
                stats[status] += 1
                if status == "error":
                    errors.append([menu_date, hall, meal])
                    consecutive_fail += 1
                    # circuit breaker: several failures in a row usually means the network dropped
                    # (laptop closed / Wi-Fi lost), not the site -> don't burn hours on retries
                    if consecutive_fail >= 3 and not network_up() and not wait_for_network(a.wait_network):
                        log.error("network lost mid-run; aborting sweep (next scheduled run resumes, saved captures are kept)")
                        aborted = True
                        break
                    continue
                consecutive_fail = 0
                write_gz(p, html)
                n = html.count('class="clsMenuItem') if status == "ok" else 0
                log.debug("%s %s %-9s %-5s %d items", menu_date, hall, meal, status, n)
        log.info("%s done (%d requests so far)", menu_date, c.n_requests)

    names = dict(halls)
    totals = {}
    for day in days:
        d = us_to_iso(day)
        if (data / "raw" / d).exists():
            totals[d] = rebuild_menu_json(data, d, names)["n_items"]
    summary = {"collected_on": collected, "finished_at": dt.datetime.now(PACIFIC).isoformat(timespec="seconds"),
               "seconds": round(time.time() - started), "requests": c.n_requests, **stats,
               "items_by_date": totals, "errors": errors, **({"status": "aborted_offline"} if aborted else {})}
    with open(data / "runs.jsonl", "a", encoding="utf-8") as f:
        f.write(json.dumps(summary) + "\n")
    log.info("summary: %s", json.dumps(summary))
    if aborted:
        return EX_TEMPFAIL
    return 1 if stats["error"] else 0


if __name__ == "__main__":
    sys.exit(main())
