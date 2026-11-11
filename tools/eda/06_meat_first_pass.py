"""Feasibility probe (NOT a finding): share of offerings that contain meat/fish, by month.

Three definitions side by side, each for all halls and for Arrillaga only, with coverage:
  A  pipeline `final_vegetarian = 'no'` over rows whose label is yes or no
  B  same as A, but leaving out always-on rows (is_always_on: station items and staples)
  C  crude name-only tagger (common.name_protein) over the same rows as B
Rows = offerings (one dish listed at one date x hall x meal); not servings, not consumption.
Rows: the default scope (in_default_scope), placeholders left out. A and B are empty until stage 5b
has built the diet labels.

    uv run tools/eda/06_meat_first_pass.py      # writes CSV + PNG to data/build/eda/ (or $EDA_OUT_DIR)
"""
import matplotlib
import pandas as pd

from common import connect, has_diet_labels, name_protein, out_dir, show

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402  (after the backend is chosen)

con = connect()
VEG = "final_vegetarian" if has_diet_labels(con) else "NULL::VARCHAR"
con.execute(f"""
create temp table base as
select date, strftime(date, '%Y-%m') ym, hall, meal, dish_name dish, dish_key, source, {VEG} iv,
       ingredients is not null own_ingredients, is_always_on is_hf
from menu
where not is_placeholder and in_default_scope
""")
show(con, "Always-on rows and their share of the pipeline's not-vegetarian rows", """
select count(distinct dish_key) filter (where is_hf) always_on_names, count(*) filter (where is_hf) always_on_rows, count(*) base_rows,
       count(*) filter (where iv='no' and is_hf) always_on_notveg_rows, count(*) filter (where iv='no') notveg_rows
from base""")
show(con, "Always-on dishes that the pipeline marks not vegetarian", """
select dish_key, count(*) n_rows, min(date) first_seen, max(date) last_seen
from base where iv='no' and is_hf group by 1 order by 2 desc, 1""")

names = con.execute("select distinct dish from base").df()
names["np"] = names.dish.map(name_protein)
names["name_meat"] = ~names.np.isin(["none", "plant_marker"])
con.register("names", names)

sql = """
select ym, {scope} scope,
  count(*) n_rows, count(distinct hall) halls, count(distinct date) dates,
  round(100.0*avg((source='stanfood')::int),1) pct_rows_stanfood,
  round(100.0*avg(own_ingredients::int),1) pct_rows_own_ingredients,
  round(100.0*avg((iv='unknown')::int),1) pct_unknown,
  round(100.0*sum((iv='no')::int)/nullif(sum((iv in ('yes','no'))::int),0),1) A_pipeline,
  round(100.0*sum((iv='no' and not is_hf)::int)/nullif(sum((iv in ('yes','no') and not is_hf)::int),0),1) B_pipeline_no_always_on,
  round(100.0*sum((name_meat and not is_hf)::int)/nullif(sum((not is_hf)::int),0),1) C_name_only_no_always_on,
  round(100.0*avg(is_hf::int),1) pct_rows_always_on
from (select b.*, n.name_meat from base b join names n using (dish)) t
{where} group by all order by 1
"""
allh = con.execute(sql.format(scope="'all halls'", where="")).df()
arr = con.execute(sql.format(scope="'Arrillaga'", where="where hall='Arrillaga'")).df()
res = pd.concat([allh, arr])
out = out_dir()
res.to_csv(out / "meat_first_pass_monthly.csv", index=False)
pd.set_option("display.width", 250); pd.set_option("display.max_rows", 200)
print("\n## Monthly series (percent of offerings)\n", res.to_string(index=False))

# name-only tagger vs the pipeline on rows that carry their OWN ingredient list (closest thing to truth)
show(con, "Name-only tagger vs pipeline label on own-ingredient rows (rows)", """
select b.is_hf always_on, n.name_meat, b.iv, count(*) n_rows
from base b join names n using (dish) where b.own_ingredients and b.iv in ('yes','no') group by all order by 1,2,3""")

# ---- diagnostic figure: small multiples, one y-scale per panel, no dual axes
BLUE, ORANGE, AQUA, INK, MUTED, SURFACE = "#2a78d6", "#eb6834", "#1baf7a", "#0b0b0b", "#52514e", "#fcfcfb"
plt.rcParams.update({"font.size": 8, "axes.edgecolor": "#c9c8c2", "axes.labelcolor": MUTED, "xtick.color": MUTED,
                     "ytick.color": MUTED, "axes.spines.top": False, "axes.spines.right": False,
                     "figure.facecolor": SURFACE, "axes.facecolor": SURFACE, "savefig.facecolor": SURFACE})
fig, axes = plt.subplots(3, 2, figsize=(10, 7.2), sharex=True)
for j, (label, df) in enumerate([("All halls", allh), ("Arrillaga only", arr)]):
    x = pd.to_datetime(df.ym + "-15")
    ax = axes[0, j]
    for col, c, lab in [("A_pipeline", BLUE, "A pipeline not-vegetarian"), ("B_pipeline_no_always_on", ORANGE, "B same, minus always-on rows"),
                        ("C_name_only_no_always_on", AQUA, "C name-only tagger, minus always-on rows")]:
        ax.plot(x, df[col], color=c, lw=1.4, marker="o", ms=2.2, label=lab)
    ax.set_title(f"{label}: % of offerings classed as containing meat/fish", loc="left", color=INK, fontsize=9)
    ax.set_ylim(0, 45); ax.grid(axis="y", color="#e6e5df", lw=0.6)
    if j == 0: ax.legend(frameon=False, fontsize=7, loc="upper left")
    ax = axes[1, j]
    ax.plot(x, df.pct_rows_stanfood, color=BLUE, lw=1.4, label="rows from Stanfood")
    ax.plot(x, df.pct_rows_own_ingredients, color=ORANGE, lw=1.4, label="rows with own ingredient list")
    ax.plot(x, df.pct_rows_always_on, color=AQUA, lw=1.4, label="always-on rows")
    ax.set_title("What the rows are made of (% of rows)", loc="left", color=INK, fontsize=9)
    ax.set_ylim(0, 105); ax.grid(axis="y", color="#e6e5df", lw=0.6)
    if j == 0: ax.legend(frameon=False, fontsize=7, loc="center left")
    ax = axes[2, j]
    ax.bar(x, df.n_rows, width=24, color=BLUE)
    ax.set_title("Coverage: offering rows per month", loc="left", color=INK, fontsize=9)
    ax.grid(axis="y", color="#e6e5df", lw=0.6)
fig.suptitle("Diagnostic only: the 'meat share' depends on the definition and on what the source lists", x=0.01, ha="left", color=INK, fontsize=10)
fig.tight_layout(rect=(0, 0, 1, 0.97))
fig.savefig(out / "meat_first_pass.png", dpi=110)
print(f"\nwrote {out / 'meat_first_pass_monthly.csv'} and {out / 'meat_first_pass.png'}")
