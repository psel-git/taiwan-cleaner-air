"""Step 1: build the village dataset on December 2015 boundaries, Taiwan main island.

Input:  data/raw/
Output: data/processed/village_panel.csv         one row per village (the analysis file)
        data/processed/village_pm25_yearly.csv   village x year PM2.5, raw and corrected
        data/processed/stations_used.csv         station means and satellite values at the stations
        data/processed/match_log.csv             how each income / age row was matched to a village
"""
import re, warnings
import numpy as np, pandas as pd, geopandas as gpd, yaml
from pyproj import Transformer
from scipy.spatial import cKDTree
from shapely.geometry import box
from common import RAW, PROC, BASE, END, load_village_map, fit_gp, station_window

warnings.filterwarnings("ignore")
log = []

# ---------------------------------------------------------------- villages
g = load_village_map()
g["area_km2"] = g.geometry.area / 1e6
g["pop"] = g.P_CNT.astype(float)
g["density"] = g["pop"] / g.area_km2
g["ct"] = (g.COUNTY + g.TOWN).str.replace("台", "臺")
print("villages (main island):", len(g))

# ---------------------------------------------------------------- name matching
VAR = str.maketrans({"台": "臺", "双": "雙", "豊": "豐", "峯": "峰", "囲": "圍", "恒": "恆", "温": "溫", "鷄": "雞", "舘": "館",
                     "羣": "群", "庄": "莊", "爲": "為", "犂": "犁", "崁": "嵌", "衆": "眾", "榖": "穀", "州": "洲"})
def norm(s):
    s = re.sub(r"\s|　", "", str(s)).translate(VAR)
    return re.sub(r"^高雄市(三民|鳳山)[一二]$", r"高雄市\1區", s)   # age file: two registration offices per district
def norm_v(ct, v):
    v = norm(v)
    return v[:-1] + "里" if ct.startswith("桃園市") and v.endswith("村") else v   # Taoyuan 村 -> 里 (Dec 2014)
def is_wild(ch):
    o = ord(ch)
    return ch in "?�" or 0xE000 <= o <= 0xF8FF or o >= 0xF0000
def same(a, b, slack=0):
    return len(a) == len(b) and sum(not (x == y or is_wild(x) or is_wild(y)) for x, y in zip(a, b)) <= slack

shp_keys = g[["V_ID", "ct", "VILLAGE"]].assign(v=lambda d: d.VILLAGE.map(norm), ct=lambda d: d.ct.map(norm))
by_ct = {k: d for k, d in shp_keys.groupby("ct")}
exact = {(r.ct, r.v): r.V_ID for r in shp_keys.itertuples()}

def match(df, ct_col, v_col, source):
    """Return V_ID per row. Passes: exact name -> wildcard for garbled characters -> one differing
    character -> the single leftover village in the township. Every pass needs a unique candidate."""
    ct = df[ct_col].map(norm).values
    v = np.array([norm_v(c, x) for c, x in zip(ct, df[v_col])])
    vid = np.array([exact.get((c, x)) for c, x in zip(ct, v)], dtype=object)
    how = np.where(pd.notna(vid), "exact", "").astype(object)
    for label, rule in [("wildcard", lambda a, b: same(a, b)), ("one-char", lambda a, b: same(a, b, 1)), ("leftover", lambda a, b: True)]:
        for c in set(ct[pd.isna(vid)]):
            if c not in by_ct: continue
            taken = set(vid[(ct == c) & pd.notna(vid)])
            free = by_ct[c][~by_ct[c].V_ID.isin(taken)]
            rows = np.where((ct == c) & pd.isna(vid))[0]
            if label == "leftover" and not (len(rows) == 1 and len(free) == 1): continue
            for i in rows:
                hits = [r.V_ID for r in free.itertuples() if rule(r.v, v[i])]
                if len(hits) == 1 and hits[0] not in set(vid[ct == c]):
                    vid[i], how[i] = hits[0], label
    for c, x, a, h in zip(ct, v, vid, how): log.append((source, c, x, a, h or "none"))
    return pd.Series(vid, index=df.index).where(pd.notna(vid), np.nan)

# ---------------------------------------------------------------- income 2013–15 (thousand NTD)
inc_files = {y: RAW / f"income_village_{y}.csv" for y in BASE}
inc = []
for y, f in inc_files.items():
    d = pd.read_csv(f)
    d = d[~d.村里.isin(["其他", "合計"])].copy()
    d["V_ID"] = match(d, "鄉鎮市區", "村里", f"income{y}")
    d = d.dropna(subset=["V_ID"]).rename(columns={"中位數": "med", "平均數": "mean", "納稅單位(戶)": "filers"})
    d = d.groupby("V_ID").apply(lambda s: pd.Series({   # 2 name rows -> 1 village (rare)
        "med": np.average(s.med, weights=s.filers), "mean": np.average(s["mean"], weights=s.filers), "filers": s.filers.sum()}))
    inc.append(d.assign(year=y).reset_index())
inc = pd.concat(inc)
iw = inc.pivot(index="V_ID", columns="year", values=["med", "mean", "filers"])
income = pd.DataFrame({
    "inc_med": iw["med"].mean(axis=1), "inc_mean": iw["mean"].mean(axis=1),
    "filers": iw["filers"].mean(axis=1), "inc_years": iw["med"].notna().sum(axis=1)})
for y in inc_files: income[f"inc_med_{y}"] = iw["med"][y]
g = g.merge(income, left_on="V_ID", right_index=True, how="left")

# ---------------------------------------------------------------- age 65+, Dec 2015
a = pd.read_csv(RAW / "population_age_village_2015-12.csv.gz", encoding="utf-8-sig", low_memory=False)
a = a[a.statistic_yyymm.astype(str).str.isdigit()].copy()
age_cols = [c for c in a.columns if re.match(r"people_age_(\d{3})_[mf]$", c)]
old = [c for c in age_cols if int(c.split("_")[2]) >= 65]
a[age_cols + ["people_total"]] = a[age_cols + ["people_total"]].apply(pd.to_numeric, errors="coerce")
a["V_ID"] = match(a, "site_id", "village", "age2015")
a = a.dropna(subset=["V_ID"])
a["p65"] = a[old].sum(axis=1)
age = a.groupby("V_ID")[["p65", "people_total"]].sum()
age["share65"] = age.p65 / age.people_total
g = g.merge(age[["share65"]], left_on="V_ID", right_index=True, how="left")

# ---------------------------------------------------------------- boundary-change flag 2013–15
ev = yaml.safe_load(open(RAW / "village_changes_2012_2015.yaml", encoding="utf-8"))["events"]
rename = {s["v_id"]: t["v_id"] for e in ev if e["type"] == "rename" for s, t in zip(e["sources"], e["targets"])}
changed = set()
for e in ev:
    if e["type"] in ("merge", "split", "redistribute"):
        for t in e["targets"] + e["sources"]:
            changed.add(rename.get(t["v_id"], t["v_id"]))
g["boundary_changed"] = g.V_ID.isin(changed)

# ---------------------------------------------------------------- PM2.5 grid -> corrected grid
tr = Transformer.from_crs(4326, 3826, always_xy=True)
pm = pd.read_csv(RAW / "satellite_pm25_taiwan.csv.gz").pivot_table(index=["lat", "lon"], columns="year", values="pm25").reset_index()
pm["x"], pm["y"] = tr.transform(pm.lon.values, pm.lat.values)
cells_xy = pm[["x", "y"]].values / 1000

st = pd.read_csv(RAW / "station_pm25_annual.csv", encoding="utf-8-sig")
st["x"], st["y"] = tr.transform(st.lon.values, st.lat.values)
tree_cells = cKDTree(cells_xy)
st["cell"] = tree_cells.query(st[["x", "y"]].values / 1000)[1]
st["sat"] = [pm.loc[c, y] for c, y in zip(st.cell, st.year)]

pm["sat_base"], pm["sat_end"] = pm[BASE].mean(axis=1), pm[END].mean(axis=1)
pm["sat_base1415"] = pm[[2014, 2015]].mean(axis=1)
gp_info = {}
for name, years in [("base", BASE), ("end", END), ("base1415", [2014, 2015])]:
    w = station_window(st, years); X = w[["x", "y"]].values / 1000
    m = fit_gp(X, (w.obs - w.sat).values, 5)
    pm[f"cor_{name}"] = pm[f"sat_{name}"] + m.predict(cells_xy)
    gp_info[name] = (len(w), str(m.kernel_))
for y in BASE + END:   # yearly correction for the panel check
    w = st[st.year == y]; X = w[["x", "y"]].values / 1000
    pm[f"cor_{y}"] = pm[y] + fit_gp(X, (w["mean"] - w.sat).values, 5).predict(cells_xy)
print("GP fits:", gp_info)

# ---------------------------------------------------------------- grid -> village means
# area-weighted: each village gets the mean of the 0.01° cells it overlaps, weighted by overlap area
cols = ["sat_base", "sat_end", "cor_base", "cor_end", "sat_base1415", "cor_base1415"] + BASE + END + [f"cor_{y}" for y in BASE + END]
cells = gpd.GeoDataFrame(pm[cols].rename(columns=str), geometry=[box(lo - .005, la - .005, lo + .005, la + .005) for la, lo in zip(pm.lat, pm.lon)], crs=4326).to_crs(3826)
cells["cell_id"] = np.arange(len(cells))
ov = gpd.overlay(g[["V_ID", "geometry"]], cells[["cell_id", "geometry"]], how="intersection", keep_geom_type=True)
ov["w"] = ov.geometry.area
ov = ov.merge(pm[cols].rename(columns=str).assign(cell_id=np.arange(len(pm))), on="cell_id")
scols = [str(c) for c in cols]
vm = ov.groupby("V_ID").apply(lambda d: pd.Series(np.average(d[scols].values, axis=0, weights=d.w), index=scols))
vm["n_cells"] = ov.groupby("V_ID").size()
vm["cover"] = ov.groupby("V_ID").w.sum() / g.set_index("V_ID").geometry.area.reindex(vm.index)
vm.columns = [int(c) if c.isdigit() else c for c in vm.columns]
rp = g.geometry.representative_point()
g["rx"], g["ry"] = rp.x, rp.y
miss = ~g.V_ID.isin(vm.index)                   # villages entirely off the land mask (tiny coastal ones)
if miss.any():
    near = tree_cells.query(g.loc[miss, ["rx", "ry"]].values / 1000)[1]
    fill = pm.loc[near, cols].copy(); fill.index = pd.Index(list(g.loc[miss, "V_ID"]), name="V_ID"); fill["n_cells"] = 0
    vm = pd.concat([vm, fill])
g = g.merge(vm, left_on="V_ID", right_index=True, how="left")
g["drop_cor"] = g.cor_base - g.cor_end
g["drop_sat"] = g.sat_base - g.sat_end
g["drop_cor1415"] = g.cor_base1415 - g.cor_end
g["rel_drop_cor"] = 100 * g.drop_cor / g.cor_base
print(f"villages overlapping >=1 land cell: {(g.n_cells > 0).sum()}, nearest-cell fallback: {(g.n_cells == 0).sum()}, "
      f"median cells per village: {g.n_cells.median()}, villages within one cell only: {(g.n_cells == 1).sum()}")

# ---------------------------------------------------------------- industrial proximity (TEDS 13.0, 2023 point sources)
src = pd.read_csv(RAW / "teds13_point_sources.csv")
src["precursor"] = src.SOX_EMI + src.NOX_EMI
tree_src = cKDTree(src[["UTM_E", "UTM_N"]].values)
V = g[["rx", "ry"]].values
nb = tree_src.query_ball_point(V, r=10_000)
for lam in [1500, 3000, 5000]:
    for e, col in [("PM25_EMI", "ind_pm25"), ("precursor", "ind_prec")]:
        E = src[e].values; XY = src[["UTM_E", "UTM_N"]].values
        vals = [(E[i] * np.exp(-np.hypot(*(XY[i] - v).T) / lam)).sum() if len(i) else 0.0 for i, v in zip(map(np.array, nb), V)]
        g[f"{col}_l{lam // 100}"] = vals
g["dist_big_km"] = cKDTree(src.loc[src.PM25_EMI >= 10, ["UTM_E", "UTM_N"]].values).query(V)[0] / 1000

# ---------------------------------------------------------------- save
g["county"], g["town_id"], g["county_id"] = g.COUNTY, g.TOWN_ID, g.COUNTY_ID
keep = ["V_ID", "county", "county_id", "TOWN", "town_id", "VILLAGE", "pop", "H_CNT", "area_km2", "density", "share65",
        "inc_med", "inc_mean", "filers", "inc_years", "inc_med_2013", "inc_med_2014", "inc_med_2015", "boundary_changed",
        "n_cells", "sat_base", "sat_end", "cor_base", "cor_end", "cor_base1415", "drop_cor", "drop_sat", "drop_cor1415", "rel_drop_cor",
        "dist_big_km"] + [c for c in g.columns if str(c).startswith("ind_")]
g[keep].to_csv(PROC / "village_panel.csv", index=False, encoding="utf-8-sig")
yr = g[["V_ID"] + BASE + END + [f"cor_{y}" for y in BASE + END]].melt(id_vars="V_ID")
yr["kind"] = np.where(yr.variable.astype(str).str.startswith("cor_"), "cor", "sat")
yr["year"] = yr.variable.astype(str).str[-4:].astype(int)
yr.pivot_table(index=["V_ID", "year"], columns="kind", values="value").reset_index().to_csv(PROC / "village_pm25_yearly.csv", index=False)
L = pd.DataFrame(log, columns=["source", "town", "village", "V_ID", "how"]); L.to_csv(PROC / "match_log.csv", index=False, encoding="utf-8-sig")
st[["site", "year", "mean", "sat", "x", "y"]].to_csv(PROC / "stations_used.csv", index=False, encoding="utf-8-sig")
print(L.groupby(["source", "how"]).size().unstack(fill_value=0))
print(g[keep].describe().T[["count", "mean", "50%", "min", "max"]].round(2).to_string())
