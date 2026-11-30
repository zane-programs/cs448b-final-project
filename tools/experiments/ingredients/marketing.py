"""Sourcing and marketing words inside ingredient strings ("ABF", "grass-fed", "halal" ...), and brand names.

Regexes run over the raw, lower-cased ingredient string of each recipe version. Counts are
distinct dishes per era, plus Arrillaga-only counts, because entree.today (2022-24) covers
Arrillaga only and the like-for-like comparison is by hall. Then: for dishes served in both
eras, does the claim survive? The share of in-scope Arrillaga rows carrying each claim, by
half-year. And the brand names that appear in ingredient strings.

    uv run tools/experiments/ingredients/build_tables.py   # first
    uv run tools/experiments/ingredients/marketing.py

Writes data/build/experiments/ingredients/chart_data/sourcing_claims.csv, and
sourcing_claim_examples.csv, claims_by_period_arrillaga.csv and brands.csv in
data/build/experiments/ingredients/.

Ported from analysis/ingredients/marketing.py (old table). The claim and brand word lists are the
script's own and are kept as they were (the result is a count of them). Changes:
- "Served" is a row in the default scope (`in_default_scope`), not service_validity == 'ok'.
- scrape2025 has no maleeka week (not in v1) and no kevintran forecast rows.
- The old US Foods check read the collector's item_id_kind ('usfoods_product'), which v1 does
  not have; it now looks for recipe codes that start with "USF".
"""
import re

import pandas as pd

from experiments.shared import DEFAULT_SCOPE
from experiments.ingredients.common import CHART_DATA, ERAS, OUT, connect, load_versions, menu, show_all

show_all()
versions = load_versions()
versions = versions[~versions.placeholder].copy()
versions["lower"] = versions.ingredients.str.lower()
versions["at_arrillaga"] = versions.halls.str.contains("Arrillaga")

CLAIMS = [
    ("halal", r"\bhalal\b(?<!non-halal)(?<!not halal)"),
    ("non-halal / not halal", r"non-?\s?halal|not halal"),
    ("ABF / antibiotic-free", r"\babf\b|antibiotic"),
    ("grass-fed", r"grass[- ]?fed"),
    ("cage-free", r"cage[- ]?free"),
    ("humanely raised", r"humane"),
    ("organic", r"\borganic\b"),
    ("wild-caught", r"wild[- ]caught|wild alaskan|wild salmon|wild pollock"),
    ("sustainable / MSC", r"sustainab|\bmsc\b|responsibly"),
    ("non-GMO", r"non[- ]?gmo"),
    ("local / farm names", r"\blocal\b|locally|\bfarms?\b(?! burger)"),
    ("free-range / pasture", r"free[- ]range|pasture"),
    ("kosher (excl. kosher salt)", r"\bkosher\b(?! salt)"),
    ("fair trade", r"fair[- ]?trade"),
]
CLAIM_PATTERNS = [(claim, re.compile(pattern)) for claim, pattern in CLAIMS]

# ---- claims by era ---------------------------------------------------------------------------------
rows, examples = [], []
for claim, pattern in CLAIM_PATTERNS:
    has_claim = versions.lower.str.contains(pattern)
    for era in ERAS:
        in_era = versions.era == era
        era_versions, matched = versions[in_era], versions[in_era & has_claim]
        rows.append(dict(claim=claim, era=era, scope="all halls", n_dishes=matched.dish_key.nunique(),
                         denom_dishes=era_versions.dish_key.nunique(), scope_rows=int(matched.n_scope_rows.sum()),
                         denom_scope_rows=int(era_versions.n_scope_rows.sum())))
        if era != "scrape2025":
            at_arrillaga = in_era & versions.at_arrillaga
            rows.append(dict(claim=claim, era=era, scope="Arrillaga",
                             n_dishes=versions[at_arrillaga & has_claim].dish_key.nunique(),
                             denom_dishes=versions[at_arrillaga].dish_key.nunique(),
                             scope_rows=None, denom_scope_rows=None))
        most_served = matched.sort_values("n_scope_rows", ascending=False).drop_duplicates("dish_key").head(8)
        for version in most_served.itertuples():
            found = pattern.search(version.lower)
            examples.append(dict(claim=claim, era=era, dish=version.dish_name, scope_rows=version.n_scope_rows,
                                 context=version.lower[max(0, found.start() - 40): found.end() + 40]))
claims = pd.DataFrame(rows)
claims["share_dishes"] = claims.n_dishes / claims.denom_dishes
claims.to_csv(CHART_DATA / "sourcing_claims.csv", index=False, float_format="%.4f")
pd.DataFrame(examples).to_csv(OUT / "sourcing_claim_examples.csv", index=False)
print("## Distinct dishes whose ingredient string carries the claim")
print(claims.pivot_table(index="claim", columns=["scope", "era"], values="n_dishes").to_string())

# ---- the same dish in both eras: does the claim survive? -------------------------------------------
print("\n## Claim persistence for dishes listed both in entree (2022-24) and official26 (2026)")
shared = set(versions[versions.era == "entree"].dish_key) & set(versions[versions.era == "official26"].dish_key)
print("dishes in both eras:", len(shared))
for claim, pattern in CLAIM_PATTERNS:
    in_shared = versions.dish_key.isin(shared) & versions.lower.str.contains(pattern)
    before = versions[(versions.era == "entree") & in_shared].dish_key.unique()
    if len(before) == 0:
        continue
    after = versions[(versions.era == "official26") & in_shared & versions.dish_key.isin(before)].dish_key.unique()
    print(f"{claim:28s} entree dishes with the claim {len(before):3d} -> still claimed in 2026: {len(after):3d}"
          f"  lost, e.g. {sorted(set(before) - set(after))[:6]}")

# ---- Arrillaga by half-year: share of in-scope rows whose string carries the claim -----------------
# entree.today (2022-24) and the official site in fall 2026 are the only sources with
# ingredients at Arrillaga over a long run, so the comparison stays at one hall.
rows = menu(f"{DEFAULT_SCOPE} AND ingredients IS NOT NULL AND hall = 'Arrillaga' "
            "AND source IN ('entree_today', 'neilmin', 'collector')",
            "date, hall, dish_key, source, lower(ingredients) AS lower")
rows["period"] = rows.dt.dt.year.astype(str) + "-H" + (rows.dt.dt.month > 6).map({False: "1", True: "2"})
rows.loc[rows.source != "entree_today", "period"] = "2026-fall (official)"
first_seven = [claim for claim, _ in CLAIMS[:7]]
for claim, pattern in CLAIM_PATTERNS[:7]:
    rows[claim] = rows.lower.str.contains(pattern)
by_period = rows.groupby("period")[first_seven].mean().round(4)
by_period["rows"] = rows.groupby("period").size()
print("\n## Arrillaga, share of in-scope rows whose ingredients carry the claim")
print(by_period.to_string())
by_period.to_csv(OUT / "claims_by_period_arrillaga.csv")

# ---- brands ---------------------------------------------------------------------------------------
BRANDS = ["beyond", "impossible", "gardein", "just egg", "daiya", "tofurky", "morningstar", "field roast",
          "sweet earth", "kikkoman", "tabasco", "cholula", "frank's", "franks", "heinz", "best foods", "hellmann",
          "barilla", "oreo", "nutella", "ghirardelli", "callebaut", "tillamook", "clover", "straus", "oatly",
          "califia", "silk", "earth balance", "miyoko", "violife", "follow your heart", "vegenaise",
          "better than bouillon", "minor's", "minors", "knorr", "lawry", "tajin", "valentina", "mae ploy",
          "lee kum kee", "kewpie", "maggi", "mccormick", "sabra", "kerrygold", "dave's killer", "la brea", "acme",
          "udi's", "schar", "canyon bakehouse", "bob's red mill", "quaker", "chobani", "fage", "annie's", "amy's",
          "kite hill", "ripple", "mission", "guerrero", "sysco", "us foods", "chef's line", "monarch", "glenview",
          "patuxent", "harbor banks", "hilltop hearth", "molly's kitchen", "cattleman", "stock yards", "devonshire",
          "cross valley", "roseli", "rykoff", "huy fong", "sriracha", "nature's own", "pepperidge", "kellogg",
          "general mills", "cheerios", "frosted flakes", "rice krispies", "jell-o", "kraft", "philadelphia",
          "boar's head", "hormel", "tyson", "foster farms", "mary's", "niman", "diestel", "pitman", "vital farms",
          "eggology", "papetti", "michael foods", "cpk", "tony's", "rao's", "nueske", "aidells", "applegate",
          "hebrew national", "nathan's", "ben & jerry", "haagen", "dreyer", "three twins", "humphry slocombe",
          "clif", "kind bar", "larabar", "justin's", "skippy", "jif", "smucker", "bonne maman", "aunt jemima",
          "pearl milling", "log cabin", "mrs. butterworth", "newman", "hidden valley", "ken's", "marzetti",
          "lea & perrins", "sweet baby ray", "stubb", "a.1", "a1 sauce", "grey poupon", "maille", "tapatio",
          "el yucateco", "goya", "la costena", "herdez", "old el paso", "mezzetta", "de cecco", "bertolli",
          "nature valley", "kashi", "bob's", "simple mills", "siete", "late july", "tostitos", "fritos",
          "lay's", "doritos", "takis", "cheetos", "goldfish", "ritz", "triscuit", "wheat thins", "oscar mayer"]
brand_rows = []
for brand in BRANDS:
    pattern = re.compile(r"(?<![a-z])" + re.escape(brand) + r"(?![a-z])")
    for era in ERAS:
        era_versions = versions[versions.era == era]
        matched = era_versions[era_versions.lower.str.contains(pattern)]
        if len(matched):
            top = matched.sort_values("n_scope_rows", ascending=False).iloc[0]
            found = pattern.search(top.lower)
            brand_rows.append(dict(brand=brand, era=era, n_dishes=matched.dish_key.nunique(),
                                   scope_rows=int(matched.n_scope_rows.sum()), example=top.dish_name,
                                   context=top.lower[max(0, found.start() - 30): found.end() + 40]))
brands = pd.DataFrame(brand_rows).sort_values("n_dishes", ascending=False)
brands.to_csv(OUT / "brands.csv", index=False)
print("\n## Brands")
print(brands.to_string(index=False))

# ---- US Foods product codes ------------------------------------------------------------------------
con = connect()
con.execute("SET enable_progress_bar = false")
print("\n## Rows whose recipe code looks like a US Foods product code (starts with USF)")
print(con.execute("""
    SELECT dish_name, recipe_code, string_agg(DISTINCT hall, ';') AS halls, min(date) AS first_date,
           max(date) AS last_date, count(*) FILTER (WHERE in_default_scope) AS scope_rows
    FROM menu WHERE recipe_code ILIKE 'USF%' GROUP BY dish_name, recipe_code ORDER BY first_date
""").df().to_string(index=False))
