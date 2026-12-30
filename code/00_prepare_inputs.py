"""Step 0 (optional): turn the large original downloads into the small files in data/raw/.

You do NOT need this step to reproduce the results: its outputs are already in data/raw/.
It is here so that every input can be traced back to its source (links in data/README.md).

Usage:
    python code/00_prepare_inputs.py satellite  FOLDER_WITH_NC_FILES
    python code/00_prepare_inputs.py stations   FOLDER_WITH_HOURLY_ZIPS  AQX_P_08.zip  STATION_LOCATIONS.zip
    python code/00_prepare_inputs.py emissions  TEDS13_POINT_TWD97.dbf
"""
import io, re, sys, zipfile
from pathlib import Path
import pandas as pd

RAW = Path(__file__).resolve().parents[1] / "data/raw"


def satellite(folder):
    """ACAG V6.GL.03 annual files (Asia region, 0.01°): keep the cells around Taiwan."""
    import xarray as xr
    frames = []
    for f in sorted(Path(folder).glob("V6GL03*.nc")):
        with xr.open_dataset(f) as ds:
            lat = ds["lat"].values
            lats = slice(21.8, 25.4) if lat[0] < lat[-1] else slice(25.4, 21.8)
            d = ds["PM25"].sel(lat=lats, lon=slice(119.2, 122.2)).to_dataframe(name="pm25").reset_index()
        d = d[["lat", "lon", "pm25"]].dropna()
        d = d[d.pm25 >= 0]                                   # -999.9 marks sea cells
        d["year"] = int(re.search(r"(20\d{2})01", f.name).group(1))
        frames.append(d)
    pd.concat(frames).to_csv(RAW / "satellite_pm25_taiwan.csv.gz", index=False)


def stations(hourly_folder, monthly_zip, locations_zip):
    """Annual PM2.5 means per monitoring station.
    2013–15: hourly archive (at least 75% valid hours). 2022–24: monthly means (at least 10 months)."""
    import shapefile
    # 2013–15, one .xls per station and year; codes such as #, *, x and A mark invalid hours
    rows = []
    for z in sorted(Path(hourly_folder).glob("10[234]_HOUR_00_*.zip")):
        zf = zipfile.ZipFile(z)
        for i in zf.infolist():
            if not i.filename.lower().endswith(".xls"): continue
            d = pd.read_excel(io.BytesIO(zf.read(i)), dtype=str)
            d.columns = [str(c).strip() for c in d.columns]
            d = d[d["測項"].astype(str).str.strip() == "PM2.5"]
            if d.empty: continue
            hours = [c for c in d.columns if re.fullmatch(r"\d{2}", c)]
            s = d.set_index(["日期", "測站"])[hours].apply(lambda s: pd.to_numeric(s.astype(str).str.strip(), errors="coerce")).stack()
            s = s[s >= 0]
            rows.append(pd.DataFrame({"date": s.index.get_level_values(0), "site": s.index.get_level_values(1).str.strip(), "pm25": s.values}))
    h = pd.concat(rows)
    h["year"] = pd.to_datetime(h.date, errors="coerce").dt.year
    a = h.groupby(["site", "year"]).pm25.agg(["mean", "size"]).reset_index()
    a["coverage"] = a["size"] / (365 * 24)
    a = a[a.year.isin([2013, 2014, 2015]) & (a.coverage >= 0.75)]
    # 2022–24
    zf = zipfile.ZipFile(monthly_zip)
    m = pd.concat([pd.read_csv(io.BytesIO(zf.read(n))) for n in zf.namelist() if n.endswith(".csv")])
    m.columns = [c.strip('" ') for c in m.columns]
    m = m.loc[:, ~m.columns.duplicated()]
    m = m[m.itemengname == "PM2.5"].copy()
    m["year"] = m.monitormonth.astype(str).str[:4].astype(int)
    m["pm25"] = pd.to_numeric(m.concentration, errors="coerce")
    b = m[m.year.isin([2022, 2023, 2024])].dropna(subset=["pm25"]).groupby(["sitename", "year"]).pm25.agg(["mean", "size"]).reset_index()
    b = b[b["size"] >= 10].rename(columns={"sitename": "site"})
    b["coverage"] = b["size"] / 12
    # coordinates
    zl = zipfile.ZipFile(locations_zip)
    part = lambda ext: io.BytesIO(zl.read(next(n for n in zl.namelist() if n.lower().endswith(ext))))
    r = shapefile.Reader(shp=part(".shp"), dbf=part(".dbf"), encoding="utf-8")
    loc = pd.DataFrame([dict(zip([f[0] for f in r.fields[1:]], x)) for x in r.records()])
    loc = loc[["SiteName", "TWD97_Lon", "TWD97_Lat", "SiteType"]].rename(columns={"SiteName": "site", "TWD97_Lon": "lon", "TWD97_Lat": "lat", "SiteType": "type"})
    out = pd.concat([a, b])[["site", "year", "mean", "coverage"]]
    out["site"] = out.site.str.replace("台", "臺")
    out.merge(loc, on="site").sort_values(["year", "site"]).to_csv(RAW / "station_pm25_annual.csv", index=False, encoding="utf-8-sig")


def emissions(dbf):
    """TEDS 13.0 point sources: total PM2.5, SOx and NOx per stack location (TWD97 metres)."""
    import pyogrio
    cols = ["PM25_EMI", "SOX_EMI", "NOX_EMI"]
    t = pyogrio.read_dataframe(dbf, read_geometry=False, encoding="cp950", columns=cols + ["UTM_E", "UTM_N"])
    t = t.apply(pd.to_numeric, errors="coerce")
    s = t.groupby(["UTM_E", "UTM_N"])[cols].sum().reset_index()
    s[s[cols].sum(axis=1) > 0].to_csv(RAW / "teds13_point_sources.csv", index=False)


if __name__ == "__main__":
    if len(sys.argv) < 3 or sys.argv[1] not in ("satellite", "stations", "emissions"): sys.exit(__doc__)
    globals()[sys.argv[1]](*sys.argv[2:])
