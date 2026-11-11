# /// script
# requires-python = ">=3.12"
# dependencies = ["requests>=2.31"]
# ///
"""Collect one day's menu from Stanfood (https://stanfood.live), with its maintainer's permission.

    uv run tools/collector/collect_stanfood.py --out DIR                      today (Pacific)
    uv run tools/collector/collect_stanfood.py --out DIR --date 2026-11-02    a past day (repeatable)
    uv run tools/collector/collect_stanfood.py --out DIR --from 2026-11-02    every day from then to today

Stanfood keeps past days and serves any of them through the public query its own web page uses,
so a missed day can be fetched later (unlike the official site). One request per day collected;
the photos the response links to are not downloaded.

    DIR/raw/YYYY-MM-DD.json    the response exactly as the existing mirror stores it
                               (external-datasets/stanfood/raw/): {"status", "value": {favorites, foods, rows}}

A day fetched again replaces its file: the later retrieval wins. Exit status 0 when every day
asked for was saved, 1 otherwise.
"""
import argparse
import datetime
import json
import sys
import time
from pathlib import Path
from zoneinfo import ZoneInfo

import requests

# The Convex backend the site's page calls, and the query it calls (menu:day, read-only, no login).
URL = "https://handsome-viper-266.convex.cloud/api/query"
USER_AGENT = "Mozilla/5.0 (compatible; StanfordDiningResearch/1.0; student data-viz research collector)"
PACIFIC = ZoneInfo("America/Los_Angeles")
PAUSE_SECONDS = 1.2
TIMEOUT_SECONDS = 45


def pacific_today(utc_now: datetime.datetime | None = None) -> datetime.date:
    """Today's date in Pacific time (or `utc_now`'s, for the tests)."""
    return (utc_now or datetime.datetime.now(datetime.timezone.utc)).astimezone(PACIFIC).date()


def query_body(date: datetime.date) -> dict:
    # The app names a day "M-D-YYYY", without zero padding.
    return {"path": "menu:day", "args": [{"day": f"{date.month}-{date.day}-{date.year}"}], "format": "json"}


def fetch_day(session: requests.Session, date: datetime.date) -> dict:
    response = session.post(URL, json=query_body(date), timeout=TIMEOUT_SECONDS)
    response.raise_for_status()
    body = response.json()
    if body.get("status") != "success" or not isinstance(body.get("value"), dict):
        raise ValueError(f"unexpected response: {str(body)[:200]}")
    return body


def mirror_bytes(body: dict) -> bytes:
    """The mirror's serialization: compact JSON, non-ASCII escaped, no trailing newline."""
    return json.dumps(body, separators=(",", ":")).encode("ascii")


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--out", type=Path, required=True, help="folder that holds raw/")
    parser.add_argument("--date", action="append", type=datetime.date.fromisoformat, help="YYYY-MM-DD (repeatable)")
    parser.add_argument("--from", dest="first", type=datetime.date.fromisoformat, help="YYYY-MM-DD: every day from it to today")
    parser.add_argument("--summary", type=Path, help="also write the run's summary to this file, as JSON")
    args = parser.parse_args(argv)

    today = pacific_today()
    dates = set(args.date or [])
    if args.first:
        dates |= {args.first + datetime.timedelta(days=n) for n in range((today - args.first).days + 1)}
    dates = sorted(dates) or [today]

    session = requests.Session()
    session.headers.update({"User-Agent": USER_AGENT})
    saved, rows, failed = [], 0, []
    for number, date in enumerate(dates):
        if number:
            time.sleep(PAUSE_SECONDS)
        try:
            body = fetch_day(session, date)
        except (requests.RequestException, ValueError) as problem:
            failed.append(f"{date}: {problem}")
            continue
        path = args.out / "raw" / f"{date.isoformat()}.json"
        path.parent.mkdir(parents=True, exist_ok=True)
        temporary = path.with_suffix(".json.tmp")
        temporary.write_bytes(mirror_bytes(body))
        temporary.replace(path)
        saved.append(date.isoformat())
        rows += len(body["value"].get("rows", []))

    exit_status = 1 if failed else 0
    print(f"stanfood {today}: {len(dates)} requests; {len(saved)} days saved ({rows} rows), {len(failed)} failed")
    for line in failed:
        print(f"  failed: {line}", file=sys.stderr)
    if args.summary:
        summary = {"collector": "stanfood", "collected_on": today.isoformat(), "requests": len(dates),
                   "saved": saved, "rows": rows, "exit_status": exit_status, "failed": failed}
        args.summary.write_text(json.dumps(summary) + "\n", encoding="utf-8")
    return exit_status


if __name__ == "__main__":
    sys.exit(main())
