"""Two plain diagnostic figures for the EDA report (the third, meat_first_pass.png, comes from
06_meat_first_pass.py). Diagnostics of the data, not design proposals.

  completeness_over_time.png   what changes underneath any trend line: source mix, tag presence, menu length
  menu_cycle_lag.png           similarity of a hall's menu to itself N days later (cycle length by era)

    uv run tools/eda/12_figures.py      # writes to data/build/eda/, or EDA_OUT_DIR=<folder> uv run tools/eda/12_figures.py
"""
import matplotlib

matplotlib.use("Agg")
import matplotlib.dates as mdates  # noqa: E402  (after the backend is chosen)
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402

from common import connect, has_diet_labels, out_dir  # noqa: E402

BLUE, ORANGE, AQUA, INK, MUTED, SURFACE, GRID = "#2a78d6", "#eb6834", "#1baf7a", "#0b0b0b", "#52514e", "#fcfcfb", "#e6e5df"
plt.rcParams.update({"font.size": 8, "axes.edgecolor": "#c9c8c2", "axes.labelcolor": MUTED, "xtick.color": MUTED, "ytick.color": MUTED,
                     "axes.spines.top": False, "axes.spines.right": False, "figure.facecolor": SURFACE, "axes.facecolor": SURFACE,
                     "savefig.facecolor": SURFACE, "legend.frameon": False, "legend.fontsize": 7})
con = connect()
VEG = "final_vegetarian" if has_diet_labels(con) else "NULL::VARCHAR"
out = out_dir()

# ---------------------------------------------------------------- figure 1
# A Stanfood row has diet_tag_coverage 'none' exactly when its foodId was first seen on or after
# 2025-01-25 (defect stanfood_tag_cliff): those foodIds carry no diet tags.
m = con.execute(f"""
select strftime(date, '%Y-%m') ym, count(*) n_rows,
  100*avg((source='stanfood')::int) stanfood, 100*avg((ingredients is not null)::int) own_ingredients,
  100*avg(coalesce(is_vegetarian,false)::int) veg_tag_true, 100*avg(({VEG}='yes')::int) veg_label_yes,
  100*avg(({VEG}='unknown')::int) veg_label_unknown,
  100*avg((diet_tag_coverage='none')::int) filter (where source='stanfood') stanfood_post_cliff
from menu group by 1 order by 1""").df()
s = con.execute("""
select strftime(date, '%Y-%m') ym, avg(n_offerings) all_halls, avg(n_offerings) filter (where hall='Arrillaga') arrillaga
from services where meal in ('Lunch','Dinner') and hall <> 'EVGR' group by 1 order by 1""").df()
x = pd.to_datetime(m.ym + "-15"); xs = pd.to_datetime(s.ym + "-15")
fig, ax = plt.subplots(2, 2, figsize=(10, 5.6), sharex=True)
a = ax[0, 0]
a.plot(x, m.stanfood, color=BLUE, lw=1.4, label="rows from Stanfood")
a.plot(x, m.own_ingredients, color=ORANGE, lw=1.4, label="rows with their own ingredient list")
a.set_title("Source mix (% of rows per month)", loc="left", color=INK, fontsize=9); a.set_ylim(0, 105); a.legend(loc="center left")
a = ax[0, 1]
a.plot(x, m.veg_tag_true, color=BLUE, lw=1.4, label="published vegetarian tag is True")
a.plot(x, m.veg_label_yes, color=ORANGE, lw=1.4, label="pipeline: final_vegetarian yes")
a.plot(x, m.veg_label_unknown, color=AQUA, lw=1.4, label="pipeline: final_vegetarian unknown")
a.set_title("Same rows, three 'vegetarian' measures (% of rows)", loc="left", color=INK, fontsize=9); a.set_ylim(0, 105); a.legend(loc="center left")
a = ax[1, 0]
a.plot(x, m.stanfood_post_cliff, color=BLUE, lw=1.4)
a.set_title("Stanfood rows whose foodId was first seen on/after 2025-01-25\n(these carry no diet tags) (% of Stanfood rows)", loc="left", color=INK, fontsize=9); a.set_ylim(0, 105)
a = ax[1, 1]
a.plot(xs, s.all_halls, color=BLUE, lw=1.4, label="all halls except EVGR")
a.plot(xs, s.arrillaga, color=ORANGE, lw=1.4, label="Arrillaga")
a.set_title("Dishes listed per Lunch/Dinner service (mean)", loc="left", color=INK, fontsize=9); a.set_ylim(0, 24); a.legend(loc="upper left")
eras = [d for (d,) in con.execute("select strftime(start, '%Y-%m-%d') from ref_listing_eras where start is not null order by 1").fetchall()]
for a in ax.ravel():
    a.grid(axis="y", color=GRID, lw=0.6)
    a.xaxis.set_major_locator(mdates.YearLocator()); a.xaxis.set_major_formatter(mdates.DateFormatter("%Y"))
    for d0 in eras:
        a.axvline(pd.Timestamp(d0), color="#b9b8b1", lw=0.7, ls=(0, (2, 2)))
fig.suptitle("Diagnostic: what changes underneath a trend line (dashed = dates the listing convention changed)", x=0.01, ha="left", color=INK, fontsize=10)
fig.tight_layout(rect=(0, 0, 1, 0.96)); fig.savefig(out / "completeness_over_time.png", dpi=110); plt.close(fig)

# ---------------------------------------------------------------- figure 2
df = con.execute("""select date, hall, list(distinct dish_key) ks from menu where meal in ('Lunch','Dinner') and not is_placeholder
  and in_default_scope and not is_always_on group by all""").df()
df["date"] = pd.to_datetime(df.date); df["ks"] = df.ks.map(set)
windows = [("Arrillaga, 2022-09-15 to 2024-06-15", "Arrillaga", "2022-09-15", "2024-06-15", BLUE),
           ("Wilbur, 2024-09-20 to 2025-06-10", "Wilbur", "2024-09-20", "2025-06-10", ORANGE),
           ("Wilbur, 2025-09-20 to 2026-06-10", "Wilbur", "2025-09-20", "2026-06-10", AQUA)]
lags = list(range(1, 78))
fig, axes = plt.subplots(3, 1, figsize=(8, 5.4), sharex=True, sharey=True)
for a, (label, hall, lo, hi, color) in zip(axes, windows):
    g = df[(df.hall == hall) & (df.date >= lo) & (df.date <= hi)].set_index("date").ks
    ys = []
    for lag in lags:
        js = [len(v & g[t + pd.Timedelta(days=lag)]) / len(v | g[t + pd.Timedelta(days=lag)]) for t, v in g.items() if t + pd.Timedelta(days=lag) in g.index]
        ys.append(np.mean(js) if js else np.nan)
    a.plot(lags, ys, color=color, lw=1.4)
    peak = lags[int(np.nanargmax(ys))]
    a.annotate(f"peak at {peak} days ({np.nanmax(ys):.2f})", (peak, np.nanmax(ys)), xytext=(4, -2), textcoords="offset points", color=INK, fontsize=7.5)
    a.set_title(label, loc="left", color=INK, fontsize=9); a.grid(axis="y", color=GRID, lw=0.6); a.set_xticks(range(0, 78, 7)); a.set_ylim(0, 0.9)
axes[-1].set_xlabel("lag in days"); axes[1].set_ylabel("mean Jaccard similarity of a hall-day's Lunch+Dinner dish names")
fig.suptitle("Diagnostic: a hall's menu compared with itself N days later (always-on rows excluded)", x=0.01, ha="left", color=INK, fontsize=10)
fig.tight_layout(rect=(0, 0, 1, 0.96)); fig.savefig(out / "menu_cycle_lag.png", dpi=110); plt.close(fig)
print(f"wrote {out / 'completeness_over_time.png'} and {out / 'menu_cycle_lag.png'}")
