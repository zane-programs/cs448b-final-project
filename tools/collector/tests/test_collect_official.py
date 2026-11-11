"""collect_official.py on saved pages: the form, the parser, the day-file rule, Pacific dates.

No network: where the script would talk to the site, a stand-in session replays saved pages.
Run with the collector's two libraries added to the pipeline's environment:

    uv run --with requests --with beautifulsoup4 pytest tools/collector/tests
"""
import datetime
import gzip
import json
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest

sys.path.insert(0, str(Path(__file__).parents[1]))
import collect_official as official  # noqa: E402

FIXTURES = Path(__file__).parent / "fixtures"
MENU_PAGE = (FIXTURES / "menu_page.html").read_text()
EMPTY_PAGE = (FIXTURES / "empty_page.html").read_text()
UTC = datetime.timezone.utc


# ---------------------------------------------------------------- Pacific dates

@pytest.mark.parametrize("utc, pacific_date", [
    # Midnight in November (PST, UTC-8): 07:59 UTC is still the evening before.
    (datetime.datetime(2026, 11, 11, 7, 59, 59, tzinfo=UTC), "2026-11-10"),
    (datetime.datetime(2026, 11, 11, 8, 0, 0, tzinfo=UTC), "2026-11-11"),
    # The night daylight saving ended (2026-11-01): midnight was 07:00 UTC, the next one 08:00 UTC.
    (datetime.datetime(2026, 11, 1, 6, 59, 59, tzinfo=UTC), "2026-10-31"),
    (datetime.datetime(2026, 11, 1, 7, 0, 0, tzinfo=UTC), "2026-11-01"),
    (datetime.datetime(2026, 11, 2, 7, 59, 59, tzinfo=UTC), "2026-11-01"),
    (datetime.datetime(2026, 11, 2, 8, 0, 0, tzinfo=UTC), "2026-11-02"),
    # The night it begins (2027-03-14): midnight is at 08:00 UTC, the next at 07:00 UTC.
    (datetime.datetime(2027, 3, 14, 7, 59, 59, tzinfo=UTC), "2027-03-13"),
    (datetime.datetime(2027, 3, 15, 6, 59, 59, tzinfo=UTC), "2027-03-14"),
    (datetime.datetime(2027, 3, 15, 7, 0, 0, tzinfo=UTC), "2027-03-15"),
])
def test_dates_are_pacific_whatever_the_clock_zone(utc, pacific_date):
    assert official.pacific_now(utc).date().isoformat() == pacific_date


def test_capture_time_carries_the_pacific_offset():
    assert official.pacific_now(datetime.datetime(2026, 11, 11, 6, 30, tzinfo=UTC)).isoformat() == "2026-11-10T22:30:00-08:00"
    assert official.pacific_now(datetime.datetime(2026, 10, 31, 5, 30, tzinfo=UTC)).isoformat() == "2026-10-30T22:30:00-07:00"


def test_site_dates_are_not_zero_padded():
    assert official.site_date_to_iso("11/2/2026") == "2026-11-02"


# ---------------------------------------------------------------- the form

def test_read_form_takes_hidden_fields_and_dropdowns_from_the_page():
    form = official.read_form(MENU_PAGE)
    assert form["hidden"]["__EVENTVALIDATION"] == "ZmFrZS1ldmVudHZhbGlkYXRpb24tMQ=="
    assert form["hidden"]["__VIEWSTATEGENERATOR"] == "5ABBD323"
    assert form["halls"] == [("Arrillaga", "Arrillaga Family Dining Commons"), ("Stern", "Stern Dining")]
    assert form["days"] == ["11/10/2026", "11/11/2026"]
    assert form["meals"] == ["Breakfast", "Lunch", "Dinner", "Brunch"]


def test_a_page_without_event_validation_is_a_site_change():
    downlevel = MENU_PAGE.replace('name="__EVENTVALIDATION"', 'name="something_else"')
    with pytest.raises(official.SiteChanged, match="__EVENTVALIDATION"):
        official.read_form(downlevel)


def test_selected_reads_the_echoed_dropdowns():
    soup = official.BeautifulSoup(EMPTY_PAGE, "html.parser")
    assert official.selected(soup) == ("Arrillaga", "11/10/2026", "Brunch")


# ---------------------------------------------------------------- the parser

def test_parse_menu_reads_header_and_every_field():
    menu = official.parse_menu(MENU_PAGE)
    assert menu["header"] == "Tuesday 11/10/2026 | Lunch at Arrillaga Family Dining Commons"
    assert (menu["header_date"], menu["header_meal"], menu["header_hall"]) == ("2026-11-10", "Lunch", "Arrillaga Family Dining Commons")
    assert menu["page_notes"] == [{"class": "clsSharedFacility", "text": "Prepared in a kitchen that handles all major allergens."}]
    soup, salad, bowl = menu["items"]

    assert soup == {
        "order": 0, "name": "Lantern Noodle Soup", "item_id": "4860996", "item_id_kind": "numeric",
        "description": "",
        "ingredients": "wheat noodles, broth ( soy ), scallions",  # the laptop collector's spacing, kept for parity
        "allergens": ["SOY", "WHEAT"], "trace_allergens": [], "mindful": "",
        "diet": {"gluten_free": False, "vegetarian": False, "vegan": False, "halal": False, "kosher": False},
        "diet_combo": "", "icons": [], "css_classes": ["clsMenuItem", "clsDietCombo_"], "hidden_text": {},
    }
    # Tags from the row classes and the icon images; vegan is not also vegetarian, as on the site.
    assert salad["diet"] == {"gluten_free": True, "vegetarian": False, "vegan": True, "halal": False, "kosher": False}
    assert (salad["item_id"], salad["item_id_kind"], salad["diet_combo"]) == ("520454-02", "numeric_variant", "GFVGN")
    assert salad["icons"] == [{"src": "images/icons/GF2.png", "alt": "GF", "title": "Gluten Free"},
                              {"src": "images/icons/VGN2.png", "alt": "VGN", "title": "Vegan"}]
    assert (salad["ingredients"], salad["allergens"], salad["trace_allergens"]) == (
        "kale, apples, cider vinegar", [], ["SESAME", "TREENUTS"])
    # Text inside a display:none row is kept and also reported, so a change on the site is noticed.
    assert (bowl["item_id"], bowl["item_id_kind"]) == ("USF#7328065", "usfoods_product")
    assert bowl["description"] == "Farro, roasted squash and herbs"
    assert bowl["hidden_text"] == {"description": "Farro, roasted squash and herbs"}
    assert bowl["trace_allergens"] == [] and bowl["diet"]["vegetarian"]


def test_an_empty_page_has_no_header_and_no_dishes():
    menu = official.parse_menu(EMPTY_PAGE)
    assert (menu["header"], menu["items"], menu["page_notes"]) == (None, [], [])


def test_item_id_kinds():
    assert [official.item_id_kind(code) for code in ["4860996", "520454-02", "USF#7328065", "SoupoftheDay", None]] == [
        "numeric", "numeric_variant", "usfoods_product", "named", None]


# ---------------------------------------------------------------- the day file

def capture(collected_on: str, status: str, items: list, at: str) -> tuple[dict, dict]:
    """A capture entry and the parsed menu it came from."""
    menu = {"header": "h" if items else None, "header_hall": "Arrillaga Family Dining Commons" if items else None,
            "page_notes": [], "items": items}
    entry = {"collected_on": collected_on, "status": status, "n_items": len(items),
             "fingerprint": official.fingerprint(items) if items else None, "raw": None, "collected_at": at}
    return entry, menu


DISH_A = official.parse_menu(MENU_PAGE)["items"][:1]
DISH_B = official.parse_menu(MENU_PAGE)["items"][1:2]


def test_first_capture_creates_the_slot_in_the_laptop_format():
    day = official.new_day("2026-11-12")
    official.record_capture(day, "Arrillaga", "Arrillaga Family Dining Commons", "Lunch", *capture("2026-11-10", "ok", DISH_A, "t1"))
    slot = day["halls"]["Arrillaga"]["meals"]["Lunch"]
    assert list(slot) == ["status", "header", "latest_capture", "n_distinct_versions", "captures", "page_notes", "items"]
    assert (slot["status"], slot["latest_capture"], slot["n_distinct_versions"], slot["items"]) == ("ok", "2026-11-10", 1, DISH_A)
    assert day["halls"]["Arrillaga"]["name"] == "Arrillaga Family Dining Commons"
    assert day["weekday"] == "Thursday"


def test_a_later_capture_the_same_day_replaces_that_days_entry_and_keeps_the_others():
    day = official.new_day("2026-11-12")
    record = lambda *args: official.record_capture(day, "Arrillaga", "", "Lunch", *capture(*args))  # noqa: E731
    record("2026-11-10", "ok", DISH_A, "2026-11-10T11:00:00-08:00")
    record("2026-11-11", "ok", DISH_A, "2026-11-11T11:00:00-08:00")
    record("2026-11-11", "ok", DISH_B, "2026-11-11T17:00:00-08:00")  # the menu changed during the day
    slot = day["halls"]["Arrillaga"]["meals"]["Lunch"]
    assert [(c["collected_on"], c["collected_at"]) for c in slot["captures"]] == [
        ("2026-11-10", "2026-11-10T11:00:00-08:00"), ("2026-11-11", "2026-11-11T17:00:00-08:00")]
    assert (slot["items"], slot["latest_capture"], slot["n_distinct_versions"]) == (DISH_B, "2026-11-11", 2)


def test_a_forecast_never_replaces_a_same_day_capture():
    day = official.new_day("2026-11-12")
    official.record_capture(day, "Arrillaga", "", "Lunch", *capture("2026-11-12", "ok", DISH_A, "2026-11-12T11:00:00-08:00"))
    # A capture dated before the menu's day arrives afterwards (a clock or a file out of order).
    official.record_capture(day, "Arrillaga", "", "Lunch", *capture("2026-11-11", "empty", [], "2026-11-11T22:30:00-08:00"))
    slot = day["halls"]["Arrillaga"]["meals"]["Lunch"]
    assert (slot["status"], slot["latest_capture"], slot["items"]) == ("ok", "2026-11-12", DISH_A)
    assert [c["collected_on"] for c in slot["captures"]] == ["2026-11-11", "2026-11-12"]  # kept as history


def test_write_day_sorts_counts_and_uses_the_laptop_layout(tmp_path):
    day = official.new_day("2026-11-10")
    official.record_capture(day, "Stern", "", "Lunch", *capture("2026-11-10", "ok", DISH_A + DISH_B, "t"))
    official.record_capture(day, "Arrillaga", "", "Lunch", *capture("2026-11-10", "ok", DISH_A, "t"))
    official.record_capture(day, "Arrillaga", "", "Brunch", *capture("2026-11-10", "empty", [], "t"))
    official.write_day(tmp_path, day)
    text = (tmp_path / "menus" / "2026-11-10.json").read_text(encoding="utf-8")
    written = json.loads(text)
    assert text == json.dumps(written, ensure_ascii=False, indent=1) + "\n"
    assert list(written) == ["schema_version", "date", "weekday", "source", "n_items", "halls"]
    assert list(written["halls"]) == ["Arrillaga", "Stern"]
    assert list(written["halls"]["Arrillaga"]["meals"]) == ["Brunch", "Lunch"]
    assert written["n_items"] == 3


def test_saved_pages_drop_the_session_tokens_so_an_unchanged_menu_saves_the_same_bytes(tmp_path):
    again = MENU_PAGE.replace("dG9rZW4tMQ==", "dG9rZW4tOQ==")  # a second fetch: new tokens, same menu
    first = official.save_raw(tmp_path / "a", "2026-11-10", "Arrillaga", "Lunch", MENU_PAGE)
    official.save_raw(tmp_path / "b", "2026-11-10", "Arrillaga", "Lunch", again)
    assert first == "raw/2026-11-10/Arrillaga__Lunch__c2026-11-10.html.gz"
    assert (tmp_path / "a" / first).read_bytes() == (tmp_path / "b" / first).read_bytes()
    saved = gzip.decompress((tmp_path / "a" / first).read_bytes()).decode()
    assert 'id="__VIEWSTATE" value=""' in saved and 'id="__EVENTVALIDATION" value=""' in saved
    assert official.parse_menu(saved) == official.parse_menu(MENU_PAGE)


# ---------------------------------------------------------------- the flow, with a stand-in session

class FakeSession:
    """Replays (url, page) responses in order; records what was sent."""

    def __init__(self, responses):
        self.responses, self.sent, self.requests_made = list(responses), [], 0

    def _next(self, method, data):
        self.sent.append((method, data))
        url, text = self.responses.pop(0)
        return SimpleNamespace(url=url, status_code=200, text=text)

    def get(self, url, timeout):
        return self._next("GET", None)

    def post(self, url, data, timeout):
        return self._next("POST", data)


ERROR_PAGE = ("https://rdeapps.stanford.edu/dininghallmenu/ErrorPage.aspx?aspxerrorpath=/dininghallmenu/Menu.aspx",
              "<html>An application error has occurred</html>")


@pytest.fixture(autouse=True)
def no_pause(monkeypatch):
    monkeypatch.setattr(official, "PAUSE_SECONDS", 0)


def test_a_refused_post_reloads_the_form_and_tries_once_more():
    session = FakeSession([ERROR_PAGE, (official.URL, MENU_PAGE), (official.URL, MENU_PAGE)])
    form = official.read_form(EMPTY_PAGE)
    status, html, next_form, reason = official.fetch_slot(session, form, "Arrillaga", "11/10/2026", "Lunch")
    assert (status, reason) == ("ok", "")
    assert [method for method, _ in session.sent] == ["POST", "GET", "POST"]
    first_post, second_post = session.sent[0][1], session.sent[2][1]
    assert first_post["__EVENTVALIDATION"] == "ZmFrZS1ldmVudHZhbGlkYXRpb24tMg=="   # the form it was given
    assert second_post["__EVENTVALIDATION"] == "ZmFrZS1ldmVudHZhbGlkYXRpb24tMQ=="  # the freshly loaded one
    assert second_post[official.DAY_FIELD] == "11/10/2026" and second_post["ctl00$MainContent$btnRefresh"] == "Refresh"


def test_a_page_echoing_another_slot_is_an_error_after_one_retry():
    session = FakeSession([(official.URL, EMPTY_PAGE), (official.URL, MENU_PAGE), (official.URL, EMPTY_PAGE),
                           (official.URL, MENU_PAGE)])
    status, _, _, reason = official.fetch_slot(session, official.read_form(MENU_PAGE), "Arrillaga", "11/10/2026", "Lunch")
    assert status == "error" and "instead of" in reason


def test_a_changed_form_flow_exits_2_with_a_one_line_reason(monkeypatch, tmp_path, capsys):
    session = FakeSession([(official.URL, MENU_PAGE.replace('name="__EVENTVALIDATION"', 'name="x"'))])
    monkeypatch.setattr(official, "new_session", lambda: session)
    assert official.main(["--out", str(tmp_path)]) == 2
    assert capsys.readouterr().err.strip() == "official collector stopped: site changed: the menu page has no __EVENTVALIDATION field"
    assert not (tmp_path / "menus").exists()


def test_a_sweep_writes_the_day_file_and_keeps_only_same_day_pages(monkeypatch, tmp_path, capsys):
    # Arrillaga x Lunch and Brunch on 11/10 (today) and 11/11: one GET, then four POSTs.
    tomorrow_lunch = MENU_PAGE.replace('selected="selected" value="11/10/2026"', 'value="11/10/2026"') \
        .replace('<option value="11/11/2026">', '<option selected="selected" value="11/11/2026">') \
        .replace("Tuesday 11/10/2026", "Wednesday 11/11/2026")
    tomorrow_brunch = EMPTY_PAGE.replace('selected="selected" value="11/10/2026"', 'value="11/10/2026"') \
        .replace('<option value="11/11/2026">', '<option selected="selected" value="11/11/2026">')
    session = FakeSession([(official.URL, MENU_PAGE), (official.URL, MENU_PAGE), (official.URL, EMPTY_PAGE),
                           (official.URL, tomorrow_lunch), (official.URL, tomorrow_brunch)])
    monkeypatch.setattr(official, "new_session", lambda: session)
    monkeypatch.setattr(official, "pacific_now", lambda utc_now=None: datetime.datetime(2026, 11, 10, 11, 0, 7, tzinfo=official.PACIFIC))
    summary = tmp_path / "summary.json"
    status = official.main(["--out", str(tmp_path / "official"), "--only-hall", "Arrillaga",
                            "--only-meal", "Lunch", "--only-meal", "Brunch", "--summary", str(summary)])
    assert status == 0
    assert capsys.readouterr().out.strip() == "official 2026-11-10: 5 requests; slots 2 ok, 2 empty, 0 error"
    today = json.loads((tmp_path / "official/menus/2026-11-10.json").read_text())["halls"]["Arrillaga"]["meals"]
    assert today["Lunch"]["captures"] == [{"collected_on": "2026-11-10", "status": "ok", "n_items": 3,
                                          "fingerprint": official.fingerprint(today["Lunch"]["items"]),
                                          "raw": "raw/2026-11-10/Arrillaga__Lunch__c2026-11-10.html.gz",
                                          "collected_at": "2026-11-10T11:00:07-08:00"}]
    tomorrow = json.loads((tmp_path / "official/menus/2026-11-11.json").read_text())["halls"]["Arrillaga"]["meals"]
    assert tomorrow["Lunch"]["captures"][0]["raw"] is None  # a forecast: parsed, page not kept
    assert sorted(p.name for p in (tmp_path / "official/raw").rglob("*.gz")) == [
        "Arrillaga__Brunch__c2026-11-10.html.gz", "Arrillaga__Lunch__c2026-11-10.html.gz"]
    assert json.loads(summary.read_text())["requests"] == 5
