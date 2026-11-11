"""Shared helpers for the EDA scripts.

Every script in this folder is read-only over the data directory: it opens the parquet/CSV/JSON
files in place and never writes there. Data directory = first CLI argument that is a directory,
else $DINING_DATA_DIR, else ~/stanford-dining-data-exploration.
"""
from __future__ import annotations

import os
import re
import sys
from pathlib import Path

import duckdb


def data_dir() -> Path:
    for arg in sys.argv[1:]:
        if not arg.startswith("-") and Path(arg).expanduser().is_dir():
            return Path(arg).expanduser()
    return Path(os.environ.get("DINING_DATA_DIR", "~/stanford-dining-data-exploration")).expanduser()


def out_dir(default: str = "out") -> Path:
    """Where a script may write (figures, CSVs). Never inside the data directory."""
    here = Path(__file__).resolve().parent
    out = Path(os.environ.get("EDA_OUT_DIR", here / default)).expanduser().resolve()
    if data_dir().resolve() in [out, *out.parents]:
        raise SystemExit(f"refusing to write inside the data directory: {out}")
    out.mkdir(parents=True, exist_ok=True)
    return out


# Academic term, same boundaries as pipeline/build_unified.py `academic_quarter`:
# Fall Sep 15-Dec 31, Winter Jan 1-Mar 25, Spring Mar 26-Jun 15, Summer Jun 16-Sep 14.
TERM_SQL = """
create or replace macro term(dt) as (case
  when substr(dt,6,5) >= '09-15' then substr(dt,1,4) || '-4Fall'
  when substr(dt,6,5) <= '03-25' then substr(dt,1,4) || '-1Win'
  when substr(dt,6,5) <= '06-15' then substr(dt,1,4) || '-2Spr'
  else substr(dt,1,4) || '-3Sum' end)
"""


def connect() -> duckdb.DuckDBPyConnection:
    """In-memory DuckDB with read-only views: d = dishes, a = all_source_rows, cov = coverage."""
    u = data_dir() / "data" / "unified"
    con = duckdb.connect(":memory:")
    con.execute(f"create view d as select * from read_parquet('{u / 'dishes.parquet'}')")
    con.execute(f"create view a as select * from read_parquet('{u / 'all_source_rows.parquet'}')")
    con.execute(f"create view cov as select * from read_csv_auto('{u / 'coverage.csv'}')")
    con.execute(TERM_SQL)
    return con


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
