"""Step 4: what if the older station monitors (2013–15) read too high?

Re-runs the satellite correction and the H1-H3 models with the 2013–15 station readings left out or lowered.
Lowering 2013 by 20% brings the station average (30.1) down to the official manual network's figure (24.0).

Input:  data/processed/, data/raw/ (village map)
Output: results/station_method_check.csv
"""
import warnings
import numpy as np, pandas as pd, pyfixest as pf
from scipy import stats
from common import PROC, RES, BASE, END, load_village_map, fit_gp, station_window

warnings.filterwarnings("ignore")
d = pd.read_csv(PROC / "village_panel.csv").dropna(subset=["inc_med", "share65"])
d["lninc"], d["lndens"], d["pct65"], d["lnind"] = np.log(d.inc_med), np.log(d.density), 100 * d.share65, np.log1p(d.ind_pm25_l30)
d["town_id"], d["county_id"] = d.town_id.astype(str), d.county_id.astype(str)
w = d["pop"]
o = np.argsort(d.lninc.values); cw = np.cumsum(w.values[o]) / w.sum()
GAP = np.subtract(*[d.lninc.values[o][np.searchsorted(cw, q)] for q in (.9, .1)])   # 90th vs 10th income percentile

st = pd.read_csv(PROC / "stations_used.csv")
sat = pd.read_csv(PROC / "village_pm25_yearly.csv").pivot(index="V_ID", columns="year", values="sat").reindex(d.V_ID)
pt = load_village_map().set_index("V_ID").geometry.representative_point().reindex(d.V_ID)
XY = np.c_[pt.x, pt.y] / 1000


def corrected(years, factor):
    """Village PM2.5 for a period: satellite + smoothed station error, with station readings multiplied by `factor`."""
    s = st.copy()
    s["mean"] *= s.year.map(factor).fillna(1)
    k = station_window(s, years)
    return sat[years].mean(axis=1).values + fit_gp(k[["x", "y"]].values / 1000, (k.obs - k.sat).values, 5).predict(XY)


end = corrected(END, {})
rows = []
for name, years, factor in [("As published (2013–15)", BASE, {}), ("Without 2013", [2014, 2015], {}),
                            ("2013 lowered by 20%", BASE, {2013: .8}), ("All of 2013–15 lowered by 20%", BASE, {y: .8 for y in BASE})]:
    z = d.assign(base=corrected(years, factor)); z["drop"] = z.base - end
    fit = lambda f: pf.feols(f, data=z, weights="pop", vcov={"CRV1": "town_id"})
    h1 = fit("drop ~ lninc + base + pct65 + lndens | county_id").tidy().loc["lninc"]
    h2 = fit("drop ~ lninc + base + pct65 + lndens | town_id").tidy().loc["lninc"]
    m3 = fit("drop ~ lninc + base + pct65 + lndens + lnind | county_id").tidy()
    for v in ["lninc", "base", "pct65", "lndens"]:   # within- vs between-township split (H2)
        z[v + "_t"] = z.groupby("town_id").apply(lambda q: np.average(q[v], weights=q["pop"])).reindex(z.town_id).values
        z[v + "_d"] = z[v] - z[v + "_t"]
    m = fit("drop ~ lninc_d + lninc_t + base_d + base_t + pct65_d + pct65_t + lndens_d + lndens_t | county_id")
    n, V, c = list(m._coefnames), m._vcov, m.coef(); i, j = n.index("lninc_d"), n.index("lninc_t")
    t2 = (c["lninc_d"] - c["lninc_t"]) / np.sqrt(V[i, i] + V[j, j] - 2 * V[i, j])
    rows.append(dict(baseline=name, avg_start=np.average(z.base, weights=w), avg_drop=np.average(z["drop"], weights=w),
                     avg_drop_pct=100 * np.average(z["drop"] / z.base, weights=w), smallest_village_drop=z["drop"].min(),
                     h1_gap=h1.Estimate * GAP, h1_p=h1["Pr(>|t|)"], h2_within_gap=h2.Estimate * GAP, h2_within_p=h2["Pr(>|t|)"],
                     h2_between_gap=c["lninc_t"] * GAP, h2_test_p_one_sided=stats.t.sf(t2, d.town_id.nunique() - 1),
                     h3_industry_coef=m3.loc["lnind", "Estimate"], h3_industry_p=m3.loc["lnind", "Pr(>|t|)"],
                     h3_share_explained=1 - m3.loc["lninc", "Estimate"] / h1.Estimate))
out = pd.DataFrame(rows); out.to_csv(RES / "station_method_check.csv", index=False, encoding="utf-8-sig")
print(out.round(3).T.to_string(header=False))
