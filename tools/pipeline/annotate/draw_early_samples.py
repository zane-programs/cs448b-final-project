# /// script
# requires-python = ">=3.11"
# dependencies = ["duckdb"]
# ///
# SEED = 20261110
"""Draw the parts of the owner's hand-label sample (agents/data-pipeline.md §6.10) that need no model output.

    uv run tools/pipeline/annotate/draw_early_samples.py --off-dir DIR [--data-dir DIR] [--force]

Writes data/annotations/diet/gold/ingredient_sample.v1.jsonl   150 terms, four strata
       data/annotations/diet/gold/dish_sample.v1.jsonl         60 dishes, stratum no_list only

It runs before the pipeline exists, so it reads the OLD pipeline's source rows
(data/unified/all_source_rows.parquet, read-only) restricted to the seven adapted sources, and the
two Open Food Facts taxonomy files pinned in §6.3 (--off-dir holds ingredients.txt and additives.txt;
they are not in the repo). All three inputs are checked against the SHA-256 values below.
For the dishes it also reads the collector's finished day files (data/menus/, through COLLECTOR_THROUGH),
only to leave out dishes that have gained an ingredient list since the old table was built.

The keys are what matter: `term` is formed by leaf_terms() (§6.4) and `dish_key` by dish_key() (§4.2).
tools/pipeline/diet.py and tools/pipeline/common.py must form them the same way, or the labels will not join.
The lookup below only decides which stratum a term is drawn from; nothing it says is written out.

No random module: a draw is "the k keys with the smallest sha256(SEED:stratum:key)", so membership
can be re-checked key by key and does not depend on the Python version.
"""
import argparse
import hashlib
import json
import os
import re
import unicodedata
from collections import Counter, defaultdict, deque
from pathlib import Path

import duckdb

SEED = 20261110
REPO = Path(__file__).resolve().parents[3]
OUT_DIR = REPO / "data/annotations/diet/gold"
SHA256 = {
    "all_source_rows.parquet": "302c7ae11a475fc8d292a25b11de49ad431ef137846d52a9cbe88c2fe39b89bb",
    "ingredients.txt": "f4421d37be722b2cf03bcc4ed9476d5bf10252e99828abf83ee966710cc0c829",
    "additives.txt": "049ba5e1bfe9bbaae9cef339b2cc71ea2cbf6c1df12e2ed8af6f4da831de4b18",
}
# source names as the old table spells them, in the priority order of §3.1
SOURCES = ["own_collector", "neilmin", "flammingfrost", "kevintran", "deanbarrow_savor", "entree_today", "stanfood"]
LAST_DATE = "2026-11-01"  # the regression window of §9.1; later rows of the old table are forecasts
COLLECTOR_THROUGH = "2026-11-09"  # collector day files up to here are final; later ones are still being rewritten
HALLS = ["Arrillaga", "Branner", "EVGR", "Florence Moore", "Gerhard Casper", "Lakeside", "Ricker", "Stern", "Wilbur"]
MEALS = ["Breakfast", "Lunch", "Dinner"]
ALLERGEN_CODES = {"COCONUT", "EGG", "FISH", "MILK", "PEANUTS", "SESAME", "SHELLFISH", "SOY", "TREENUTS", "WHEAT"}


# ---------- keys: §4.2 and §6.4 ----------

def dish_key(name):
    """§4.2: NFKC, curly quotes straightened, whitespace collapsed, trimmed, lower-cased."""
    name = unicodedata.normalize("NFKC", name)
    name = name.replace("“", '"').replace("”", '"').replace("’", "'")
    return " ".join(name.split()).lower()


OPENERS, CLOSERS = "([{", ")]}"


def split_top(text):
    """§6.4 step 1: split on , and ; outside brackets. A stray closer is ignored; an unclosed opener runs to the end."""
    parts, depth, current = [], 0, []
    for ch in text:
        if ch in OPENERS:
            depth += 1
        elif ch in CLOSERS:
            depth = max(0, depth - 1)
        if ch in ",;" and depth == 0:
            parts.append("".join(current))
            current = []
        else:
            current.append(ch)
    parts.append("".join(current))
    return [p.strip() for p in parts if p.strip()]


def bracket_contents(item):
    """The text inside each outermost bracket of one item, in order."""
    contents, depth, start = [], 0, 0
    for i, ch in enumerate(item):
        if ch in OPENERS:
            depth += 1
            if depth == 1:
                start = i + 1
        elif ch in CLOSERS and depth > 0:
            depth -= 1
            if depth == 0:
                contents.append(item[start:i])
    if depth > 0:
        contents.append(item[start:])
    return contents


LABEL = re.compile(r"^[^:()\[\]{}]{0,40}:")  # §6.4 step 2: a leading label of up to 40 characters ending in ':'


def leaf_terms(text):
    """§6.4: the leaf terms of one ingredient string, in order, repeats kept."""
    terms = []
    for item in split_top(text):
        item = LABEL.sub("", item, count=1).strip().rstrip(". ")
        if not item:
            continue
        # step 3: a bracket holding two or more parts is a sub-ingredient list; judge the children, ignore the head
        sublists = [parts for parts in map(split_top, bracket_contents(item)) if len(parts) >= 2]
        if sublists:
            for parts in sublists:
                for part in parts:
                    terms += leaf_terms(part)
        else:
            terms.append(" ".join(item.lower().split()))  # step 4: lower-cased, whitespace collapsed
    return terms


# ---------- Open Food Facts lookup, §6.3 (used for strata only) ----------

def norm(text):
    """Matching form: accents stripped, lower-case, & -> and, non-alphanumerics -> space."""
    text = unicodedata.normalize("NFKD", text)
    text = "".join(c for c in text if not unicodedata.combining(c)).lower().replace("&", " and ")
    return " ".join(re.sub(r"[^a-z0-9]+", " ", text).split())


def singular(text):
    """Fold the plural of the last word."""
    words = text.split()
    if not words:
        return text
    last = words[-1]
    if last.endswith("ies") and len(last) > 4:
        last = last[:-3] + "y"
    elif last.endswith("oes") and len(last) > 4:
        last = last[:-2]
    elif last.endswith("es") and len(last) > 4 and last[-3] in "sxz":
        last = last[:-2]
    elif last.endswith("s") and not last.endswith("ss") and len(last) > 3:
        last = last[:-1]
    return " ".join(words[:-1] + [last])


ANCHORS = {  # an Open Food Facts node at or under one of these contains that category
    "pork": "pork", "pork meat": "pork", "pork fat": "pork", "beef": "beef", "veal": "beef",
    "sheep": "other_red_meat", "meat": "meat_unspecified", "poultry": "poultry", "fish": "fish",
    "shellfish": "shellfish", "crustacean": "shellfish", "mollusc": "shellfish", "egg": "egg", "honey": "honey",
    "dairy": "dairy", "milk": "dairy", "milk proteins": "dairy", "cheese": "dairy", "butter": "dairy",
    "cream": "dairy", "whey": "dairy", "gelatin": "other_animal", "animal fat": "other_animal", "animal": "other_animal",
}
MARKER = re.compile(  # §6.3: a term with one of these skips the lookup
    r"\b(vegan|vegetarian|plant[- ](based|forward|powered)|meatless|beyond|impossible|non[- ]?dairy|imitation"
    r"|substitute|style|flavou?r\w*|free|no|or)\b|[\"“”]")


def load_taxonomy(path, is_additives):
    """{matching form of an English name: category, or 'none' for nothing animal}. Only definite answers are kept."""
    nodes, node = {}, None
    for line in open(path, encoding="utf-8"):
        line = line.rstrip("\n")
        if not line.strip():
            node = None
        elif line.startswith("#"):
            continue
        else:
            if node is None:
                node = {"id": None, "parents": [], "names": [], "props": {}}
            prop = re.match(r"^(vegan|vegetarian):en:\s*(\S+)", line)
            if line.startswith("<"):
                node["parents"].append(norm(line[1:].split(":", 1)[1]))
            elif line.startswith("en:"):
                names = [n.strip() for n in line[3:].split(",") if n.strip()]
                if node["id"] is None and names:
                    node["id"] = norm(names[0])
                    nodes[node["id"]] = node
                node["names"] += names
            elif prop:
                node["props"][prop.group(1)] = prop.group(2)

    def inherited(node, prop, seen):
        """The node's own value, else the most restrictive value among its parents (no > maybe > yes)."""
        if node["id"] in seen:
            return None
        seen.add(node["id"])
        if prop in node["props"]:
            return node["props"][prop]
        values = {inherited(nodes[p], prop, seen) for p in node["parents"] if p in nodes}
        return next((v for v in ("no", "maybe", "yes") if v in values), None)

    def lineage(node):
        """The node's id, then its ancestors nearest first."""
        order, queue = [node["id"]], deque(node["parents"])
        while queue:
            parent = queue.popleft()
            if parent in nodes and parent not in order:
                order.append(parent)
                queue.extend(nodes[parent]["parents"])
        return order

    table = {}
    for node in nodes.values():
        ids = lineage(node)
        anchor = next((ANCHORS[i] for i in ids if i in ANCHORS), None)
        vegetarian, vegan = inherited(node, "vegetarian", set()), inherited(node, "vegan", set())
        plant = "sugar" in ids or vegan == "yes" and (is_additives or vegetarian == "yes")
        answer = anchor or ("none" if plant else None)
        if answer:
            for name in node["names"]:
                table.setdefault(norm(name), answer)
    return table


def lookup_resolves(term, tables):
    if MARKER.search(term):
        return False
    key = norm(term)
    return any(key in table or singular(key) in folded for table, folded in tables)  # whole term, then plural folded


# ---------- the draw ----------

def rank(stratum, key):
    return hashlib.sha256(f"{SEED}:{stratum}:{key}".encode()).hexdigest()


def draw(stratum, keys, k):
    return sorted(keys, key=lambda key: rank(stratum, key))[:k]


def excerpt(text, term, width=200):
    """About `width` characters of an ingredient list around the term."""
    at = max(0, text.lower().find(term))
    start = max(0, min(at - (width - len(term)) // 2, len(text) - width))
    end = min(len(text), start + width)
    return ("…" if start else "") + text[start:end].strip() + ("…" if end < len(text) else "")


def check_sha256(path):
    if hashlib.sha256(path.read_bytes()).hexdigest() != SHA256[path.name]:
        raise SystemExit(f"{path} is not the pinned file (SHA-256 differs); see the header of this script")


def write_jsonl(path, items, force):
    if path.exists() and not force:
        raise SystemExit(f"{path} exists; labels may already refer to it. Use --force only to start over.")
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        for item in items:
            f.write(json.dumps(item, ensure_ascii=False) + "\n")


def ingredient_sample(con, tables):
    occurrences, lists_with = Counter(), defaultdict(list)
    for text, n_rows in con.execute(
            "SELECT ingredients, count(*) FROM rows WHERE ingredients IS NOT NULL GROUP BY 1 ORDER BY 2 DESC, 1").fetchall():
        terms = leaf_terms(text)
        for term in terms:
            occurrences[term] += n_rows
        for term in set(terms):
            lists_with[term].append(text)  # most frequent lists first
    resolved = {t for t in occurrences if lookup_resolves(t, tables)}
    unresolved = set(occurrences) - resolved
    frequent = sorted(unresolved, key=lambda t: (-occurrences[t], t))[:50]
    rest = unresolved - set(frequent)
    strata = {  # disjoint: the unresolved terms are frequent + (rest with a marker) + (rest without)
        "model_frequent": frequent,
        "marker": draw("marker", {t for t in rest if MARKER.search(t)}, 20),
        "model_random": draw("model_random", {t for t in rest if not MARKER.search(t)}, 50),
        "lookup_random": draw("lookup_random", resolved, 30),
    }
    print(f"terms: {len(occurrences)} distinct, {len(resolved)} resolved by lookup, {len(unresolved)} not "
          f"({sum(1 for t in unresolved if MARKER.search(t))} with a marker)")
    items = [{"term": t, "n_occurrences": occurrences[t], "examples": [excerpt(x, t) for x in lists_with[t][:2]],
              "stratum": stratum} for stratum, terms in strata.items() for t in terms]
    return sorted(items, key=lambda item: rank("order", item["term"]))  # shuffled: strata are not grouped


def collector_dishes_with_lists(data_dir):
    """dish_keys with an ingredient list in the collector's day files, which are newer than the old table."""
    keys = set()
    for path in sorted((data_dir / "data/menus").glob("*.json")):
        if path.stem <= COLLECTOR_THROUGH:
            for hall in json.loads(path.read_text(encoding="utf-8"))["halls"].values():
                for slot in hall["meals"].values():
                    keys |= {dish_key(i["name"]) for i in slot.get("items") or [] if (i.get("ingredients") or "").strip()}
    return keys


def dish_sample(con, listed_since):
    # §4.2: the old table's dish_key must equal dish_key(name) for every name, or the keys below would not join
    for name, old_key in con.execute("SELECT DISTINCT dish, dish_key FROM rows").fetchall():
        if dish_key(name) != old_key:
            raise SystemExit(f"dish_key mismatch for {name!r}: {dish_key(name)!r} vs {old_key!r}")
    # the unified table as §4.3 will build it: per service, every row of the highest-priority source; no forecasts
    con.execute(f"""
        CREATE TABLE kept AS
        WITH usable AS (
            SELECT * FROM rows
            WHERE NOT provisional AND date <= '{LAST_DATE}'
              AND NOT (source = 'stanfood' AND hall = 'EVGR' AND date >= '2026-02-01')  -- stanfood_evgr_artifacts
        )
        SELECT * FROM usable
        QUALIFY priority = min(priority) OVER (PARTITION BY date, hall, meal)""")
    # no_list (§6.5): no ingredient list for this dish_key in any source row, forecasts and later dates included
    in_old_table = [key for (key,) in con.execute("""
        SELECT DISTINCT dish_key FROM kept
        WHERE dish_key NOT IN (SELECT dish_key FROM rows WHERE ingredients IS NOT NULL)""").fetchall()]
    no_list = [key for key in in_old_table if key not in listed_since]
    print(f"dishes: {con.execute('SELECT count(DISTINCT dish_key) FROM kept').fetchone()[0]} in the unified table, "
          f"{len(no_list)} with no ingredient list anywhere "
          f"({len(in_old_table) - len(no_list)} more have one only in the collector's files since {LAST_DATE})")
    items = []
    for key in draw("no_list", no_list, 60):
        offerings = con.execute(
            "SELECT DISTINCT date, hall, meal FROM kept WHERE dish_key = ?", [key]).fetchall()
        (name,) = con.execute(
            "SELECT dish FROM kept WHERE dish_key = ? GROUP BY 1 ORDER BY count(*) DESC, 1 LIMIT 1", [key]).fetchone()
        allergen_sets = []
        for codes, is_stanfood, n_rows in con.execute("""
                SELECT allergens, source = 'stanfood', count(DISTINCT (date, hall, meal)) FROM kept
                WHERE dish_key = ? AND allergens IS NOT NULL GROUP BY 1, 2 ORDER BY 3 DESC, 1, 2""", [key]).fetchall():
            codes = sorted(c for c in codes.split(";") if c)
            assert set(codes) <= ALLERGEN_CODES, codes
            allergen_sets.append({"codes": codes, "n_rows": n_rows,
                                  "origin": "stanfood_snapshot" if is_stanfood else "official"})
        items.append({
            "dish_key": key, "dish_name": name,
            "halls": [h for h in HALLS if h in {o[1] for o in offerings}],
            "meals": [m for m in MEALS if m in {o[2] for o in offerings}],
            "n_offerings": len(offerings),
            "first_date": min(o[0] for o in offerings), "last_date": max(o[0] for o in offerings),
            "ingredient_lists": [], "allergen_sets": allergen_sets, "stratum": "no_list"})
    return sorted(items, key=lambda item: rank("order", item["dish_key"]))


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--off-dir", required=True, type=Path, help="folder with the pinned ingredients.txt and additives.txt")
    parser.add_argument("--data-dir", type=Path,
                        default=Path(os.environ.get("DINING_DATA_DIR", "~/stanford-dining-data-exploration")))
    parser.add_argument("--force", action="store_true", help="overwrite existing sample files")
    args = parser.parse_args()
    source_rows = args.data_dir.expanduser() / "data/unified/all_source_rows.parquet"
    for path in (source_rows, args.off_dir / "ingredients.txt", args.off_dir / "additives.txt"):
        check_sha256(path)

    con = duckdb.connect()  # in memory; the data directory is only read
    priority = " ".join(f"WHEN '{s}' THEN {i}" for i, s in enumerate(SOURCES, 1))
    con.execute(f"""
        CREATE TABLE rows AS
        SELECT date, hall, meal, dish, dish_key, source, provisional, allergens,
               nullif(trim(ingredients), '') AS ingredients, CASE source {priority} END AS priority
        FROM read_parquet('{source_rows}') WHERE source IN {tuple(SOURCES)}""")

    tables = []
    for name in ("ingredients.txt", "additives.txt"):
        table = load_taxonomy(args.off_dir / name, is_additives=name == "additives.txt")
        folded = {singular(key) for key in table}
        tables.append((table, folded))

    write_jsonl(OUT_DIR / "ingredient_sample.v1.jsonl", ingredient_sample(con, tables), args.force)
    listed_since = collector_dishes_with_lists(args.data_dir.expanduser())
    write_jsonl(OUT_DIR / "dish_sample.v1.jsonl", dish_sample(con, listed_since), args.force)


if __name__ == "__main__":
    main()
