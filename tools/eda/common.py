"""Helpers for the EDA scripts: the pipeline's own connection and paths, plus what only the EDA uses.

The scripts query the tables the pipeline built in data/build/ (run `uv run tools/pipeline/build.py` first),
mostly the `menu` view: one row per offering (a dish listed at one date x hall x meal) with the
facts of its service and its dish (agents/data-pipeline.md §4.7). They never write to the data
directory; figures and CSVs go to out_dir(), which is data/build/eda/ unless EDA_OUT_DIR says otherwise.

    uv run tools/eda/02_coverage.py
"""
import re

from pipeline import common
from pipeline.common import build_dir, data_dir, out_dir, public_dir, term  # noqa: F401  (for the scripts)


def connect():
    """common.connect(), after checking that the build has produced the menu view."""
    con = common.connect()
    if not con.execute("SELECT count(*) FROM information_schema.tables WHERE table_name = 'menu'").fetchall()[0][0]:
        raise SystemExit(f"no built tables in {build_dir()}: run `uv run tools/pipeline/build.py` first")
    return con


def has_diet_labels(con) -> bool:
    """True once stage 5b has put the diet labels (final_vegetarian, final_vegan and a basis column for each) on menu.

    Before that, the scripts put NULL where a diet label would go, so they still run; the columns
    that depend on it come out empty.
    """
    present = "final_vegetarian" in [column for column, *_ in con.execute("DESCRIBE menu").fetchall()]
    if not present:
        print("(diet labels not built yet, so the diet columns below are empty: stage 5b, tools/pipeline/diet.py, builds them)")
    return present


def show(con, title: str, sql: str) -> None:
    import pandas as pd

    pd.set_option("display.width", 250)
    pd.set_option("display.max_columns", 60)
    pd.set_option("display.max_rows", 500)
    pd.set_option("display.max_colwidth", 90)
    print(f"\n## {title}")
    print(con.execute(sql).df().to_string(index=False))


# ---------------------------------------------------------------------------------------------
# First-pass, NAME-ONLY animal-protein tagger. Deliberately crude: it exists to test feasibility
# (a classifier that depends only on the dish name has the same coverage in every source and year,
# unlike anything that needs ingredients or published tags). It is NOT a validated annotation.
# ---------------------------------------------------------------------------------------------
STRONG_PLANT = re.compile(  # neutralises every animal word in the name
    r"plant[- ](?:forward|based|powered)|\bvegan\b|\bvegetarian\b|\bveggie\b|meatless|\bbeyond\b|impossible|"
    r"chick[’']?n\b|chik[’']?n|[\"“”'‘’]\s*(?:chicken|beef|pork|meat\w*|sausage|bacon|chorizo|carnitas|fish|crab|tuna)"
    r"s?\s*[\"“”'‘’]",
    re.I,
)
PLANT_SUBSTITUTE = re.compile(  # neutralises only dish-TYPE words (burger, katsu, bolognese ...), not "chicken"
    r"\btofu\b|tempeh|jackfruit|seitan|soyrizo|cauliflower|mushroom|portobello|portabello|eggplant|lentil|"
    r"chickpea|garbanzo|\bbeans?\b|falafel|\bhongos\b|vegetable|potato|\bcheese\b|\begg\b",
    re.I,
)
# class -> (explicit animal words, dish-type words that usually but not always imply that animal)
PROTEIN_PATTERNS = {
    "poultry": (r"chicken|\bpollo\b|turkey|\bduck\b|\bhen\b", r"\bwings?\b|schnitzel|tinga|yakitori|karaage|\bkatsu\b"),
    "beef": (r"\bbeef\b|steak|brisket|\bcarne\b|pastrami|corned|\bres\b",
             r"burger|meatball|meatloaf|bulgogi|barbacoa|pot roast|gyudon|gyūdon|bolognese|birria|picadillo|"
             r"ropa vieja|cheesesteak|sloppy joe|loco moco|nikujaga"),
    "pork": (r"\bpork\b|bacon|\bham\b|\bcerdo\b|prosciutto|pancetta|pepperoni|salami",
             r"carnitas|al pastor|chorizo|char siu|kalua|\bribs?\b|porchetta|chashu|tonkatsu|tonkotsu|linguica|"
             r"longanisa|\bblt\b|hot dogs?|bratwurst|kielbasa"),
    "lamb_other": (r"\blamb\b|\bgoat\b|venison|\bveal\b", r"\bgyro\b"),
    "sausage_unspecified": (r"(?!)", r"sausage"),
    "seafood": (r"\bfish\b|salmon|\btuna\b|shrimp|\bcod\b|tilapia|\bbasa\b|catfish|mahi|pollock|swai|\bcrab\b|clam|"
                r"calamari|scallop\b|scallops\b|mussel|seafood|anchov|\bprawn|lobster|\bsole\b|trout|halibut|snapper|"
                r"sardine", r"\bpoke\b|ceviche|siu mai|vongole|\bsushi\b|po.?boy"),
}
_PROTEIN_RE = {k: (re.compile(e, re.I), re.compile(t, re.I)) for k, (e, t) in PROTEIN_PATTERNS.items()}


def name_protein(dish: str) -> str:
    """'none' | 'plant_marker' | '+'-joined animal-protein classes, from the dish NAME only."""
    explicit = [k for k, (e, _) in _PROTEIN_RE.items() if e.search(dish)]
    by_type = [k for k, (_, t) in _PROTEIN_RE.items() if t.search(dish)]
    if not explicit and not by_type:
        return "none"
    if STRONG_PLANT.search(dish):
        return "plant_marker"  # Cajun Chick'n, Plant-Forward "Beef" Stew, Vegan Sausage
    if explicit:
        return "+".join(explicit)  # explicit animal word wins over dish-type words (Turkey Burger -> poultry)
    if PLANT_SUBSTITUTE.search(dish):
        return "plant_marker"  # Tofu Katsu, Mushroom Bolognese, Black Bean Burger
    return "+".join(by_type)
