"""What does a saved copy of an R&DE page say? Prints the passages of a saved HTML page that match
a pattern, with some text around each.

By default it reads the Wayback Machine's copy of the Eat Well Stanford page from 2026-05-20,
which the old run saved, and looks for the vegan and vegetarian claim ("Our menus are typically
about over 50% vegan and 80% vegetarian"). The page's tags are removed first (table cells are
kept apart with " | " and rows with " ;; ").

    uv run tools/experiments/context/wayback_text.py
    uv run tools/experiments/context/wayback_text.py analysis/_verify/wayback/eatwell_20260520.html "halal" 4000

Arguments, all optional: the saved page (relative to the exploration folder, see
shared.extra_input), a regular expression, and the most characters to print. Prints only.

Ported from analysis/context/scripts/wayback_text.py, offline. The old script fetched a capture
from the Wayback Machine (any timestamp and address) over the network; this one only reads a page
that is already saved, so it can show only the 2026-05-20 Eat Well copy (the one saved page). The
claim history over the other captures is in analysis/context/eatwell_claim_history.csv, which the
old run wrote by hand from its fetches and which is not reproduced here.
"""
import html
import re
import sys

from experiments.shared import extra_input

page_path = sys.argv[1] if len(sys.argv) > 1 else "analysis/_verify/wayback/eatwell_20260520.html"
pattern = sys.argv[2] if len(sys.argv) > 2 else r"\d+% vegan"
max_chars = int(sys.argv[3]) if len(sys.argv) > 3 else 4000

text = extra_input(page_path).read_text(encoding="utf-8", errors="ignore")
# The page is read as plain text, never run: scripts and styles are dropped, tags become spaces.
text = re.sub(r"<(script|style).*?</\1>", "", text, flags=re.S)
text = re.sub(r"</(td|th)>", " | ", text)
text = re.sub(r"</tr>", " ;; ", text)
text = html.unescape(re.sub(r"<[^>]+>", " ", text))
text = re.sub(r"\s+", " ", text)

passages = [text[max(0, match.start() - 150): match.end() + 350] for match in re.finditer(pattern, text)]
print(("\n--\n".join(passages))[:max_chars] if passages else "(no match)")
