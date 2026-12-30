"""Step 2: models for H1-H3, robustness checks and the measurement validation.
Population-weighted OLS on villages, standard errors clustered by township.

Input:  data/processed/, data/raw/ (village map)
Output: results/
"""
import json, warnings
import numpy as np, pandas as pd, geopandas as gpd, pyfixest as pf
from scipy import stats
from common import PROC, RES, BASE, END, load_village_map, fit_gp, station_window

warnings.filterwarnings("ignore")
d = pd.read_csv(PROC / "village_panel.csv").dropna(subset=["inc_med", "share65"])
d["lninc"] = np.log(d.inc_med)
d["lninc_mean"] = np.log(d.inc_mean)
d["lninc_2015"] = np.log(d.inc_med_2015)
d["lndens"] = np.log(d.density)
d["pct65"] = 100 * d.share65
d["base"], d["base_sat"], d["base1415"] = d.cor_base, d.sat_base, d.cor_base1415
for lam in ["l15", "l30", "l50"]:
    d[f"lnind_{lam}"] = np.log1p(d[f"ind_pm25_{lam}"])
    d[f"lnprec_{lam}"] = np.log1p(d[f"ind_prec_{lam}"])
d["lnind"] = d.lnind_l30
d["town_id"] = d.town_id.astype(str); d["county_id"] = d.county_id.astype(str)
CTRL = "pct65 + lndens"
VC = {"CRV1": "town_id"}

def wq(x, w, q):  # weighted quantile
    o = np.argsort(x.values); cw = np.cumsum(w.values[o]) / w.sum()
    return x.values[o][np.searchsorted(cw, q)]
P10, P90 = wq(d.lninc, d["pop"], .1), wq(d.lninc, d["pop"], .9)
GAP = P90 - P10   # log-income distance between a 10th- and 90th-percentile neighbourhood

def fit(fml, data=d, w="pop"):
    return pf.feols(fml, data=data, weights=w, vcov=VC) if w else pf.feols(fml, data=data, vcov=VC)

def row(m, name, var="lninc", note=""):
    GAP = wq(d[var], d["pop"], .9) - wq(d[var], d["pop"], .1)   # each income measure uses its own 90th-10th percentile distance
    t = m.tidy().loc[var]
    return dict(spec=name, coef=t.Estimate, se=t["Std. Error"], p_two=t["Pr(>|t|)"],
                p_one=t["Pr(>|t|)"] / 2 if t.Estimate > 0 else 1 - t["Pr(>|t|)"] / 2,
                gap_p90_p10=t.Estimate * GAP, lo=(t.Estimate - 1.96 * t["Std. Error"]) * GAP,
                hi=(t.Estimate + 1.96 * t["Std. Error"]) * GAP, n=m._N, note=note)

# ------------------------------------------------------------------ descriptives
w = d["pop"]
desc = dict(n_villages=len(d), pop=int(w.sum()), n_towns=d.town_id.nunique(), n_counties=d.county_id.nunique(),
            base=np.average(d.cor_base, weights=w), end=np.average(d.cor_end, weights=w), drop=np.average(d.drop_cor, weights=w),
            drop_sd=np.sqrt(np.cov(d.drop_cor, aweights=w)), rel=np.average(d.rel_drop_cor, weights=w),
            base_sat=np.average(d.sat_base, weights=w), end_sat=np.average(d.sat_end, weights=w), drop_sat=np.average(d.drop_sat, weights=w),
            inc_p10=np.exp(P10), inc_p90=np.exp(P90), inc_median=np.exp(wq(d.lninc, w, .5)),
            drop_p10=wq(d.drop_cor, w, .1), drop_p90=wq(d.drop_cor, w, .9), share_sat_worse=float((d.drop_sat < 0).mean()))
# population-weighted income fifths
o = np.argsort(d.lninc.values); cw = np.cumsum(w.values[o]) / w.sum()
qlab = np.empty(len(d), int); qlab[o] = np.minimum((cw * 5).astype(int), 4) + 1
d["iq"] = qlab
quint = d.groupby("iq").apply(lambda s: pd.Series({
    "inc_med": np.average(s.inc_med, weights=s["pop"]), "base": np.average(s.cor_base, weights=s["pop"]),
    "end": np.average(s.cor_end, weights=s["pop"]), "drop": np.average(s.drop_cor, weights=s["pop"]),
    "rel": np.average(s.rel_drop_cor, weights=s["pop"]), "drop_sat": np.average(s.drop_sat, weights=s["pop"]),
    "ind": np.average(s.lnind, weights=s["pop"]), "dens": np.average(s.density, weights=s["pop"]), "n": len(s), "pop": s["pop"].sum()}))
quint.to_csv(RES / "quintiles.csv")
mq = pf.feols(f"drop_cor ~ C(iq, contr.treatment(base=1)) + base + {CTRL} | county_id", data=d, weights="pop", vcov={"CRV1": "town_id"})
mq.tidy().reset_index().to_csv(RES / "quintile_conditional.csv", index=False)

# ------------------------------------------------------------------ H1 / H2 / H3 main
rows = []
m0 = fit("drop_cor ~ lninc | county_id"); rows.append(row(m0, "Income only, county FE"))
m1 = fit(f"drop_cor ~ lninc + base + {CTRL} | county_id"); rows.append(row(m1, "H1 base model (county FE)"))
m2 = fit(f"drop_cor ~ lninc + base + {CTRL} | town_id"); rows.append(row(m2, "H2 township FE"))
m3 = fit(f"drop_cor ~ lninc + base + {CTRL} + lnind | county_id"); rows.append(row(m3, "H3 + industrial proximity"))
mnat = fit(f"drop_cor ~ lninc + base + {CTRL}"); rows.append(row(mnat, "No area effects (national)"))
main = pd.DataFrame(rows)
coefs = {k: m.tidy().reset_index().assign(model=k) for k, m in [("m0", m0), ("m1", m1), ("m2", m2), ("m3", m3), ("nat", mnat)]}
pd.concat(coefs.values()).to_csv(RES / "main_coefficients.csv", index=False)
r2 = {k: dict(r2=m._r2, r2_within=getattr(m, "_r2_within", np.nan), n=m._N) for k, m in [("m1", m1), ("m2", m2), ("m3", m3)]}

# H2 formal test: within-township vs between-township income gradient (Mundlak), county FE
for v in ["lninc", "base", "pct65", "lndens"]:
    d[f"{v}_tm"] = d.groupby("town_id").apply(lambda s: np.average(s[v], weights=s["pop"])).reindex(d.town_id).values
    d[f"{v}_dev"] = d[v] - d[f"{v}_tm"]
mm = fit("drop_cor ~ lninc_dev + lninc_tm + base_dev + base_tm + pct65_dev + pct65_tm + lndens_dev + lndens_tm | county_id")
names = list(mm._coefnames); V = mm._vcov
iw_, ib_ = names.index("lninc_dev"), names.index("lninc_tm")
bw, bb = mm.coef()["lninc_dev"], mm.coef()["lninc_tm"]
sd_ = np.sqrt(V[iw_, iw_] + V[ib_, ib_] - 2 * V[iw_, ib_])
h2 = dict(within=bw, within_se=np.sqrt(V[iw_, iw_]), between=bb, between_se=np.sqrt(V[ib_, ib_]), diff=bw - bb, diff_se=sd_,
          p_one_within_gt_between=stats.t.sf((bw - bb) / sd_, d.town_id.nunique() - 1), within_gap=bw * GAP, between_gap=bb * GAP,
          sd_lninc_within=np.sqrt(np.cov(d.lninc_dev, aweights=w)), sd_lninc_between=np.sqrt(np.cov(d.lninc_tm, aweights=w)))
G1 = d.town_id.nunique() - 1   # two-sided p-values, t with (clusters - 1) df
h2.update(p_within=2 * stats.t.sf(abs(bw / h2["within_se"]), G1), p_between=2 * stats.t.sf(abs(bb / h2["between_se"]), G1),
          p_diff=2 * stats.t.sf(abs((bw - bb) / sd_), G1))

# H3: Gelbach decomposition (exact OLS identity) + township cluster bootstrap
def gelbach(data, ind="lnind"):
    s = pf.feols(f"drop_cor ~ lninc + base + {CTRL} | county_id", data=data, weights="pop")
    l = pf.feols(f"drop_cor ~ lninc + base + {CTRL} + {ind} | county_id", data=data, weights="pop")
    a = pf.feols(f"{ind} ~ lninc + base + {CTRL} | county_id", data=data, weights="pop")
    delta, gamma = a.coef()["lninc"], l.coef()[ind]
    return dict(b_short=s.coef()["lninc"], b_long=l.coef()["lninc"], delta=delta, gamma=gamma, explained=delta * gamma)
g0 = gelbach(d)
rng = np.random.default_rng(42); towns = d.town_id.unique(); grp = {t: s for t, s in d.groupby("town_id")}
boot = []
for _ in range(499):
    pick = rng.choice(towns, len(towns), replace=True)
    bd = pd.concat([grp[t].assign(town_id=f"{t}_{k}") for k, t in enumerate(pick)])
    boot.append(gelbach(bd))
boot = pd.DataFrame(boot)
h3 = dict(g0, **{f"{k}_se": boot[k].std() for k in g0}, explained_lo=boot.explained.quantile(.025), explained_hi=boot.explained.quantile(.975),
          share_explained=g0["explained"] / g0["b_short"],
          p_explained=2 * min((boot.explained <= 0).mean(), (boot.explained >= 0).mean()))   # two-sided percentile-bootstrap p
boot.to_csv(RES / "gelbach_bootstrap.csv", index=False)
h3_alt = {}
for ind in ["lnind_l15", "lnind_l50", "lnprec_l30"]:
    h3_alt[ind] = gelbach(d, ind)
mdist = fit(f"drop_cor ~ lninc + base + {CTRL} + lnind + lninc:lnind | county_id")
h3["interaction"] = mdist.tidy().loc["lninc:lnind"][["Estimate", "Std. Error", "Pr(>|t|)"]].to_dict()

# ------------------------------------------------------------------ robustness (county FE unless noted)
rob = [row(m1, "Main: corrected satellite")]
rob.append(row(fit(f"drop_sat ~ lninc + base_sat + {CTRL} | county_id"), "Raw satellite"))
rob.append(row(fit(f"rel_drop_cor ~ lninc + base + {CTRL} | county_id"), "Relative drop (%)", note="units: percentage points"))
rob.append(row(fit(f"drop_cor1415 ~ lninc + base1415 + {CTRL} | county_id"), "Baseline 2014–15 only"))
rob.append(row(fit(f"drop_cor ~ lninc + base + {CTRL} | county_id", w=None), "Unweighted"))
rob.append(row(fit(f"drop_cor ~ lninc_2015 + base + {CTRL} | county_id"), "Median income 2015 only", var="lninc_2015"))
rob.append(row(fit(f"drop_cor ~ lninc_mean + base + {CTRL} | county_id"), "Mean instead of median income", var="lninc_mean"))
rob.append(row(fit(f"drop_cor ~ lninc + base + {CTRL} | county_id", data=d[~d.boundary_changed & (d.inc_years == 3)]), "Stable boundaries only"))
rob.append(row(fit(f"drop_cor ~ lninc + base | county_id"), "No age/density controls"))
rob = pd.DataFrame(rob)

# single end years + yearly panel
yr = pd.read_csv(PROC / "village_pm25_yearly.csv").merge(d[["V_ID", "lninc", "pct65", "lndens", "pop", "county_id", "town_id", "cor_base"]], on="V_ID")
single = []
for y in [2022, 2023, 2024]:
    e = yr[yr.year == y][["V_ID", "cor"]].rename(columns={"cor": "end_y"})
    dd = d.merge(e, on="V_ID"); dd["drop_y"] = dd.cor_base - dd.end_y
    single.append(row(fit(f"drop_y ~ lninc + base + {CTRL} | county_id", data=dd), f"End year {y} only"))
single = pd.DataFrame(single)
yr["cy"] = yr.county_id.astype(str) + "_" + yr.year.astype(str)
for y in [2014, 2015, 2022, 2023, 2024]:
    yr[f"inc_x{y}"] = yr.lninc * (yr.year == y); yr[f"b_x{y}"] = yr.cor_base * (yr.year == y)
    yr[f"a_x{y}"] = yr.pct65 * (yr.year == y); yr[f"d_x{y}"] = yr.lndens * (yr.year == y)
rhs = " + ".join(f"{p}_x{y}" for y in [2014, 2015, 2022, 2023, 2024] for p in ["inc", "a", "d"])
mp = pf.feols(f"cor ~ {rhs} | V_ID + cy", data=yr, weights="pop", vcov=VC)
panel = mp.tidy().loc[[f"inc_x{y}" for y in [2014, 2015, 2022, 2023, 2024]]].reset_index()
panel["pm_gap_p90_p10"] = panel.Estimate * GAP   # negative = richer neighbourhoods' PM2.5 fell more vs 2013
panel.to_csv(RES / "yearly_panel.csv", index=False)

# ------------------------------------------------------------------ measurement validation at stations
st = pd.read_csv(PROC / "stations_used.csv")
B, E = station_window(st, BASE), station_window(st, END)
J = B.join(E, lsuffix="_b", rsuffix="_e", how="inner")
def gpp(X, r, Xp): return fit_gp(X, r, 3).predict(Xp)
Xb, Xe = J[["x_b", "y_b"]].values / 1000, J[["x_e", "y_e"]].values / 1000
pb, pe = np.zeros(len(J)), np.zeros(len(J))
for i in range(len(J)):
    t = np.arange(len(J)) != i
    pb[i] = J.sat_b.iloc[i] + gpp(Xb[t], (J.obs_b - J.sat_b).values[t], Xb[[i]])[0]
    pe[i] = J.sat_e.iloc[i] + gpp(Xe[t], (J.obs_e - J.sat_e).values[t], Xe[[i]])[0]
J["obs_drop"], J["sat_drop"], J["cor_drop"] = J.obs_b - J.obs_e, J.sat_b - J.sat_e, pb - pe
vg = load_village_map().rename(columns={"COUNTY": "county"})[["V_ID", "county", "geometry"]]
sp = gpd.GeoDataFrame(J, geometry=gpd.points_from_xy(J.x_b, J.y_b), crs=3826)
sp = gpd.sjoin(sp, vg, predicate="within", how="left").merge(d[["V_ID", "lninc"]], on="V_ID", how="left")
sp["err_cor"], sp["err_sat"] = sp.cor_drop - sp.obs_drop, sp.sat_drop - sp.obs_drop
def within(a, g):
    a = pd.Series(np.asarray(a)); g = pd.Series(np.asarray(g)); keep = g.map(g.value_counts()) >= 2
    return (a - a.groupby(g).transform("mean"))[keep]
val = {}
for k in ["sat", "cor"]:
    p = sp[f"{k}_drop"]
    val[k] = dict(mean_drop=p.mean(), r=np.corrcoef(p, sp.obs_drop)[0, 1], rmse=np.sqrt(((p - sp.obs_drop) ** 2).mean()),
                  r_within_county=np.corrcoef(within(p, sp.county), within(sp.obs_drop, sp.county))[0, 1],
                  slope_within=np.polyfit(within(sp.obs_drop, sp.county), within(p, sp.county), 1)[0])
ok = sp.lninc.notna()
for k in ["sat", "cor"]:
    c = np.polyfit(sp.lninc[ok], sp[f"err_{k}"][ok], 1)
    val[k]["err_vs_lninc_r"] = np.corrcoef(sp.lninc[ok], sp[f"err_{k}"][ok])[0, 1]
    val[k]["err_vs_lninc_p"] = stats.pearsonr(sp.lninc[ok], sp[f"err_{k}"][ok])[1]
val["n_stations"], val["obs_mean_drop"], val["n_with_income"] = len(J), J.obs_drop.mean(), int(ok.sum())
sp.drop(columns="geometry").to_csv(RES / "station_validation.csv", index=False, encoding="utf-8-sig")

# stations only, no satellite: smooth the station averages to village points (check of H1) + its leave-one-out error
ps = np.array([gpp(Xb[np.arange(len(J)) != i], J.obs_b.values[np.arange(len(J)) != i], Xb[[i]])[0]
               - gpp(Xe[np.arange(len(J)) != i], J.obs_e.values[np.arange(len(J)) != i], Xe[[i]])[0] for i in range(len(J))])
val["stations_only"] = dict(mean_drop=ps.mean(), r=np.corrcoef(ps, J.obs_drop)[0, 1], rmse=np.sqrt(((ps - J.obs_drop) ** 2).mean()))
vp = vg.set_index("V_ID").geometry.representative_point().reindex(d.V_ID)
Vp = np.c_[vp.x, vp.y] / 1000
d["st_base"] = gpp(B[["x", "y"]].values / 1000, B.obs.values, Vp)
d["st_drop"] = d.st_base - gpp(E[["x", "y"]].values / 1000, E.obs.values, Vp)
rob = pd.concat([rob, pd.DataFrame([row(fit(f"st_drop ~ lninc + st_base + {CTRL} | county_id"), "Stations only, no satellite")])], ignore_index=True)

# ------------------------------------------------------------------ save
main.to_csv(RES / "main_models.csv", index=False); rob.to_csv(RES / "robustness.csv", index=False); single.to_csv(RES / "single_end_year.csv", index=False)
json.dump(dict(desc=desc, gap_log=GAP, h2=h2, h3=h3, h3_alt=h3_alt, r2=r2, validation=val), open(RES / "summary.json", "w"), indent=1, default=float)
pd.set_option("display.width", 200)
print("DESCRIPTIVES", json.dumps(desc, indent=1, default=float))
print("\nQUINTILES\n", quint.round(2).to_string())
print("\nMAIN\n", main.round(3).to_string())
print("\nH2 Mundlak", json.dumps(h2, indent=1, default=float))
print("\nH3 Gelbach", json.dumps(h3, indent=1, default=float)); print(pd.DataFrame(h3_alt).round(3).to_string())
print("\nROBUSTNESS\n", rob.round(3).to_string()); print(single.round(3).to_string())
print("\nPANEL\n", panel.round(3).to_string())
print("\nVALIDATION", json.dumps(val, indent=1, default=float))
print("\nR2", r2)
print("\nFULL m1\n", m1.tidy().round(4).to_string()); print("\nFULL m3\n", m3.tidy().round(4).to_string())
