"""Step 3: figures for the README and the report.

Input:  results/, data/processed/village_panel.csv, data/raw/ (village map)
Output: figures/
"""
import json
import numpy as np, pandas as pd
import matplotlib; matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib import font_manager as fm
from matplotlib.colors import LinearSegmentedColormap, BoundaryNorm
from common import PROC, RES, FIG, load_village_map

FONT = "Inter" if any(f.name == "Inter" for f in fm.fontManager.ttflist) else "DejaVu Sans"
BG = "#FFFFFF"
INK, INK2, GRID, ORANGE, BLUE, GREY = "#1B232C", "#5B6470", "#DCD9D3", "#C0702A", "#2B6297", "#B4B2AF"
plt.rcParams.update({"font.family": FONT, "font.size": 11, "text.color": INK, "axes.labelcolor": INK2, "xtick.color": INK2,
                     "ytick.color": INK2, "axes.edgecolor": GRID, "axes.linewidth": 1, "savefig.facecolor": BG,
                     "xtick.major.size": 0, "ytick.major.size": 0, "axes.titleweight": "semibold", "axes.titlesize": 12})
S = json.load(open(RES / "summary.json")); GAP = S["gap_log"]

def clean(ax, grid="y"):
    for s in ["top", "right", "left"]: ax.spines[s].set_visible(False)
    ax.grid(axis=grid, color=GRID, lw=1); ax.set_axisbelow(True)

def save(fig, name): fig.savefig(FIG / name, dpi=220, bbox_inches="tight", pad_inches=0.05); plt.close(fig)

# 1 validation scatter -------------------------------------------------------------
v = pd.read_csv(RES / "station_validation.csv")
fig, ax = plt.subplots(figsize=(5.6, 4.3))
lim = (0, 19)
ax.plot(lim, lim, color=INK2, lw=1.5, ls=(0, (6, 4)), zorder=1)
ax.text(17.9, 18.4, "perfect match", color=INK2, fontsize=9, ha="right")
ax.scatter(v.obs_drop, v.sat_drop, s=34, color=BLUE, edgecolor=BG, lw=1.2, zorder=3, label="Raw satellite")
ax.scatter(v.obs_drop, v.cor_drop, s=34, color=ORANGE, edgecolor=BG, lw=1.2, zorder=3, label="Corrected satellite")
ax.set(xlim=lim, ylim=lim, xlabel="Station-measured drop, µg/m³", ylabel="Satellite drop at the station, µg/m³")
ax.set_aspect("equal"); clean(ax, "both"); ax.spines["left"].set_visible(True)
ax.legend(frameon=False, loc="upper left", fontsize=10, handletextpad=0.3)
save(fig, "fig_validation.png")

# 2 map of the corrected drop -------------------------------------------------------
g = load_village_map().merge(pd.read_csv(PROC / "village_panel.csv")[["V_ID", "county", "drop_cor"]], on="V_ID")
ramp = LinearSegmentedColormap.from_list("o", ["#F6E7D3", "#E9B47A", "#C0702A", "#7A3E0C", "#3B1D06"])
bounds = [0, 8, 10, 12, 14, 16, 20]
norm = BoundaryNorm(bounds, ramp.N)
fig, ax = plt.subplots(figsize=(3.4, 5.0))
g.plot(column="drop_cor", cmap=ramp, norm=norm, ax=ax, lw=0, edgecolor="none")
g.dissolve("county").boundary.plot(ax=ax, color=BG, lw=0.5)
ax.set_axis_off(); ax.set_xlim(145000, 360000); ax.set_ylim(2415000, 2800000)
cax = fig.add_axes([0.08, 0.80, 0.30, 0.022])
cb = fig.colorbar(plt.cm.ScalarMappable(norm=norm, cmap=ramp), cax=cax, orientation="horizontal", ticks=bounds)
cb.outline.set_visible(False); cb.ax.tick_params(labelsize=8.5, colors=INK2, length=0)
cax.set_title("Drop in PM2.5, µg/m³\n2013–15 to 2022–24", fontsize=9, color=INK2, loc="left", fontweight="normal")
save(fig, "fig_map_drop.png")

# 3 quintiles: unconditional vs conditional -----------------------------------------
q = pd.read_csv(RES / "quintiles.csv")
qc = pd.read_csv(RES / "quintile_conditional.csv").head(4)
labels = ["Poorest\nfifth", "2nd", "3rd", "4th", "Richest\nfifth"]
fig, ax = plt.subplots(figsize=(5.0, 3.6))
x = np.arange(5)
ax.bar(x, q["drop"], width=0.5, color=[ORANGE] + [GREY] * 3 + [BLUE])
for i, (dv, b) in enumerate(zip(q["drop"], q["base"])):
    ax.text(i, dv + 0.25, f"{dv:.1f}", ha="center", fontsize=10.5, fontweight="semibold")
ax.set_xticks(x, labels, fontsize=9.5); ax.set_ylim(0, 15.5); ax.set_ylabel("Average drop, µg/m³")
clean(ax)
save(fig, "fig_quintile_raw.png")

fig, ax = plt.subplots(figsize=(6.6, 4.4))
est = np.r_[0, qc.Estimate.values]; lo = np.r_[0, qc["2.5%"].values]; hi = np.r_[0, qc["97.5%"].values]
ax.axhline(0, color=INK2, lw=1.5, ls=(0, (6, 4)), zorder=1)
for i in range(5):
    c = ORANGE if i == 0 else (BLUE if i == 4 else GREY)
    if i: ax.plot([i, i], [lo[i], hi[i]], color=c, lw=2, solid_capstyle="round")
    ax.scatter(i, est[i], s=70, color=c, edgecolor=BG, lw=1.5, zorder=3)
    ax.text(i + 0.13, est[i] + 0.035, "ref." if i == 0 else f"{est[i]:+.2f}".replace("-", "−").replace("+0.00", "0.00").replace("−0.00", "0.00"),
            va="bottom", fontsize=12, fontweight="semibold" if i in (0, 4) else "normal",
            bbox=dict(facecolor=BG, edgecolor="none", pad=1.5))
ax.set_xticks(x, labels, fontsize=11); ax.set_xlim(-0.4, 4.6); ax.set_ylim(-0.35, 0.55)
ax.set_ylabel("Extra drop vs poorest fifth, µg/m³"); clean(ax)
save(fig, "fig_quintile_cond.png")

# 4 what matters: P90 vs P10 contrasts ---------------------------------------------
c = pd.read_csv(RES / "main_coefficients.csv"); c = c[c.model == "m1"].set_index("Coefficient")
d = pd.read_csv(PROC / "village_panel.csv").dropna(subset=["inc_med", "share65"])
w = d["pop"]
def wq(x, qq):
    o = np.argsort(x.values); cw = np.cumsum(w.values[o]) / w.sum(); return x.values[o][np.searchsorted(cw, qq)]
spread = {"base": wq(d.cor_base, .9) - wq(d.cor_base, .1), "lndens": wq(np.log(d.density), .9) - wq(np.log(d.density), .1),
          "pct65": wq(100 * d.share65, .9) - wq(100 * d.share65, .1), "lninc": GAP}
names = {"base": "Starting PM2.5 (dirtier)", "lndens": "Population density (denser)", "pct65": "Share aged 65+ (older)", "lninc": "Income (richer)"}
rows = [(names[k], c.loc[k, "Estimate"] * spread[k], c.loc[k, "2.5%"] * spread[k], c.loc[k, "97.5%"] * spread[k]) for k in ["base", "lndens", "pct65", "lninc"]]
fig, ax = plt.subplots(figsize=(6.2, 3.0))
for i, (n, e, l, h) in enumerate(rows):
    yy = 3 - i
    ax.barh(yy, e, height=0.42, color=ORANGE if "Income" in n else GREY)
    ax.text(e + (0.15 if e >= 0 else -0.15), yy, (f"{e:+.1f}" if abs(e) >= 1 else f"{e:+.2f}").replace("-", "−"), va="center",
            ha="left" if e >= 0 else "right", fontsize=10.5, fontweight="semibold")
ax.set_yticks([3, 2, 1, 0], [r[0] for r in rows], fontsize=10.5)
ax.axvline(0, color=INK2, lw=1); ax.set_xlim(-2.2, 8.2)
ax.set_xlabel("Difference in drop, 90th vs 10th percentile neighbourhood, µg/m³")
clean(ax, "x"); ax.tick_params(axis="y", colors=INK)
save(fig, "fig_drivers.png")
pd.DataFrame(rows, columns=["factor", "p90_p10", "lo", "hi"]).to_csv(RES / "drivers_p90_p10.csv", index=False)

# 5 H2 within vs between --------------------------------------------------------------
h2 = S["h2"]
pts = [("Between townships", h2["between"] * GAP, h2["between_se"] * GAP),
       ("Within townships", h2["within"] * GAP, h2["within_se"] * GAP)]
fig, ax = plt.subplots(figsize=(6.6, 3.0))
ax.axvline(0, color=INK2, lw=1.5, ls=(0, (6, 4)))
for i, (n, e, se) in enumerate(pts):
    yy = 1 - i; col = BLUE if i == 0 else ORANGE
    ax.plot([e - 1.96 * se, e + 1.96 * se], [yy, yy], color=col, lw=2.5, solid_capstyle="round")
    ax.scatter(e, yy, s=80, color=col, edgecolor=BG, lw=1.5, zorder=3)
    ax.text(e + 1.96 * se + 0.04, yy, f"{e:+.2f}", va="center", fontsize=12, fontweight="semibold")
ax.set_yticks([1, 0], [p[0] for p in pts], fontsize=12); ax.set_ylim(-0.6, 1.6); ax.set_xlim(-0.4, 1.55)
ax.set_xlabel("Richer minus poorer (90th vs 10th pct.), extra drop, µg/m³"); clean(ax, "x"); ax.tick_params(axis="y", colors=INK)
save(fig, "fig_h2.png")

# 6 robustness coefficient plot ---------------------------------------------------------
r = pd.read_csv(RES / "robustness.csv"); s1 = pd.read_csv(RES / "single_end_year.csv")
r = pd.concat([r[r.spec != "Relative drop (%)"], s1])
order = ["Main: corrected satellite", "Raw satellite", "Baseline 2014–15 only", "Unweighted", "Stable boundaries only", "Median income 2015 only",
         "End year 2022 only", "End year 2023 only", "End year 2024 only", "Stations only, no satellite", "Mean instead of median income", "No age/density controls"]
lab = {"Main: corrected satellite": "Main model", "Mean instead of median income": "Mean income, not median",
       "No age/density controls": "No age or density controls", "Baseline 2014–15 only": "Start 2014–15 (drop 2013)",
       "Stable boundaries only": "Unchanged villages only", "Median income 2015 only": "2015 median income only"}
r = r.set_index("spec").loc[order].reset_index()
fig, ax = plt.subplots(figsize=(6.6, 4.6))
ax.axvline(0, color=INK2, lw=1.5, ls=(0, (6, 4)))
for i, rr in r.iterrows():
    yy = len(r) - 1 - i; sig = rr.lo > 0
    col = ORANGE if i == 0 else (INK if sig else GREY)
    ax.plot([rr.lo, rr.hi], [yy, yy], color=col, lw=2, solid_capstyle="round")
    ax.scatter(rr.gap_p90_p10, yy, s=55, color=col, edgecolor=BG, lw=1.3, zorder=3)
    ax.text(0.82, yy, f"{rr.gap_p90_p10:+.2f}".replace("-", "−"), va="center", ha="right", fontsize=11, color=INK if sig else INK2)
ax.set_yticks(range(len(r))[::-1], [lab.get(s, s) for s in r.spec], fontsize=11.5)
ax.set_xlim(-0.5, 0.86); ax.set_ylim(-0.6, len(r) - 0.4)
ax.set_xlabel("Richer minus poorer, extra drop, µg/m³ (95% CI)"); clean(ax, "x"); ax.tick_params(axis="y", colors=INK)
save(fig, "fig_robustness.png")
print(sorted(p.name for p in FIG.glob("*.png")))
