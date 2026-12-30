"""Paths and helpers shared by the scripts."""
from pathlib import Path
import geopandas as gpd, pandas as pd
from sklearn.gaussian_process import GaussianProcessRegressor
from sklearn.gaussian_process.kernels import RBF, WhiteKernel, ConstantKernel

ROOT = Path(__file__).resolve().parents[1]
RAW, PROC = ROOT / "data/raw", ROOT / "data/processed"
RES, FIG = ROOT / "results", ROOT / "figures"
for p in (PROC, RES, FIG): p.mkdir(parents=True, exist_ok=True)

BASE, END = [2013, 2014, 2015], [2022, 2023, 2024]
OFFSHORE = {"金門縣", "連江縣", "澎湖縣"}


def load_village_map():
    """December 2015 village polygons, Taiwan main island (TWD97 / TM2, metres)."""
    g = pd.concat([gpd.read_file(f"zip://{RAW / f'villages_2015-12_part{i}.zip'}", encoding="cp950") for i in (1, 2)], ignore_index=True)
    g = g[g.V_ID.notna() & ~g.COUNTY.isin(OFFSHORE)].copy()
    return g.set_crs(3826, allow_override=True)


def fit_gp(xy_km, values, restarts):
    """Gaussian process (kriging) smoother used to spread station values or station errors over space."""
    k = ConstantKernel(1.0) * RBF(30, (3, 500)) + WhiteKernel(1.0, (1e-3, 50))
    return GaussianProcessRegressor(k, normalize_y=True, n_restarts_optimizer=restarts, random_state=0).fit(xy_km, values)


def station_window(st, years):
    """Average each station over a period, keeping stations with every year available."""
    s = st[st.year.isin(years)].groupby("site").filter(lambda q: q.year.nunique() == len(years))
    return s.groupby("site").agg(obs=("mean", "mean"), sat=("sat", "mean"), x=("x", "first"), y=("y", "first"))
