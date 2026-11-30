"""Helpers shared by the dish-name experiments in this folder (README.md here lists the scripts).

    from common import load, source_rows_in_scope, norm_name, norm_head, proteins, OUT, CHART_DATA

A script in another folder can import the same helpers as `from experiments.dishes.common import ...`
(the tools/ folder is on the Python path under `uv run`).

What is here:
  load()                   the v1 `menu` view in the default scope, plus month columns
  source_rows_in_scope()   every source's own rows, before the pipeline keeps one source per service
  norm_name(), norm_head() two looser spellings of a dish name, used to measure near-duplicates
  proteins()               which proteins a dish NAME mentions (this angle's own word lists)
  OUT, CHART_DATA          the only folders these scripts write to

Ported from analysis/dishes/common.py (old table). The old file's `ay()` and `src_family` are gone:
`shared.menu()` gives `ay` (an academic year as its starting year: 2025 = Aug 2025 to Jul 2026),
and the v1 column `source_tier` (1 official site, 2 entree.today, 3 Stanfood) replaces the
hand-written source families.
"""
from experiments.shared import connect, menu, out_dir, extra_input  # noqa: F401  (extra_input is for the scripts)

import re

import pandas as pd

from pipeline.common import read_reference

# Every file this folder writes goes below data/build/experiments/dishes/.
OUT = out_dir("dishes")
CHART_DATA = out_dir("dishes", "chart_data")

# The tier of each source (reference/sources.csv): 1 official site, 2 entree.today, 3 Stanfood.
SOURCE_TIER = {row["source"]: int(row["tier"]) for row in read_reference("sources")}


def add_month_columns(frame: pd.DataFrame) -> pd.DataFrame:
    """Add `month` (1-12) and `ym` ('2025-10') from the `dt` column that shared.menu() adds."""
    frame["month"] = frame["dt"].dt.month
    frame["ym"] = frame["dt"].dt.strftime("%Y-%m")
    return frame


def load(where: str | None = None) -> pd.DataFrame:
    """The v1 `menu` view (one row per dish listed at one date, hall and meal, from the one source
    the pipeline kept for that service), with `month` and `ym` added.

    By default this is shared.DEFAULT_SCOPE: services the hall's schedule does not rule out, with
    more than 3 dishes, and no placeholder names. That one scope replaces the old script options
    `valid_only`, `keep_unknown_hours` and `drop_placeholder`: the old default dropped services
    whose hours were unknown, while in_default_scope keeps them (schedule_status 'unknown'), which
    is what the old scripts asked for with keep_unknown_hours=True. Pass where="true" for every row.
    """
    frame = menu() if where is None else menu(where)
    return add_month_columns(frame)


def source_rows_in_scope(sources=None, include_placeholders: bool = False) -> pd.DataFrame:
    """Each source's OWN rows, before the pipeline keeps one source per service.

    This is what an experiment needs to compare two sources on the same services, or to follow a
    trend inside one source. (The `menu` view has one source per service, so a source switch
    looks like a change in the menu.) It replaces the old `load_raw()`.

    The scope is DEFAULT_SCOPE applied to each source separately:
      - the source's menu for the service was captured on or after the day itself and is not
        excluded by a known defect (`source_coverage.outcome` is 'selected' or 'lower_priority');
        forecasts are left out, as they are from `menu`
      - the hall's schedule does not rule the service out (`schedule_status` is not 'unscheduled')
      - this source lists more than 3 dishes for the service (the fragment rule, per source)
      - the name is not a placeholder, unless include_placeholders is True

    One row per source, date, hall, meal and dish_key. Columns: date, hall, meal, dish_key,
    dish_name, source, source_tier, the four published diet tags, is_placeholder, term, term_start,
    and dt, ay, month, ym. `sources` is a list of source names (None = every source).
    """
    conditions = [
        "c.outcome IN ('selected', 'lower_priority')",
        "s.schedule_status <> 'unscheduled'",
        "c.n_rows > 3",
    ]
    if sources is not None:
        names = ", ".join(f"'{source}'" for source in sources)
        conditions.append(f"r.source IN ({names})")
    if not include_placeholders:
        conditions.append("NOT is_placeholder(r.dish_key)")
    sql = f"""
        SELECT DISTINCT ON (r.source, r.date, r.hall, r.meal, r.dish_key)
               r.date, r.hall, r.meal, r.dish_key, r.dish_name, r.source,
               r.is_vegetarian, r.is_vegan, r.is_gluten_free, r.is_halal,
               is_placeholder(r.dish_key) AS is_placeholder,
               s.term, s.term_start
        FROM source_rows r
        JOIN source_coverage c USING (date, hall, meal, source)
        JOIN services s USING (date, hall, meal)
        WHERE {' AND '.join(conditions)}
        ORDER BY r.source, r.date, r.hall, r.meal, r.dish_key, r.position
    """
    con = connect()
    frame = con.execute(sql).df()
    con.close()
    frame["source_tier"] = frame["source"].map(SOURCE_TIER)
    frame["dt"] = pd.to_datetime(frame["date"])
    frame["ay"] = frame["dt"].dt.year.where(frame["dt"].dt.month >= 8, frame["dt"].dt.year - 1)
    return add_month_columns(frame)


def count_services(frame: pd.DataFrame) -> int:
    """Number of distinct services (date, hall, meal) in a frame of dish rows."""
    return len(frame[["date", "hall", "meal"]].drop_duplicates())


def is_true(tag: pd.Series) -> pd.Series:
    """A published tag as plain True/False: True only where the source says true. The tags are
    nullable (missing where a source cannot say), and a missing value must count as "not tagged";
    left as missing, a mean would skip it and overstate the share."""
    return tag.eq(True).fillna(False).astype(bool)


def any_published_tag(frame: pd.DataFrame) -> pd.Series:
    """True where the row carries at least one published diet tag (vegetarian, vegan, gluten-free
    or halal). It stands in for the old `diet_flags != ''`; the old list also had kosher, which v1
    dropped because no source ever set it."""
    tags = ["is_vegetarian", "is_vegan", "is_gluten_free", "is_halal"]
    return pd.concat([is_true(frame[tag]) for tag in tags], axis=1).any(axis=1)


# ---------------------------------------------------------------------------------------------
# Looser spellings of a dish name. They measure how many dish_keys are near-duplicates of each
# other; they never replace dish_key. The pipeline's own looser key is `dish_base_key` (hall
# suffixes, NOT HALAL markers, accents and punctuation removed); these two go further (plurals,
# parentheticals, a "with ..." tail), so 01_frequency.py reports all three side by side.
# ---------------------------------------------------------------------------------------------
STOP_WORDS = {"and", "the", "of", "a", "in", "on", "to"}


def _name_tokens(name: str) -> list[str]:
    """Lower-case words of a name after dropping *notes*, parentheticals, punctuation, stop words
    and a plural 's'."""
    text = name.lower().replace("’", "'").replace("‘", "'")
    text = re.sub(r"\*[^*]*\*", " ", text)        # *not halal* style notes
    text = re.sub(r"\([^)]*\)?", " ", text)       # parentheticals, also unclosed (truncated) ones
    text = text.replace("&", " and ").replace("w/", " with ")
    text = text.replace("'s ", "s ").replace("'", "")
    text = re.sub(r"[^a-z0-9 ]", " ", text)
    words = [word for word in text.split() if word not in STOP_WORDS]
    singular = []
    for word in words:
        if word.endswith("oes"):                  # potatoes -> potato
            singular.append(word[:-2])
        elif len(word) > 3 and word.endswith("s") and not word.endswith("ss"):
            singular.append(word[:-1])            # waffles -> waffle, but not "bass"
        else:
            singular.append(word)
    return singular


def norm_name(name: str) -> str:
    """Level 1, conservative: case, punctuation, parentheticals, *notes*, plurals, '&' = 'and'."""
    return " ".join(_name_tokens(name))


def norm_head(name: str) -> str:
    """Level 2: level 1 without a 'with ...' tail, when at least two words come before 'with'."""
    words = _name_tokens(name)
    if "with" in words:
        position = words.index("with")
        if position >= 2:
            words = words[:position]
    return " ".join(words)


# ---------------------------------------------------------------------------------------------
# Proteins named in a dish NAME. This is the angle's own word list, kept unchanged from the old
# scripts because their protein numbers depend on it. It is not tools/eda/common.py's
# name_protein() (a separate first-pass tagger with other classes) and not a validated label:
# names are the one field every source has, so it can be compared across sources and years.
# test_proteins.py prints its answer for a list of tricky names.
# ---------------------------------------------------------------------------------------------
# Plant-based stand-ins: when one of these is in the name, the animal words in it are descriptors
# ("chick'n tinga", 'plant-forward "beef" ropa vieja').
_PLANT_MEAT = re.compile(
    r"chick'?n|\"(chicken|beef|pork|steak|sausage|meatballs?|bacon|chorizo|scallops?|tuna|fish)\"|impossible|beyond|"
    r"gardein|soyrizo|meatless|plant[- ]based (burger|patty|keema|chicken|beef|sausage|meat)|"
    r"vegan (chicken|beef|sausage|chorizo|bacon|meatball|wings)|chickenless|veggie (burger|hot dog|sausage)|"
    r"vegetarian (chicken|sausage)|"
    r"plant-forward (swedish meatball|\"beef\"|chick|jerk|bolognese|sloppy|loco|tenders|gumbo)|"
    r"lentil meatball|impossible|seitan|beefless|no[- ]meat|un-?chicken|tofurky"
)
# Protein -> the words (and dish names) that imply it. Order matters only for the output order.
PROTEIN_PATTERNS = {
    "chicken": r"chicken|pollo|tinga|wings?\b|tandoori|butter chicken|katsu|karaage",
    "beef": r"beef|steak|brisket|bulgogi|carne asada|barbacoa|birria|ropa vieja|lomo saltado|picadillo|bolognese|"
            r"meatballs?|burger(?! bar)|cheesesteak|pastrami|tri[- ]tip|short rib|kalbi|galbi|oxtail|corned|pot roast|"
            r"hamburger|nihari|kaldereta|kaldareta|keftedes|chili con carne|stroganoff",
    "pork": r"pork|bacon|ham\b|carnitas|al pastor|char siu|chorizo|prosciutto|pancetta|kalua|kahlua|pernil|longganisa|"
            r"vindaloo|tonkatsu|pepperoni|sausage(?! patty)|hot dog|salami|lechon|posole|pozole|bratwurst",
    "turkey": r"turkey",
    "lamb": r"lamb|mutton|goat",
    "fish": r"fish|salmon|cod\b|tilapia|basa|pollock|tuna|catfish|ahi|halibut|mahi|trout|snapper|swai|sea bass|"
            r"branzino|poke",
    "shellfish": r"shrimp|prawn|(?<!king )(?<!oyster mushroom )\bclams?\b|vongole|crab|mussel|lobster|calamari|squid|"
                 r"seafood|(?<!king )oysters?(?! mushroom)|scallops?|frutti di mare|cioppino",
    "tofu": r"tofu",
    "tempeh": r"tempeh",
    "jackfruit": r"jackfruit",
    "egg": r"\beggs?\b|omelet|frittata|scramble",
}
_PROTEIN_RE = {protein: re.compile(pattern) for protein, pattern in PROTEIN_PATTERNS.items()}

# Groups the scripts report.
MEATS = ["chicken", "beef", "pork", "turkey", "lamb", "fish", "shellfish"]
PLANT_PROTEINS = ["tofu", "tempeh", "plant-based meat", "jackfruit"]
ALL_PROTEINS = ["chicken", "beef", "pork", "turkey", "lamb", "fish", "shellfish",
                "tofu", "tempeh", "plant-based meat", "jackfruit", "egg"]


def _matching(text: str, only: tuple[str, ...] | None = None) -> list[str]:
    """Proteins whose pattern matches the text, in PROTEIN_PATTERNS order (optionally only some)."""
    return [protein for protein, pattern in _PROTEIN_RE.items()
            if (only is None or protein in only) and pattern.search(text)]


def proteins(name: str) -> list[str]:
    """The proteins a dish name mentions, e.g. ['chicken'] or ['plant-based meat', 'tofu'].

    Read from the name only. The steps, in order:
      1. A plant-based stand-in (Chick'n, "Beef", Impossible ...) gives 'plant-based meat'; any
         meat word left in the name is a descriptor, so only tofu, tempeh, jackfruit or egg count.
      2. A name marked vegan, vegetarian, veggie or plant-forward has no meat; only tofu, tempeh
         and jackfruit count ("vegan nuoc mam", "veggie pad thai").
      3. Otherwise, vegetable dishes named after a meat dish ("black bean burger", "hongos al
         pastor", "cauliflower steak") lose the meat word, then every pattern is tried. Egg is
         dropped when the name also has chicken, beef, pork or tofu (egg is then a garnish).
    """
    text = name.lower().replace("’", "'")
    found = []

    if _PLANT_MEAT.search(text):
        found.append("plant-based meat")
        text = _PLANT_MEAT.sub(" ", text)
        text = re.sub(r"plant[- ]forward|vegan|vegetarian|veggie", " ", text)
        return found + _matching(text, only=("tofu", "tempeh", "jackfruit", "egg"))

    if re.search(r"\b(vegan|vegetarian|veggie|plant-forward|plant forward)\b", text):
        return _matching(text, only=("tofu", "tempeh", "jackfruit"))

    # A vegetable "stand-in" named after a meat dish keeps only the vegetable word.
    text = re.sub(
        r"(black bean|bean|veggie|mushroom|mushrooms|hongos|jackfruit|cauliflower|lentil|chickpea|tofu|portobello|"
        r"portabello|eggplant|tempeh|king oysters?|oyster mushroom)( [a-z&']+){0,2} "
        r"(burger|al pastor|pastor|char siu|cioppino|bolognese|gyro|carnitas|meatballs?|steaks?|sausage|chorizo|"
        r"scallops?|po boy)",
        r"\1", text)
    text = re.sub(r"king oysters?|oyster mushrooms?", " mushroom ", text)
    if re.search(r"chicken|turkey", text):
        text = text.replace("sausage", " ")                   # chicken sausage is chicken, not pork
    if "turkey" in text:
        text = re.sub(r"burger|meatballs?|chili", " ", text)  # turkey burger is turkey, not beef
    if re.search(r"pork|chicken|tofu|mushroom", text):
        text = text.replace("bulgogi", " ")                   # pork bulgogi is not beef
    text = re.sub(r"(cabbage|cauliflower|portobello|portabello|mushroom|celery root|eggplant) steaks?", " veg ", text)
    if re.search(r"\bbuns?\b", text) and not re.search(r"with bun", text):
        text = re.sub(r"hamburger bun|burger bun|\bbuns?\b|hot dog bun", " ", text)  # a bun is not a burger
    if "crumble" in text:
        text = re.sub(r"giniling|picadillo", " ", text)       # "plant crumble picadillo"

    found = _matching(text)
    if "egg" in found and len(found) > 1 and any(protein in found for protein in ("chicken", "beef", "pork", "tofu")):
        found.remove("egg")
    return found
