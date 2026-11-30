"""Helpers shared by the follow-up experiments (README.md in this folder lists the scripts).

What is here, in the order a script uses it:

    OUT, CHART_DATA       the only folders these scripts write to
    FAMILIES, families    which protein families a dish NAME mentions (this folder's own word list)
    PLANT_PROTEIN         plant-protein words in a dish name
    lunch_dinner_rows     lunch and dinner rows in the default scope, Thanksgiving week 2026 left out
    classified_rows       the same rows with the dish role and the protein families added
    service_table         lunch and dinner entrees, with "standing" entrees marked per term
    term_label, term_order
                          "2024 Fall" -> "Fall 2024", and the order of the terms
    tag_text              the published tags of a row as text ('gluten_free;vegan'), for printing

Scripts import them as `from experiments.followup.common import ...`.

Ported from the shared parts of analysis/followup/protein.py and analysis/followup/trends.py
(old table), which the other old scripts imported from each other. Here they are in one file,
so the scripts can run in any order: each computes the classification it needs.
"""
from experiments.shared import DEFAULT_SCOPE, connect, extra_input, is_true, menu, out_dir  # noqa: F401  (re-exported)

import re

import pandas as pd

from experiments.diet.common import BREAK, add_roles

# Every file this folder writes goes below data/build/experiments/followup/.
OUT = out_dir("followup")
CHART_DATA = out_dir("followup", "chart_data")

# ---------------------------------------------------------------------------------------------
# Protein families named in a dish NAME
# ---------------------------------------------------------------------------------------------
# This is the follow-up's own word list, kept unchanged because every number in trends.py,
# protein_rotating.py, overlap.py, halal.py and hardcoded.py depends on it. The old script built
# it from the old pipeline's meat and seafood lexicon, regrouped into six families. It is not
# experiments.dishes.common.proteins(): that list has other groups (fish and shellfish apart, no
# lamb_other, eggs and plant proteins), and validate_names.py measures this list, not that one.

# Plant stand-ins, checked first: names with one of these contain a meat word but are vegetarian
# ("Chick'n Tinga", 'Plant-Forward "Beef" Ropa Vieja', "Mushroom Bourguignon").
PLANT_ANALOG = re.compile(
    r"\"[a-z ]+\"|\b(mushroom|hongos|portobello|king oyster|edamame|beet poke|lentil|mushroom bolognese|vegan|"
    r"vegetarian|veggie|plant[- ]?(based|forward|powered)|impossible|beyond|meatless|tofu|tempeh|seitan|jackfruit|"
    r"soy chorizo|soyrizo|mushroom bacon|chick'?n|\"chicken\"|\"beef\"|\"pork\"|no[- ]chicken|faux)\b")

# (family, pattern on the lower-case name). A dish can belong to several families.
FAMILIES = [
    ("chicken", r"\bchicken\b|\bhen\b|\bpollo\b|\btinga\b(?!.*(jackfruit|tofu))|\bwings?\b|\btenders\b|\bnuggets?\b"),
    ("turkey", r"\bturkey\b"),
    ("beef", r"\bbeef\b|\bsteak\b|\bbrisket\b|\btri[- ]?tip\b|\bshort ribs?\b|\bsirloin\b|\bribeye\b|\bflank\b|"
             r"\bcarne asada\b|\bbarbacoa\b|\bbirria\b|"
             r"(?<!lentil )(?<!veggie )(?<!mushroom )(?<!turkey )(?<!chicken )(?<!vegan )\bmeatballs?\b|"
             r"\bbolognese\b|(?<!pork )(?<!tofu )\bbulgogi\b|\blomo saltado\b|\boxtail\b|\bropa vieja\b|\bgy[uū]don\b|"
             r"\bcheesesteak\b|\bloco moco\b|\bfrench dip\b|\bmeat lover|\bmeat lasagna\b|\bmeatloaf\b|\bpastrami\b|"
             r"\bcorned\b|\bbourguignon\b|\bpot roast\b|\bcheeseburger\b|\bhamburger\b|"
             r"(?<!veggie )(?<!black bean )(?<!salmon )(?<!turkey )(?<!chicken )(?<!tofu )(?<!impossible )(?<!beyond )"
             r"\bburgers?\b(?! bar)"),
    ("pork", r"\bpork\b|\bham\b|\bbacon\b|\bcarnitas\b|\bchorizo\b|\bpancetta\b|\bprosciutto\b|\bpepperoni\b|\bsalami\b|"
             r"\bchar siu\b|\bkalua\b|\bkahlua\b|\btonkatsu\b|\bal pastor\b|"
             r"(?<!turkey )(?<!chicken )(?<!vegan )(?<!veggie )\bsausage\b(?!.*chicken)|\bbratwurst\b|\bkielbasa\b|"
             r"\bandouille\b|\bhawaiian pizza\b|\bcorn dogs?\b|\bribs\b|\bbanh mi\b(?!.*(tofu|chicken|vegan))"),
    ("lamb_other", r"\blamb\b|\bgoat\b(?! cheese)|\bmutton\b|\bveal\b|\bduck\b|\bbison\b"),
    ("seafood", r"\bfish\b|\bsalmon\b|\btuna\b|\bcod\b|\bpollock\b|\btilapia\b|\bhalibut\b|\bmahi\b|\bcatfish\b|\btrout\b|"
                r"\bswai\b|\bbasa\b|\bsnapper\b|\bseabass\b|\bsea bass\b|\bshrimp\b|\bprawns?\b|\bcrab\b|\blobster\b|"
                r"\bclams?\b|\bmussels?\b|\bscallops?\b|\bcalamari\b|\bsquid\b|\bpoke\b|\bseafood\b|\bceviche\b|"
                r"\banchov|\bvongole\b|\bcioppino\b|\bboil\b|\bcalifornia roll"),
]
FAMILY_NAMES = [family for family, _pattern in FAMILIES]
_FAMILY_PATTERNS = [(family, re.compile(pattern)) for family, pattern in FAMILIES]

# Plant proteins named in a dish name (tofu, tempeh, analogues, legumes). Groups are
# non-capturing so that pandas' str.contains does not warn.
PLANT_PROTEIN = (r"\b(?:tofu|tempeh|seitan|impossible|beyond|"
                 r"plant[- ]?based (?:beef|chicken|meat|burger|sausage|chorizo)|chick'?n|jackfruit|soyrizo|soy chorizo|"
                 r"edamame|lentils?|chickpeas?|garbanzo|black beans?|falafel)\b")


def families(name: str) -> list[str]:
    """The protein families a dish name mentions, e.g. ['chicken', 'pork'] for "Chicken & Sausage
    Gumbo"; [] for a name with no meat or seafood word, or a plant stand-in."""
    text = name.lower()
    # Buns, gravies, sauces and "steak-cut fries" name a meat without being one.
    if re.search(r"\bbuns?$|\bgravy\b|\bsauce$|steak[- ]cut|birria[- ]spiced|\bspiced (pinto|black) beans\b", text):
        return []
    # "Chicken sausage" is chicken, "short rib" is beef, "mushroom al pastor" is not pork.
    text = re.sub(r"\b(chicken|turkey)( apple)? (sausage|bacon)\b", r"\1", text)
    text = re.sub(r"\bshort ribs?\b", "beef", text)
    text = re.sub(r"\b(chicken|mushroom|jackfruit|cauliflower) (al pastor|birria|bulgogi)\b|"
                  r"\b(al pastor|birria|bulgogi) (chicken|mushroom|jackfruit|cauliflower)\b", r"\1\4", text)
    if PLANT_ANALOG.search(text) and not re.search(r"\bwith (chicken|beef|pork|bacon|shrimp)\b", text):
        return []
    return [family for family, pattern in _FAMILY_PATTERNS if pattern.search(text)]


# ---------------------------------------------------------------------------------------------
# The rows most scripts read
# ---------------------------------------------------------------------------------------------
def lunch_dinner_rows() -> pd.DataFrame:
    """Lunch and dinner rows of the v1 `menu` view in the default scope (shared.DEFAULT_SCOPE: the
    schedule does not rule the service out, more than 3 dishes, no placeholder names), without
    Thanksgiving week 2026 (experiments.diet.common.BREAK: few halls were open).

    The old scripts' filter was service_validity in ('ok', 'unknown_no_hours_for_period'), not a
    placeholder, not a forecast. Breakfast is left out here, so the weekend breakfasts the v1
    scope keeps do not matter.

    `date` is turned into 'YYYY-MM-DD' text, so that it compares with text dates as in the old
    scripts; `dt` keeps the Timestamp. `svc` names the service (date|hall|meal).
    """
    first, last = BREAK
    rows = menu(f"{DEFAULT_SCOPE} AND meal <> 'Breakfast' AND date NOT BETWEEN DATE '{first}' AND DATE '{last}'")
    rows["date"] = rows["dt"].dt.strftime("%Y-%m-%d")
    rows["svc"] = rows["date"] + "|" + rows["hall"] + "|" + rows["meal"]
    return rows


def classified_rows() -> pd.DataFrame:
    """lunch_dinner_rows() with what the old protein.py added:

      role        the diet experiment's dish role (experiments.diet.common.role_of: entree, side, ...)
      fams        the protein families of the name (families())
      meat_name   the name mentions at least one family (meat or seafood)
      plant_prot  the name mentions a plant protein (PLANT_PROTEIN)
    """
    rows = add_roles(lunch_dinner_rows())
    family_of_key = {key: families(key) for key in rows["dish_key"].unique()}
    rows["fams"] = rows["dish_key"].map(family_of_key)
    rows["meat_name"] = rows["fams"].map(bool)
    rows["plant_prot"] = rows["dish_key"].str.contains(PLANT_PROTEIN, regex=True)
    return rows


# A standing entree is one listed at this share or more of a hall and meal's services in the term
# (Pasta Marinara, Grilled Chicken). It is the follow-up's own rule, kept because the "rotating"
# numbers depend on it. It differs from experiments.diet.common.mark_standing (same 30%, but over
# the whole period passed in, not per term) and from v1's is_always_on (50% of at least 20 services).
STANDING_SHARE = 0.30


def service_table(rows: pd.DataFrame) -> pd.DataFrame:
    """The entree rows of classified_rows(), with:

      standing_share, standing   share of the hall, meal and term's services that list the
                                 dish; standing if at least STANDING_SHARE
      <family>                   one True/False column per protein family (chicken, ..., seafood)
      veg                        the name has no meat or seafood word
      plant_protein              the name has a plant-protein word
    """
    entrees = rows[rows["role"] == "entree"].copy()
    services = entrees.groupby(["hall", "meal", "term"])["date"].nunique().rename("n_services").reset_index()
    listed = entrees.groupby(["hall", "meal", "term", "dish_key"])["date"].nunique().rename("n_listed").reset_index()
    listed = listed.merge(services, on=["hall", "meal", "term"])
    listed["standing_share"] = listed["n_listed"] / listed["n_services"]
    entrees = entrees.merge(listed[["hall", "meal", "term", "dish_key", "standing_share"]],
                            on=["hall", "meal", "term", "dish_key"], how="left")
    entrees["standing"] = entrees["standing_share"] >= STANDING_SHARE
    for family in FAMILY_NAMES:
        entrees[family] = entrees["fams"].map(lambda found, family=family: family in found)
    entrees["veg"] = ~entrees["meat_name"]
    entrees["plant_protein"] = entrees["plant_prot"]
    return entrees


# ---------------------------------------------------------------------------------------------
# Terms and labels
# ---------------------------------------------------------------------------------------------
# The old scripts made their own terms from the month (Fall = Sep-Dec, Winter = Jan-Mar,
# Spring = Apr-Jun, Summer = Jul-Aug). These use v1's `term` (Winter from Jan 1, Spring from
# Mar 26, Summer from Jun 16, Fall from Sep 15), so a term's first and last weeks can differ.
def term_label(term: str) -> str:
    """'2024 Fall' -> 'Fall 2024', the form the old scripts printed."""
    year, season = term.split(" ")
    return f"{season} {year}"


def term_order(rows: pd.DataFrame) -> list[str]:
    """The terms present in `rows`, in calendar order (by v1's term_start)."""
    starts = rows.groupby("term")["term_start"].min()
    return list(starts.sort_values().index)


def tag_text(rows: pd.DataFrame) -> pd.Series:
    """The published diet tags of each row as text, e.g. 'gluten_free;halal;vegan' ('' = none).

    It stands in for the old `diet_flags` column in printouts. A missing tag counts as not tagged
    (shared.is_true). v1's is_vegetarian is also true for a vegan dish; 'vegetarian' is written
    only when the dish is not tagged vegan, as the old flags were.
    """
    vegan = is_true(rows["is_vegan"])
    parts = pd.DataFrame({
        "gluten_free": is_true(rows["is_gluten_free"]),
        "halal": is_true(rows["is_halal"]),
        "vegan": vegan,
        "vegetarian": is_true(rows["is_vegetarian"]) & ~vegan,
    })
    return parts.apply(lambda flags: ";".join(name for name, on in flags.items() if on), axis=1)
