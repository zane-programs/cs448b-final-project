"""Tiny local labelling server. Standard library only.

    uv run pipeline/annotate/label_app/server.py ingredients|dishes|conflicts
        [--in PATH] [--out PATH] [--annotator NAME] [--port 8765]

Every label is written to the output CSV the moment it is made.
"""
import argparse
import csv
import json
import os
import tempfile
import threading
import webbrowser
from datetime import date
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

APP_DIR = Path(__file__).resolve().parent
REPO_ROOT = APP_DIR.parents[2]

CATEGORIES = ["beef", "pork", "other_red_meat", "meat_unspecified", "poultry",
              "fish", "shellfish", "dairy", "egg", "honey", "other_animal"]
YES_NO = {"yes", "no", "cannot_tell", "varies"}
VARIABLES = {"vegetarian", "vegan", "halal"}
VALUES = {"yes", "no", "varies", "unknown"}

# fields hidden from the browser: these labels are blind
HIDDEN = {"stratum"}

TASKS = {
    "ingredients": {
        "in": "annotations/diet/gold/ingredient_sample.v1.jsonl",
        "out": "annotations/diet/gold/ingredient_gold.v1.csv",
        "header": ["term", "is_ingredient", "contains", "may_contain", "unsure",
                   "annotator", "date", "stratum", "note"],
        "key": ["term"],
    },
    "dishes": {
        "in": "annotations/diet/gold/dish_sample.v1.jsonl",
        "out": "annotations/diet/gold/dish_gold.v1.csv",
        "header": ["dish_key", "vegetarian", "vegan", "contains",
                   "annotator", "date", "stratum", "note"],
        "key": ["dish_key"],
    },
    "conflicts": {
        "in": "build/conflicts_for_owner.csv",
        "out": "annotations/diet/owner_decisions.csv",
        "header": ["dish_key", "variable", "value", "decided_by", "date", "note"],
        "key": ["dish_key", "variable"],
    },
}

write_lock = threading.Lock()


# ---------- paths ----------

def safe_path(text):
    """Resolve a path and refuse anything outside the repo (relative paths are repo-relative)."""
    path = Path(text)
    path = (path if path.is_absolute() else REPO_ROOT / path).resolve()
    if path != REPO_ROOT and REPO_ROOT not in path.parents:
        raise SystemExit(f"Refusing path outside the repo: {path}")
    return path


# ---------- reading items ----------

def load_items(task, path):
    if not path.exists():
        raise SystemExit(f"Input file not found: {path}")
    with open(path, newline="", encoding="utf-8") as f:
        if task == "conflicts":
            return list(csv.DictReader(f))
        return [json.loads(line) for line in f if line.strip()]


def infer_variable(item):
    """Which variable a conflict row is about, or None if the owner must say."""
    if item.get("variable") in VARIABLES:
        return item["variable"]
    code = item.get("conflict", "").lower()
    if code.startswith("halal_"):
        return "halal"
    has_vegan, has_veg = "vegan" in code, "vegetarian" in code
    if has_vegan != has_veg:
        return "vegan" if has_vegan else "vegetarian"
    return None


def public_item(item):
    return {k: v for k, v in item.items() if k not in HIDDEN}


# ---------- the output file ----------

def ensure_output(path, header):
    path.parent.mkdir(parents=True, exist_ok=True)
    if not path.exists():
        with open(path, "w", newline="", encoding="utf-8") as f:
            csv.writer(f).writerow(header)
        return
    with open(path, newline="", encoding="utf-8") as f:
        first = next(csv.reader(f), None)
    if first != header:
        raise SystemExit(f"{path} has an unexpected header: {first}")


def read_rows(path):
    with open(path, newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def row_key(key_cols, row):
    return tuple(row[c] for c in key_cols)


def save_row(path, header, key_cols, row):
    """Append the row, or replace the existing row with the same key (atomic rewrite)."""
    with write_lock:
        rows = read_rows(path)
        key = row_key(key_cols, row)
        if any(row_key(key_cols, r) == key for r in rows):
            rows = [row if row_key(key_cols, r) == key else r for r in rows]
            rewrite_atomically(path, header, rows)
        else:
            with open(path, "a", newline="", encoding="utf-8") as f:
                csv.DictWriter(f, header).writerow(row)
                # Flush to the OS now so a closed tab or killed server loses nothing.
                f.flush()
                os.fsync(f.fileno())


def rewrite_atomically(path, header, rows):
    fd, tmp = tempfile.mkstemp(dir=path.parent, suffix=".tmp")
    with os.fdopen(fd, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, header)
        writer.writeheader()
        writer.writerows(rows)
        f.flush()
        os.fsync(f.fileno())
    os.replace(tmp, path)


def find_label(task, item, rows):
    """The saved row for this item, or None."""
    spec = TASKS[task]
    if task == "conflicts":
        variable = infer_variable(item)
        for r in rows:
            if r["dish_key"] != item["dish_key"]:
                continue
            if r["variable"] == variable or (variable is None and r["variable"] != "halal"):
                return r
        return None
    field = spec["key"][0]
    for r in rows:
        if r[field] == item[field]:
            return r
    return None


def first_unlabelled(task, items, rows):
    """Index of the first item with no saved label (used on start and by tests)."""
    for i, item in enumerate(items):
        if find_label(task, item, rows) is None:
            return i
    return len(items)


# ---------- turning a browser payload into a CSV row ----------

def clean_categories(value):
    value = value or []
    unknown = [c for c in value if c not in CATEGORIES]
    if unknown:
        raise ValueError(f"unknown category: {unknown[0]}")
    return [c for c in CATEGORIES if c in value]  # canonical order, no duplicates


def build_row(task, item, payload, annotator, today=None):
    today = today or date.today().isoformat()
    note = (payload.get("note") or "").strip()
    if task == "ingredients":
        contains = clean_categories(payload.get("contains"))
        may = [c for c in clean_categories(payload.get("may_contain")) if c not in contains]
        is_ingredient = bool(payload.get("is_ingredient", True))
        if not is_ingredient:
            contains, may = [], []
        return {"term": item["term"], "is_ingredient": str(is_ingredient).lower(),
                "contains": ";".join(contains), "may_contain": ";".join(may),
                "unsure": str(bool(payload.get("unsure"))).lower(),
                "annotator": annotator, "date": today,
                "stratum": item.get("stratum", ""), "note": note}
    if task == "dishes":
        vegetarian, vegan = payload.get("vegetarian"), payload.get("vegan")
        if vegetarian not in YES_NO or vegan not in YES_NO:
            raise ValueError("vegetarian/vegan must be yes, no, cannot_tell or varies")
        return {"dish_key": item["dish_key"], "vegetarian": vegetarian, "vegan": vegan,
                "contains": ";".join(clean_categories(payload.get("contains"))),
                "annotator": annotator, "date": today,
                "stratum": item.get("stratum", ""), "note": note}
    variable = infer_variable(item) or payload.get("variable")
    if variable not in VARIABLES:
        raise ValueError("variable must be vegetarian, vegan or halal")
    if payload.get("value") not in VALUES:
        raise ValueError("value must be yes, no, varies or unknown")
    return {"dish_key": item["dish_key"], "variable": variable, "value": payload["value"],
            "decided_by": annotator, "date": today, "note": note}


# ---------- HTTP ----------

def make_handler(task, items, out_path, annotator):
    spec = TASKS[task]
    index_html = (APP_DIR / "index.html").read_bytes()

    class Handler(BaseHTTPRequestHandler):
        def send(self, code, body, ctype="application/json"):
            if not isinstance(body, bytes):
                body = json.dumps(body).encode()
            self.send_response(code)
            self.send_header("Content-Type", ctype)
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def do_GET(self):
            if self.path in ("/", "/index.html"):
                self.send(200, index_html, "text/html; charset=utf-8")
            elif self.path == "/api/state":
                self.send(200, self.state())
            else:
                self.send(404, {"error": "not found"})

        def state(self):
            rows = read_rows(out_path)
            public = []
            labels = {}
            for i, item in enumerate(items):
                shown = public_item(item)
                if task == "conflicts":
                    shown["variable"] = infer_variable(item)
                public.append(shown)
                label = find_label(task, item, rows)
                if label:
                    labels[i] = label
            return {"task": task, "annotator": annotator, "items": public, "labels": labels}

        def do_POST(self):
            if self.path != "/api/label":
                return self.send(404, {"error": "not found"})
            # A page on another site could try to post to this local server; only accept our own page.
            origin = self.headers.get("Origin")
            if origin and origin != f"http://{self.headers.get('Host')}":
                return self.send(403, {"error": "cross-origin request refused"})
            try:
                payload = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
                item = items[int(payload["id"])]
                row = build_row(task, item, payload, annotator)
                save_row(out_path, spec["header"], spec["key"], row)
            except (ValueError, KeyError, IndexError, TypeError) as e:
                return self.send(400, {"error": str(e)})
            self.send(200, {"row": row})

        def log_message(self, *args):
            pass

    return Handler


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("task", choices=TASKS)
    parser.add_argument("--in", dest="inp")
    parser.add_argument("--out")
    parser.add_argument("--annotator", default=os.environ.get("USER", "annotator"))
    parser.add_argument("--port", type=int, default=8765)
    parser.add_argument("--no-open", action="store_true", help="do not open a browser")
    args = parser.parse_args()

    spec = TASKS[args.task]
    in_path = safe_path(args.inp or spec["in"])
    out_path = safe_path(args.out or spec["out"])
    items = load_items(args.task, in_path)
    ensure_output(out_path, spec["header"])

    start = first_unlabelled(args.task, items, read_rows(out_path))
    print(f"{args.task}: {len(items)} items, resuming at item {start + 1} -> {out_path}")

    handler = make_handler(args.task, items, out_path, args.annotator)
    # Bind to localhost only: this server writes files and must not be reachable from the network.
    server = ThreadingHTTPServer(("127.0.0.1", args.port), handler)
    url = f"http://127.0.0.1:{args.port}/"
    print(f"Open {url}  (Ctrl-C to stop)")
    if not args.no_open:
        webbrowser.open(url)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    main()
