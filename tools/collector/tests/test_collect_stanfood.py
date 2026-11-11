"""collect_stanfood.py without the network: the request it sends, the bytes it writes, its dates.

    uv run --with requests --with beautifulsoup4 python -m pytest tools/collector/tests
"""
import datetime
import json
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest

sys.path.insert(0, str(Path(__file__).parents[1]))
import collect_stanfood as stanfood  # noqa: E402

UTC = datetime.timezone.utc
RESPONSE = {"status": "success", "value": {"favorites": [], "foods": {
    "j57a": {"allergens": ["MILK", "vegetarian"], "name": "Crème Brûlée Oats", "photo": None}},
    "rows": [["j57a", "stern", "breakfast"]]}}


@pytest.mark.parametrize("utc, pacific_date", [
    (datetime.datetime(2026, 11, 11, 7, 59, tzinfo=UTC), datetime.date(2026, 11, 10)),  # PST, before midnight
    (datetime.datetime(2026, 11, 11, 8, 0, tzinfo=UTC), datetime.date(2026, 11, 11)),
    (datetime.datetime(2026, 11, 1, 6, 59, tzinfo=UTC), datetime.date(2026, 10, 31)),   # PDT, the night it ended
    (datetime.datetime(2027, 3, 15, 6, 59, tzinfo=UTC), datetime.date(2027, 3, 14)),    # PDT again
])
def test_today_is_the_pacific_date(utc, pacific_date):
    assert stanfood.pacific_today(utc) == pacific_date


def test_the_query_names_the_day_as_the_app_does():
    assert stanfood.query_body(datetime.date(2026, 11, 2)) == {
        "path": "menu:day", "args": [{"day": "11-2-2026"}], "format": "json"}


def test_files_are_written_in_the_mirrors_serialization():
    # Compact, non-ASCII escaped, no newline: a re-fetch of a mirrored day was byte-identical to it.
    written = stanfood.mirror_bytes(RESPONSE)
    assert written.startswith(b'{"status":"success","value":{"favorites":[],"foods":{"j57a":{"allergens":["MILK","vegetarian"]')
    assert b"Cr\\u00e8me Br\\u00fbl\\u00e9e Oats" in written and not written.endswith(b"\n")
    assert json.loads(written) == RESPONSE


class FakeSession:
    def __init__(self, body):
        self.body, self.days, self.headers = body, [], {}

    def post(self, url, json, timeout):
        self.days.append(json["args"][0]["day"])
        return SimpleNamespace(raise_for_status=lambda: None, json=lambda: self.body)


@pytest.fixture
def fake(monkeypatch):
    session = FakeSession(RESPONSE)
    monkeypatch.setattr(stanfood.requests, "Session", lambda: session)
    monkeypatch.setattr(stanfood, "PAUSE_SECONDS", 0)
    monkeypatch.setattr(stanfood, "pacific_today", lambda: datetime.date(2026, 11, 10))
    return session


def test_default_is_one_request_for_today(fake, tmp_path):
    assert stanfood.main(["--out", str(tmp_path)]) == 0
    assert fake.days == ["11-10-2026"]
    assert (tmp_path / "raw" / "2026-11-10.json").read_bytes() == stanfood.mirror_bytes(RESPONSE)


def test_backfill_from_a_date_is_one_request_per_day_through_today(fake, tmp_path):
    assert stanfood.main(["--out", str(tmp_path), "--from", "2026-11-08", "--date", "2026-11-09"]) == 0
    assert fake.days == ["11-8-2026", "11-9-2026", "11-10-2026"]
    assert sorted(p.name for p in (tmp_path / "raw").iterdir()) == ["2026-11-08.json", "2026-11-09.json", "2026-11-10.json"]


def test_an_unexpected_response_is_not_saved_and_fails_the_run(fake, tmp_path, capsys):
    fake.body = {"status": "error", "errorMessage": "Server Error"}
    assert stanfood.main(["--out", str(tmp_path)]) == 1
    assert not (tmp_path / "raw").exists()
    assert "1 failed" in capsys.readouterr().out
