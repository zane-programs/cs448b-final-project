"""Flatten two Open Food Facts taxonomies into the seed table data/annotations/diet/seed/off_terms.csv (§6.3).

    uv run tools/pipeline/annotate/seed_off.py <commit>                   download both files at that commit
    uv run tools/pipeline/annotate/seed_off.py <commit> --from-dir DIR    use copies already on disk

This is the only script in the repository that uses the network, and build.py never runs it. It is
run once, by hand; its output is committed and the build reads that. Every downloaded file must have
the SHA-256 recorded in data/annotations/diet/seed/SOURCE.md, or nothing is written.

What it does, for each taxonomy file:
1. Parse the blocks. A block is one node: its English names and synonyms (`en:` line), its parents
   (`< xx:parent` lines) and its own `vegetarian:en` / `vegan:en` values.
2. Resolve vegetarian and vegan: the node's own value, else the most restrictive value among its
   parents (no > maybe > yes), recursively.
3. Find the node's anchor: the nearest of the 24 ANCHORS below among the node and its ancestors
   (breadth first, so a parent beats a grandparent). The anchor gives the category. Categories come
   from the tree, not from the yes/no values, because the values do not say which animal.
4. Write one row per English name or synonym.

Which rows count as an answer is decided by the build (tools/pipeline/diet.py), not here.
"""
import argparse
import csv
import hashlib
import re
import urllib.request
from collections import deque
from pathlib import Path

from pipeline import common
from pipeline.diet import matching_form

FILES = {"ingredients": "taxonomies/food/ingredients.txt", "additives": "taxonomies/additives.txt"}
URL = "https://raw.githubusercontent.com/openfoodfacts/openfoodfacts-server/{commit}/{path}"
COLUMNS = ["name_norm", "off_id", "taxonomy", "vegetarian", "vegan", "anchor", "contains", "policy_class"]

# Node (in matching form) -> the category of categories.csv that it and everything under it contains.
ANCHORS = {
    "pork": "pork", "pork meat": "pork", "pork fat": "pork",
    "beef": "beef", "veal": "beef",
    "sheep": "other_red_meat",
    "meat": "meat_unspecified",
    "poultry": "poultry",
    "fish": "fish",
    "shellfish": "shellfish", "crustacean": "shellfish", "mollusc": "shellfish",
    "egg": "egg",
    "honey": "honey",
    "dairy": "dairy", "milk": "dairy", "milk proteins": "dairy", "cheese": "dairy", "butter": "dairy",
    "cream": "dairy", "whey": "dairy",
    "gelatin": "other_animal", "animal fat": "other_animal", "animal": "other_animal",
}
# Nodes under these carry a policy class (§6.2): the convention in policy.csv decides what they mean.
POLICY_ANCHORS = {"cheese": "cheese", "sugar": "refined_sugar"}
RESTRICTIVENESS = ["no", "maybe", "yes"]


def seed_dir() -> Path:
    return common.annotations_dir() / "diet" / "seed"


def pinned() -> tuple[str, dict[str, str]]:
    """The commit and the SHA-256 of each file, as recorded in SOURCE.md."""
    text = (seed_dir() / "SOURCE.md").read_text(encoding="utf-8")
    commit = re.search(r"`([0-9a-f]{40})`", text)
    hashes = {name: re.search(rf"`{re.escape(path)}` \| `([0-9a-f]{{64}})`", text) for name, path in FILES.items()}
    if not commit or not all(hashes.values()):
        common.fail("SOURCE.md must name the commit and one SHA-256 per taxonomy file")
    return commit[1], {name: match[1] for name, match in hashes.items()}


def fetch(commit: str, from_dir: Path | None) -> dict[str, str]:
    """The text of both files, each checked against its recorded SHA-256."""
    recorded_commit, expected = pinned()
    if commit != recorded_commit:
        common.fail(f"commit {commit} is not the one in SOURCE.md ({recorded_commit}); update SOURCE.md first")
    texts = {}
    for name, path in FILES.items():
        if from_dir:
            content = (from_dir / Path(path).name).read_bytes()
        else:
            with urllib.request.urlopen(URL.format(commit=commit, path=path), timeout=60) as response:
                content = response.read()
        digest = hashlib.sha256(content).hexdigest()
        if digest != expected[name]:
            common.fail(f"{path}: SHA-256 {digest} differs from SOURCE.md's {expected[name]}")
        texts[name] = content.decode("utf-8")
    return texts


def parse(text: str) -> dict[str, dict]:
    """{node id: node} for every block with an English name. The id is the first English name in
    matching form; parent references are put in the same form, whatever their language prefix."""
    nodes = {}
    for block in re.split(r"\n[ \t]*\n", text):
        names, parents, values = [], [], {}
        for line in block.splitlines():
            line = line.strip()
            if line.startswith("<"):
                parents.append(matching_form(line[1:].split(":", 1)[-1]))
            elif line.startswith("en:"):
                names += [name.strip() for name in line[3:].split(",") if name.strip()]
            elif match := re.match(r"^(vegetarian|vegan):en:\s*(\w+)", line):
                values[match[1]] = match[2].lower()
        if names:
            nodes.setdefault(matching_form(names[0]), {"names": names, "parents": parents, "values": values})
    return nodes


def resolve(nodes: dict, node_id: str, prop: str, memo: dict, path=()) -> str:
    """The node's own value of prop, else the most restrictive value among its parents ('' if none)."""
    if (node_id, prop) not in memo:
        if node_id in path:
            common.fail(f"the taxonomy has a cycle through {node_id!r}")
        node = nodes[node_id]
        own = node["values"].get(prop)
        inherited = {resolve(nodes, parent, prop, memo, (*path, node_id)) for parent in node["parents"] if parent in nodes}
        memo[(node_id, prop)] = own or next((v for v in RESTRICTIVENESS if v in inherited), "")
    return memo[(node_id, prop)]


def lineage(nodes: dict, node_id: str) -> list[str]:
    """The node, then its ancestors, nearest first."""
    order, queue = [node_id], deque(nodes[node_id]["parents"])
    while queue:
        parent = queue.popleft()
        if parent in nodes and parent not in order:
            order.append(parent)
            queue.extend(nodes[parent]["parents"])
    return order


def flatten(text: str, taxonomy: str) -> list[dict]:
    nodes, memo, rows = parse(text), {}, {}
    for node_id, node in nodes.items():
        ancestry = lineage(nodes, node_id)
        anchor = next((a for a in ancestry if a in ANCHORS), "")
        policy = next((POLICY_ANCHORS[a] for a in ancestry if a in POLICY_ANCHORS), "")
        for name in node["names"]:
            row = {"name_norm": matching_form(name), "off_id": "en:" + node_id.replace(" ", "-"), "taxonomy": taxonomy,
                   "vegetarian": resolve(nodes, node_id, "vegetarian", memo), "vegan": resolve(nodes, node_id, "vegan", memo),
                   "anchor": "en:" + anchor.replace(" ", "-") if anchor else "", "contains": ANCHORS.get(anchor, ""),
                   "policy_class": policy}
            if row["name_norm"]:
                rows[(row["name_norm"], row["off_id"])] = row
    return list(rows.values())


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("commit", help="the openfoodfacts-server commit recorded in SOURCE.md")
    parser.add_argument("--from-dir", type=Path, help="read ingredients.txt and additives.txt from here instead of downloading")
    args = parser.parse_args()
    texts = fetch(args.commit, args.from_dir)
    rows = [row for name in FILES for row in flatten(texts[name], name)]
    rows.sort(key=lambda row: (row["taxonomy"], row["name_norm"], row["off_id"]))
    with open(common.output_path(seed_dir() / "off_terms.csv"), "w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=COLUMNS, lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)
    for name in FILES:
        own = [row for row in rows if row["taxonomy"] == name]
        print(f"{name}: {len(own):,} names of {len({row['off_id'] for row in own}):,} nodes")
    print(f"wrote {seed_dir() / 'off_terms.csv'}")


if __name__ == "__main__":
    main()
