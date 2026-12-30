# Data

`raw/` holds the inputs the analysis starts from. `processed/` is written by `code/01_build_villages.py`.

## raw/

| File | Content | Source | What was done to it |
|---|---|---|---|
| `satellite_pm25_taiwan.csv.gz` | Annual PM2.5 on a 0.01° grid (about 1 km), 2013–15 and 2022–24 | [SatPM2.5 V6.GL.03](https://sites.wustl.edu/acag/datasets/surface-pm2-5), Washington University in St. Louis (ACAG) | Cut to Taiwan, sea cells removed |
| `station_pm25_annual.csv` | Annual mean PM2.5 at the monitoring stations | Ministry of Environment: hourly archive 2013–15 from [airtw.moenv.gov.tw](https://airtw.moenv.gov.tw); monthly means 2022–24 (dataset AQX_P_08) from [data.moenv.gov.tw](https://data.moenv.gov.tw) | Averaged by year; at least 75% valid hours or 10 valid months |
| `income_village_2013.csv`, `_2014`, `_2015` | Taxable income per village: median, mean, quartiles (thousand NTD) | Ministry of Finance, [data.gov.tw/dataset/103066](https://data.gov.tw/dataset/103066) | None |
| `population_age_village_2015-12.csv.gz` | Population by single year of age, December 2015 | Ministry of the Interior, [data.gov.tw/dataset/77132](https://data.gov.tw/dataset/77132) | Compressed |
| `villages_2015-12_part1.zip`, `_part2` | Village boundaries and population, December 2015 | Ministry of the Interior (SEGIS), taken from [twli-consolidation-gis](https://github.com/torrentpien/twli-consolidation-gis) | Main island only, split into two files, coordinates rounded to 1 mm |
| `village_changes_2012_2015.yaml` | Villages renamed, merged, split or redrawn, end of 2012 to end of 2015 | Own output of `build_crosswalk.py` from [twli-consolidation-gis](https://github.com/torrentpien/twli-consolidation-gis), run on the 2012–2015 maps | None |
| `teds13_point_sources.csv` | PM2.5, SOx and NOx emissions per stack location, base year 2023 | Ministry of Environment, [TEDS 13.0 point sources](https://data.gov.tw/dataset/48201) | Summed by location |

The original downloads (about 1.2 GB) are not included. `code/00_prepare_inputs.py` shows how they were turned into the files above.

## processed/

| File | Content |
|---|---|
| `village_panel.csv` | The analysis file: one row per village, 7,696 rows (7,694 used, 2 have no income data) |
| `village_pm25_yearly.csv` | PM2.5 per village and year, raw and corrected |
| `stations_used.csv` | Station means next to the satellite value at the same place |
| `match_log.csv` | How each income and age row was matched to a village by name |

Main columns in `village_panel.csv`:

| Column | Meaning |
|---|---|
| `V_ID`, `county`, `TOWN`, `VILLAGE` | Village code and names |
| `pop`, `density`, `share65` | Population, people per km², share aged 65 and over (December 2015) |
| `inc_med`, `inc_mean` | Median and mean taxable income, 2013–15 average, thousand NTD |
| `cor_base`, `cor_end`, `drop_cor` | Corrected PM2.5 in 2013–15 and 2022–24, and the drop (µg/m³) |
| `sat_base`, `sat_end`, `drop_sat` | The same from the raw satellite product |
| `ind_pm25_l30` | Industrial PM2.5 emissions within 10 km, fading with distance (decay length 3 km) |
| `boundary_changed` | Village was merged, split or redrawn between 2012 and 2015 |

## Licences

SatPM2.5 is licensed under CC BY 4.0. The Taiwanese government datasets are open data; please credit the ministries named above when reusing them.
