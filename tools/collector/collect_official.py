# /// script
# requires-python = ">=3.12"
# dependencies = ["requests>=2.31", "beautifulsoup4>=4.12"]
# ///
"""Collect the official Stanford dining-hall menus (https://rdeapps.stanford.edu/dininghallmenu/).

    uv run tools/collector/collect_official.py --out DIR                        every hall x meal x day on offer
    uv run tools/collector/collect_official.py --out DIR --only-date 2026-11-10 one day (repeatable, like the others)
    uv run tools/collector/collect_official.py --out DIR --only-hall Arrillaga --only-meal Lunch

The site shows today and the next six days, never the past, so a day's menu can only be captured
on that day. The pipeline counts a menu only when it was captured on the day it was served; an
earlier capture is a forecast. This script writes the same day files as the laptop collector
(~/stanford-dining-data-exploration/collector/collect.py writes to data/menus/), so the pipeline's
`collector` adapter reads them unchanged:

    DIR/menus/YYYY-MM-DD.json                        one file per menu date, updated in place
    DIR/raw/YYYY-MM-DD/<Hall>__<Meal>__cYYYY-MM-DD.html.gz
                                                     the page behind each same-day capture (gzipped)

A day file holds, per hall and meal ("slot"), the menu as last captured plus `captures[]`, one
entry per collection day. Each entry here also has `collected_at`, the Pacific time of the
capture, which the laptop format does not record (it keeps only the date); the pipeline uses it
to choose between two same-day captures (tools/pipeline/ingest/collector.py). record_capture() says
exactly what a new capture replaces.

All dates are Pacific, whatever the machine's clock zone. Requests are sequential, with a pause.
Exit status: 0 when every slot was captured, 1 when some slots failed (the rest are saved),
2 when the site's form flow no longer works as expected (one line on stderr says why).
"""
import argparse
import datetime
import gzip
import hashlib
import json
import re
import sys
import time
from pathlib import Path
from zoneinfo import ZoneInfo

import requests
from bs4 import BeautifulSoup

URL = "https://rdeapps.stanford.edu/dininghallmenu/"
# The User-Agent must start with "Mozilla/5.0". ASP.NET serves any other client its "down-level"
# page, which has no __doPostBack, and every POST then bounces to ErrorPage.aspx. No name or
# address goes in it.
USER_AGENT = "Mozilla/5.0 (compatible; StanfordDiningResearch/1.0; student data-viz research collector)"
PACIFIC = ZoneInfo("America/Los_Angeles")
PAUSE_SECONDS = 1.2         # between requests, as the laptop collector does
TIMEOUT_SECONDS = 45
FAILURES_BEFORE_GIVING_UP = 3  # slots in a row that fail: the form flow has changed, or the site is down
SCHEMA_VERSION = 1

# The three dropdowns of the form, by their POST names and their element ids.
HALL_FIELD, DAY_FIELD, MEAL_FIELD = (f"ctl00$MainContent${name}" for name in ("lstLocations", "lstDay", "lstMealType"))
HALL_SELECT, DAY_SELECT, MEAL_SELECT = (f"MainContent_{name}" for name in ("lstLocations", "lstDay", "lstMealType"))


class SiteChanged(Exception):
    """The page no longer looks the way this script expects. Stops the run with exit status 2."""


# ---------------------------------------------------------------------------------------------
# Pacific time. The site's window rolls at midnight Pacific, and a capture is "same-day" when it
# was made on the menu's own Pacific date, so every date here is a Pacific date.
# ---------------------------------------------------------------------------------------------
def pacific_now(utc_now: datetime.datetime | None = None) -> datetime.datetime:
    """The current time in Pacific time (or `utc_now` converted, for the tests)."""
    return (utc_now or datetime.datetime.now(datetime.timezone.utc)).astimezone(PACIFIC)


def site_date_to_iso(text: str) -> str:
    """'11/2/2026' (the dropdown's format) -> '2026-11-02'."""
    return datetime.datetime.strptime(text.strip(), "%m/%d/%Y").date().isoformat()


# ---------------------------------------------------------------------------------------------
# The WebForms flow. The page is one ASP.NET form: a GET returns it with hidden fields
# (__VIEWSTATE, __EVENTVALIDATION, ...), and choosing a hall, day and meal POSTs the whole form
# back. Three things about it shape the code below:
#   * __EVENTVALIDATION only accepts the exact dropdown values the server rendered, so the halls,
#     days and meals are read from the page, never constructed (a zero-padded date is refused).
#   * The hidden fields are bound to the session cookie: they must be POSTed with the cookie of
#     the GET that issued them, so one requests.Session carries both.
#   * A refused POST redirects to ErrorPage.aspx. The cure is a fresh GET for new hidden fields.
# ---------------------------------------------------------------------------------------------
def new_session() -> requests.Session:
    session = requests.Session()
    session.headers.update({"User-Agent": USER_AGENT, "Accept-Language": "en-US,en;q=0.8"})
    session.requests_made = 0
    return session


def send(session: requests.Session, data: dict | None = None) -> requests.Response:
    """GET the page (data=None) or POST the form, after the pause. Network errors, 5xx and 429
    are retried twice with a longer wait; anything else is returned to the caller to judge."""
    for attempt in (1, 2, 3):
        if session.requests_made:
            time.sleep(PAUSE_SECONDS)
        session.requests_made += 1
        try:
            if data is None:
                response = session.get(URL, timeout=TIMEOUT_SECONDS)
            else:
                response = session.post(URL, data=data, timeout=TIMEOUT_SECONDS)
            if response.status_code == 429 or response.status_code >= 500:
                raise requests.HTTPError(f"HTTP {response.status_code}")
            return response
        except (requests.ConnectionError, requests.Timeout, requests.HTTPError):
            if attempt == 3:
                raise
            time.sleep(10 * attempt)


def dropdown(soup: BeautifulSoup, select_id: str) -> list[tuple[str, str]]:
    """(value, label) of every non-blank option of one dropdown."""
    return [(option["value"], option.get_text(strip=True)) for option in soup.select(f"#{select_id} option")
            if option.get("value")]


def read_form(html: str) -> dict:
    """The form as the server rendered it: its hidden fields and the three dropdowns."""
    soup = BeautifulSoup(html, "html.parser")
    form = {
        "hidden": {field["name"]: field.get("value", "") for field in soup.select("input[type=hidden]") if field.get("name")},
        "halls": dropdown(soup, HALL_SELECT),
        "days": [value for value, _ in dropdown(soup, DAY_SELECT)],
        "meals": [value for value, _ in dropdown(soup, MEAL_SELECT)],
    }
    # Without __EVENTVALIDATION the server is serving the down-level page (see USER_AGENT) or a
    # different page altogether; without the dropdowns there is nothing to ask for.
    if "__EVENTVALIDATION" not in form["hidden"]:
        raise SiteChanged("the menu page has no __EVENTVALIDATION field")
    if not (form["halls"] and form["days"] and form["meals"]):
        raise SiteChanged("the menu page is missing its hall, day or meal dropdown")
    return form


def load_form(session: requests.Session) -> dict:
    response = send(session)
    if response.status_code != 200:
        raise SiteChanged(f"GET of the menu page returned HTTP {response.status_code}")
    return read_form(response.text)


def selected(soup: BeautifulSoup) -> tuple:
    """The (hall, day, meal) the page says it is showing."""
    chosen = [soup.select_one(f"#{select_id} option[selected]") for select_id in (HALL_SELECT, DAY_SELECT, MEAL_SELECT)]
    return tuple(option.get("value") if option else None for option in chosen)


def fetch_slot(session: requests.Session, form: dict, hall: str, day: str, meal: str) -> tuple[str, str, dict, str]:
    """POST the form for one slot: (status, html, form to use next, reason).

    status is 'ok' (a menu), 'empty' (the hall does not serve that meal that day: the page comes
    back with the selections echoed and no menu header) or 'error' (refused twice; reason says why).
    """
    reason = ""
    for attempt in (1, 2):
        data = dict(form["hidden"])
        # The button path: the page's own JavaScript posts on change instead, with
        # __EVENTTARGET=GetMenulstMealType; both return the same menu.
        data.update({HALL_FIELD: hall, DAY_FIELD: day, MEAL_FIELD: meal,
                     "__EVENTTARGET": "", "__EVENTARGUMENT": "", "ctl00$MainContent$btnRefresh": "Refresh"})
        response = send(session, data)
        if "ErrorPage.aspx" in response.url or response.status_code != 200:
            reason = f"the server refused the form (HTTP {response.status_code}, {response.url})"
        else:
            soup = BeautifulSoup(response.text, "html.parser")
            if selected(soup) == (hall, day, meal):
                # Carry the new hidden fields forward, as a browser would.
                next_form = {**form, "hidden": read_form(response.text)["hidden"]}
                return ("ok" if soup.select_one(".clsMenuHeader") else "empty"), response.text, next_form, ""
            reason = f"the page shows {selected(soup)} instead of {(hall, day, meal)}"
        form = load_form(session)  # fresh hidden fields for the second attempt
    return "error", "", form, reason


# ---------------------------------------------------------------------------------------------
# Reading a menu page. The output is field for field what the laptop collector writes, so the
# two archives can be merged slot by slot. Each dish is an li.clsMenuItem.
# ---------------------------------------------------------------------------------------------
# Icon file stems (GF2.png -> GF) and row classes (clsGF_Row -> GF) that mean a diet tag.
DIET_CODES = {"GF": "gluten_free", "V": "vegetarian", "VGN": "vegan", "H": "halal", "K": "kosher", "KOSHER": "kosher"}
DIET_KEYS = ["gluten_free", "vegetarian", "vegan", "halal", "kosher"]


def words(text: str) -> str:
    return " ".join(text.split())


def label_text(element, heading_class: str) -> str:
    """The text of a labelled field without its heading ('Ingredients:', 'Allergens:')."""
    if element is None:
        return ""
    element = BeautifulSoup(str(element), "html.parser").span  # a copy, so the page is left whole
    for heading in element.select(f".{heading_class}"):
        heading.decompose()
    return words(element.get_text(" ", strip=True))


def comma_list(text: str) -> list[str]:
    return [part.strip() for part in text.split(",") if part.strip()]


def in_hidden_row(element) -> bool:
    row = element.find_parent(class_="row")
    return bool(row and "hiddenClass" in (row.get("class") or []))


def item_id_kind(item_id: str | None) -> str | None:
    """The recipe code's shape: 4860996, 520454-02, USF#7328065 (a US Foods product), or a name."""
    if not item_id:
        return None
    if re.fullmatch(r"\d+", item_id):
        return "numeric"
    if re.fullmatch(r"\d+-\d+", item_id):
        return "numeric_variant"
    if item_id.upper().startswith("USF#"):
        return "usfoods_product"
    return "named"


def parse_item(order: int, li) -> dict:
    classes = li.get("class") or []
    name = li.select_one(".clsLabel_Name")
    # The recipe code is hidden in the id of a feedback widget the page never shows:
    # <span id="idFeedback_4860996">, next to idFeedback_thumpup_4860996 and _thumpdown_.
    feedback = li.select_one('span[id^="idFeedback_"]:not([id*="thump"])')
    item_id = feedback["id"].removeprefix("idFeedback_") if feedback else None
    fields = {key: li.select_one(selector) for key, selector in [
        ("description", ".clsLabel_Description"), ("ingredients", ".clsLabel_Ingredients"),
        ("allergens", ".clsLabel_Allergens"), ("trace_allergens", ".clsLabel_TraceAllergens"), ("mindful", ".clsMindful")]}
    icons = [{"src": img.get("src"), "alt": img.get("alt"), "title": img.get("title")} for img in li.select(".clsLabel_Icons img")]

    # Diet tags come from the icon images and from the row classes the page's filters use.
    icon_codes = {Path(icon["src"]).stem.rstrip("0123456789") for icon in icons if icon["src"]}
    row_codes = {c[len("cls"):-len("_Row")] for c in classes if c.startswith("cls") and c.endswith("_Row")}
    diet = {key: False for key in DIET_KEYS}
    for code in icon_codes | row_codes:
        if code in DIET_CODES:
            diet[DIET_CODES[code]] = True

    # Text the page sends inside a display:none row. Empty so far; kept so a change is noticed.
    hidden_text = {}
    for key, element in fields.items():
        if element is not None and in_hidden_row(element):
            text = label_text(element, "clsSectionName" if key == "ingredients" else "clsSectionNameAllegens")
            if text:
                hidden_text[key] = text

    return {
        "order": order,
        "name": name.get_text(" ", strip=True) if name else None,
        "item_id": item_id,
        "item_id_kind": item_id_kind(item_id),
        "description": words(fields["description"].get_text(" ", strip=True)) if fields["description"] else "",
        "ingredients": label_text(fields["ingredients"], "clsSectionName"),
        "allergens": comma_list(label_text(fields["allergens"], "clsSectionNameAllegens")),
        "trace_allergens": comma_list(label_text(fields["trace_allergens"], "clsSectionNameAllegens")),
        "mindful": fields["mindful"].get_text(" ", strip=True) if fields["mindful"] else "",
        "diet": diet,
        "diet_combo": next((c.removeprefix("clsDietCombo_") for c in classes if c.startswith("clsDietCombo_")), None),
        "icons": icons,
        "css_classes": classes,
        "hidden_text": hidden_text,
    }


def parse_menu(html: str) -> dict:
    """Header, dishes and footer notes of one menu page. An empty page has no header and no dishes."""
    soup = BeautifulSoup(html, "html.parser")
    menu = {"header": None, "header_date": None, "header_meal": None, "header_hall": None, "items": [], "page_notes": []}
    header = soup.select_one(".clsMenuHeader")
    if header:
        # Two lines: "Tuesday 11/10/2026" and "Lunch at Arrillaga Family Dining Commons".
        lines = [line.strip() for line in header.get_text("\n").split("\n") if line.strip()]
        menu["header"] = " | ".join(lines)
        date = re.search(r"\d{1,2}/\d{1,2}/\d{4}", lines[0]) if lines else None
        menu["header_date"] = site_date_to_iso(date.group()) if date else None
        if len(lines) > 1 and " at " in lines[1]:
            menu["header_meal"], menu["header_hall"] = [part.strip() for part in lines[1].split(" at ", 1)]
    menu["items"] = [parse_item(order, li) for order, li in enumerate(soup.select("li.clsMenuItem"))]
    for note_class in ("clsMindfulfooter", "clsSharedFacility"):
        for element in soup.select(f".{note_class}"):
            if text := element.get_text(" ", strip=True):
                menu["page_notes"].append({"class": note_class, "text": text})
    return menu


def fingerprint(items: list[dict]) -> str:
    """A short hash of what makes two versions of a menu different (the laptop collector's)."""
    key = [(i["item_id"], i["name"], i["ingredients"], i["allergens"], i["trace_allergens"]) for i in items]
    return hashlib.sha1(json.dumps(key, ensure_ascii=False).encode()).hexdigest()[:12]


# ---------------------------------------------------------------------------------------------
# Day files.
# ---------------------------------------------------------------------------------------------
def new_day(date: str) -> dict:
    return {"schema_version": SCHEMA_VERSION, "date": date, "weekday": datetime.date.fromisoformat(date).strftime("%A"),
            "source": URL, "n_items": 0, "halls": {}}


def read_day(out: Path, date: str) -> dict:
    path = out / "menus" / f"{date}.json"
    return json.loads(path.read_text(encoding="utf-8")) if path.exists() else new_day(date)


def record_capture(day: dict, hall: str, hall_label: str, meal: str, capture: dict, menu: dict) -> None:
    """Add one capture of one slot to its day file. The rule, in full:

      * captures[] keeps one entry per collection day. A capture made on a day that already has
        an entry replaces that entry, so a later same-day capture replaces an earlier one; the
        entries of other days are kept, and n_distinct_versions is recounted from them.
      * The slot's menu (status, header, latest_capture, page_notes, items) becomes the new
        capture's only if it is not older than the one shown. So a forecast (captured before the
        menu's date) never replaces a capture made on the day itself. Within one run this cannot
        happen; the check guards against a clock or a file that is out of order.
    """
    hall_entry = day["halls"].setdefault(hall, {"name": menu["header_hall"] or hall_label or hall, "meals": {}})
    if menu["header_hall"]:
        hall_entry["name"] = menu["header_hall"]
    slot = hall_entry["meals"].get(meal)
    others = [c for c in (slot["captures"] if slot else []) if c["collected_on"] != capture["collected_on"]]
    captures = sorted([*others, capture], key=lambda c: c["collected_on"])

    if slot is None or capture["collected_on"] >= slot["latest_capture"]:
        shown = {"status": capture["status"], "header": menu["header"], "latest_capture": capture["collected_on"],
                 "page_notes": menu["page_notes"], "items": menu["items"]}
    else:
        shown = slot
    hall_entry["meals"][meal] = {
        "status": shown["status"],
        "header": shown["header"],
        "latest_capture": shown["latest_capture"],
        "n_distinct_versions": len({c["fingerprint"] for c in captures if c["fingerprint"]}),
        "captures": captures,
        "page_notes": shown["page_notes"],
        "items": shown["items"],
    }


def write_day(out: Path, day: dict) -> None:
    """Halls and meals in name order and the laptop collector's JSON layout, written atomically."""
    for hall_entry in day["halls"].values():
        hall_entry["meals"] = dict(sorted(hall_entry["meals"].items()))
    day["halls"] = dict(sorted(day["halls"].items()))
    day["n_items"] = sum(len(slot["items"]) for hall_entry in day["halls"].values()
                         for slot in hall_entry["meals"].values() if slot["status"] == "ok")
    path = out / "menus" / f"{day['date']}.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(".json.tmp")
    temporary.write_text(json.dumps(day, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    temporary.replace(path)


# The two encrypted form tokens differ on every response and carry no menu data (they are the
# same size on an empty page as on a full one). Blanking them, and writing gzip without a
# timestamp, means an unchanged menu saves byte-identical evidence and adds nothing to git.
SESSION_TOKENS = re.compile(r'(id="(?:__VIEWSTATE|__EVENTVALIDATION)" value=")[^"]*(")')


def save_raw(out: Path, date: str, hall: str, meal: str, html: str) -> str:
    """Keep the page behind a same-day capture; returns its path relative to `out`."""
    relative = f"raw/{date}/{hall}__{meal}__c{date}.html.gz"
    path = out / relative
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(gzip.compress(SESSION_TOKENS.sub(r"\1\2", html).encode("utf-8"), compresslevel=9, mtime=0))
    return relative


# ---------------------------------------------------------------------------------------------
# The sweep.
# ---------------------------------------------------------------------------------------------
def sweep(session, form: dict, days: list[str], halls: list[tuple[str, str]], meals: list[str], today: str,
          out: Path, counts: dict, failed: list) -> str:
    """Capture every slot asked for, one date at a time; returns a note if it stopped early.

    A date's file is written when its slots are done, and also when the sweep stops partway
    through it, so nothing already captured is lost.
    """
    failures_in_a_row = 0
    for day in days:
        date = site_date_to_iso(day)
        record = read_day(out, date)
        try:
            for hall, hall_label in halls:
                for meal in meals:
                    # At midnight the window rolls, and a form loaded before midnight but sent
                    # after it returns an EMPTY menu for the day that just ended. So the sweep
                    # stops at midnight, and a response that arrives after it is not kept.
                    if pacific_now().date().isoformat() != today:
                        return "stopped at midnight Pacific"
                    status, html, form, reason = fetch_slot(session, form, hall, day, meal)
                    captured_at = pacific_now()
                    if captured_at.date().isoformat() != today:
                        return "stopped at midnight Pacific"
                    menu = parse_menu(html) if status != "error" else None
                    if menu and menu["header_date"] not in (None, date):
                        status, reason = "error", f"the page is dated {menu['header_date']}"
                    counts[status] += 1
                    if status == "error":
                        failed.append(f"{date} {hall} {meal}: {reason}")
                        failures_in_a_row += 1
                        if failures_in_a_row >= FAILURES_BEFORE_GIVING_UP:
                            raise SiteChanged(f"{failures_in_a_row} slots in a row failed; the last: {reason}")
                        continue
                    failures_in_a_row = 0
                    record_capture(record, hall, hall_label, meal, {
                        "collected_on": today,
                        "status": status,
                        "n_items": len(menu["items"]),
                        "fingerprint": fingerprint(menu["items"]) if menu["items"] else None,
                        # Only same-day pages are kept: they are the captures the pipeline counts,
                        # and every page of the seven days would be about 2 MB a run.
                        "raw": save_raw(out, date, hall, meal, html) if date == today else None,
                        "collected_at": captured_at.isoformat(timespec="seconds"),
                    }, menu)
        finally:
            if record["halls"]:
                write_day(out, record)
    return ""


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--out", type=Path, required=True, help="folder that holds menus/ and raw/")
    parser.add_argument("--only-hall", action="append", help="a hall as the site names it, e.g. Arrillaga")
    parser.add_argument("--only-meal", action="append", help="Breakfast, Brunch, Lunch or Dinner")
    parser.add_argument("--only-date", action="append", help="YYYY-MM-DD, inside the site's seven-day window")
    parser.add_argument("--summary", type=Path, help="also write the run's summary to this file as JSON")
    args = parser.parse_args(argv)

    started = pacific_now()
    today = started.date().isoformat()
    session = new_session()
    counts, failed, note, exit_status = {"ok": 0, "empty": 0, "error": 0}, [], "", 0
    try:
        form = load_form(session)
        window = [site_date_to_iso(day) for day in form["days"]]
        # The window starts today. If the site and the clock disagree on what today is, a capture
        # could be filed under the wrong day, so nothing is collected.
        if window[0] != today:
            raise SiteChanged(f"the site's window starts {window[0]} but today in Pacific time is {today}")
        halls = [(value, label) for value, label in form["halls"] if not args.only_hall or value in args.only_hall]
        meals = [meal for meal in form["meals"] if not args.only_meal or meal in args.only_meal]
        days = [day for day, date in zip(form["days"], window) if not args.only_date or date in args.only_date]
        for kind, asked, offered in [("hall", args.only_hall, [hall for hall, _ in halls]), ("meal", args.only_meal, meals),
                                     ("date", args.only_date, [site_date_to_iso(day) for day in days])]:
            if missing := sorted(set(asked or []) - set(offered)):
                parser.error(f"{kind} {', '.join(missing)} is not offered by the site today ({window[0]}..{window[-1]})")
        note = sweep(session, form, days, halls, meals, today, args.out, counts, failed)
        exit_status = 1 if counts["error"] else 0
    except SiteChanged as problem:
        note, exit_status = f"site changed: {problem}", 2
    except requests.RequestException as problem:
        note, exit_status = f"network: {problem}", 2

    print(f"official {today}: {session.requests_made} requests; slots {counts['ok']} ok, {counts['empty']} empty, "
          f"{counts['error']} error" + (f"; {note}" if note else ""))
    for line in failed:
        print(f"  failed: {line}", file=sys.stderr)
    if exit_status == 2:
        print(f"official collector stopped: {note}", file=sys.stderr)
    if args.summary:
        summary = {"collector": "official", "collected_on": today, "started_at": started.isoformat(timespec="seconds"),
                   "finished_at": pacific_now().isoformat(timespec="seconds"), "requests": session.requests_made,
                   **counts, "exit_status": exit_status, "note": note, "failed": failed}
        args.summary.write_text(json.dumps(summary) + "\n", encoding="utf-8")
    return exit_status


if __name__ == "__main__":
    sys.exit(main())
