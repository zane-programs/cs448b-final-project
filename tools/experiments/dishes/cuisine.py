"""A transparent, rule-based cuisine classifier for dish names.

    from cuisine import classify          # or: from experiments.dishes.cuisine import classify
    classify("chicken tikka masala")      # -> ('Indian/South Asian', '', 'Indian/South Asian:tikka/masala')

    uv run tools/experiments/dishes/cuisine.py "pad see ew" "carne asada tacos"

The rules are the rows of cuisine_lexicon.csv beside this file: a cuisine, an optional
subcuisine, a priority (1 = a defining dish name such as "bibimbap", 2 = a cuisine or nationality
word such as "korean", 3 = an indicative ingredient such as "gochujang", 4 = a weak hint,
9 = a generic staple with no cuisine) and a list of words separated by '|'. Each word matches
as a whole word of the lower-cased name, with an optional plural "s" or "es". When several rows
match, the lowest priority number wins; then the row with more matching words; then the row
that comes first in the file. A name nothing matches is 'Unclassified'.

This is the angle's own word list, kept unchanged because the cuisine shares depend on it. It
is not a reviewed annotation (an annotation variable would live in data/annotations/).

Ported from analysis/dishes/cuisine.py (old table). Unchanged in method; the lexicon is read
from this folder instead of a path relative to the working directory.
"""
import csv
import re
import sys
from pathlib import Path

LEXICON = Path(__file__).with_name("cuisine_lexicon.csv")


def load_rules(path: Path = LEXICON) -> list[tuple]:
    """The lexicon as (cuisine, subcuisine, priority, compiled pattern, row number) tuples."""
    with open(path, encoding="utf-8") as file:
        lines = [line for line in file if not line.startswith("#")]   # the first line is a comment
    rules = []
    for row_number, row in enumerate(csv.DictReader(lines)):
        words = [word.strip() for word in row["pattern"].split("|") if word.strip()]
        # Longest words first, so "pad see ew" is tried before "pad"; each is matched literally.
        alternatives = "|".join(re.escape(word) for word in sorted(words, key=len, reverse=True))
        pattern = re.compile(r"(?<![a-z])(" + alternatives + r")(?:e?s)?(?![a-z])")
        rules.append((row["cuisine"], row["subcuisine"], int(row["priority"]), pattern, row_number))
    return rules


RULES = load_rules()


def classify(name: str) -> tuple[str, str, str]:
    """(cuisine, subcuisine, matched) for a dish name. `matched` lists every rule that matched, as
    'Cuisine:word/word;Cuisine:word', so a reader can see why the winner won."""
    text = name.lower().replace("’", "'")
    hits = []
    for cuisine, subcuisine, priority, pattern, row_number in RULES:
        words = pattern.findall(text)
        if words:
            # Sort key: lowest priority, then most words matched, then earliest row.
            hits.append((priority, -len(words), row_number, cuisine, subcuisine, words))
    if not hits:
        return ("Unclassified", "", "")
    hits.sort()
    _, _, _, cuisine, subcuisine, _ = hits[0]
    matched = ";".join(f"{hit[3]}:{'/'.join(hit[5])}" for hit in hits)
    return (cuisine, subcuisine, matched)


if __name__ == "__main__":
    for dish in sys.argv[1:]:
        print(dish, "->", classify(dish))
