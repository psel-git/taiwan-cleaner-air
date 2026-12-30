# Who benefited from Taiwan's cleaner air?

PM2.5 reductions by neighbourhood income, Taiwan, 2013–2024

## Project Description

Fine-particle pollution (PM2.5) in Taiwan has roughly halved in ten years. This project asks who gained from that:

> **Did Taiwan's lower-income neighbourhoods see smaller benefits from air quality improvements between 2013 and 2024?**

It covers 7,694 villages (村里) on Taiwan's main island, home to 23.2 million people. For each village it combines satellite and ground measurements of PM2.5, income tax records, population data and the national emissions inventory. The analysis is one OLS regression on each village's drop in PM2.5, with variations.

**Main findings**

- PM2.5 fell by 12.4 µg/m³ on average (−48%), and no village got worse.
- Before any controls, the poorest fifth gained more than the richest (13.3 vs 11.6 µg/m³), because poorer villages started with dirtier air.
- Among villages that started at the same level, richer ones gained slightly more: 0.30 µg/m³, about 2% of the average drop. This gap is small and does not hold in every check.
- Nearby industry explains only about 6% of that gap.

**Why it matters:** a national average can hide who is left behind. Measuring gains by neighbourhood shows where the next round of clean-air policy should look, and it gives a measure of the community burden around large emitters that can be used in ESG work.

The full presentation is in [`report/final_presentation.pdf`](report/final_presentation.pdf).

## Getting Started

**Requirements:** Python 3.11 or newer (tested with 3.13) and the packages in `requirements.txt`. All input data are included, so there is nothing else to download.

```bash
git clone https://github.com/YOUR-USERNAME/taiwan-cleaner-air.git
cd taiwan-cleaner-air
pip install -r requirements.txt

python code/01_build_villages.py   # builds the village dataset
python code/02_models.py           # runs the models, checks and validation
python code/03_charts.py           # draws the figures
python code/04_station_method_check.py   # tests the older station readings
```

The four steps take a few minutes in total and overwrite `data/processed/`, `results/` and `figures/`.

To only explore the data, open `data/processed/village_panel.csv`. It has one row per village, and the columns are explained in [`data/README.md`](data/README.md).

## File Structure

```
taiwan-cleaner-air/
├── README.md                         this file
├── requirements.txt                  Python packages
├── code/
│   ├── 00_prepare_inputs.py          optional: large original downloads → data/raw/
│   ├── 01_build_villages.py          data/raw/ → data/processed/
│   ├── 02_models.py                  data/processed/ → results/
│   ├── 03_charts.py                  results/ → figures/
│   ├── 04_station_method_check.py    tests older station readings → results/
│   └── common.py                     paths and helpers shared by the scripts
├── data/
│   ├── README.md                     sources, links, licences and column descriptions
│   ├── raw/                          input files
│   └── processed/                    village dataset and matching log
├── results/                          model output (CSV and JSON)
├── figures/                          charts and map (PNG)
└── report/                           final presentation (PPTX and PDF)
```

The scripts run in order: each one reads what the previous one wrote. The key files in `results/` are:

| File | Content |
|---|---|
| `main_models.csv` | The income gap in the H1, H2 and H3 models |
| `summary.json` | Descriptive numbers, the H2 test, the H3 decomposition and the satellite validation |
| `robustness.csv`, `single_end_year.csv` | The 11 alternative models and the relative-drop check |
| `quintiles.csv`, `quintile_conditional.csv` | Results by income fifth, before and after controls |
| `station_validation.csv` | Station-measured and predicted drop at each monitoring station |
| `station_method_check.csv` | H1–H3 with the 2013–15 station readings left out or lowered |

## Analysis

### Introduction

Township PM2.5 in Taiwan fell by about half between 2011 and 2020 (Lin et al., 2025). An average can hide a lot, though. Neighbourhoods next to industrial zones, or poorer neighbourhoods in general, may have improved less than the national number suggests. The project has three objectives: measure who gained, explain the gaps, and test whether the way of measuring matters.

### Literature Review

- **Taiwan, by township.** Lin et al. (2025) study 349 townships from 2011 to 2020. Richer townships are more polluted. Absolute inequality in exposure fell while relative inequality rose.
- **Taiwan, by scale.** Lung, Lee and Hu (2014) find that inequality depends on scale: within an area, poorer residents live in worse environments, while between urban and rural areas the pattern reverses.
- **Local industry.** Chen, Lin and Chan (2014) compare Yunlin, home to a large petrochemical complex, with Yilan. Life expectancy rose more slowly in the industrial county.
- **United States.** Colmer et al. (2020) and Currie et al. (2023) show that cleaner air narrowed exposure gaps between groups without closing them.

**What this project adds:** about 7,700 villages instead of 349 townships, a regression on each village's own change instead of descriptive trends, industrial emissions as a possible explanation, and data up to 2024.

### Theoretical Framework and Hypotheses

The framework is distributive environmental justice: who receives environmental burdens and benefits. Because the project studies change and not a snapshot, two things have to be separated from income. One is catch-up, since dirtier places have more room to improve. The other is scale, since patterns between areas can differ from patterns inside them.

```mermaid
flowchart LR
    I["Neighbourhood income"] -- H1 --> B["Benefit:<br/>drop in PM2.5"]
    S["Starting PM2.5<br/>(catch-up, held constant)"] --> B
    T["Township context<br/>(scale)"] -- H2 --> B
    I --> N["Nearby industry"]
    N -- H3 --> B
```

- **H1.** Poorer neighbourhoods gained less than richer ones that started at the same pollution level.
- **H2.** This gap is wider within townships than between them.
- **H3.** Nearby industry explains the gap.

### Data Sources

| Role | Variable | Source |
|---|---|---|
| Unit | Village, December 2015 boundaries | Ministry of the Interior map, from [Pien's repository](https://github.com/torrentpien/twli-consolidation-gis) |
| Dependent | Drop in PM2.5, 2013–15 average to 2022–24 average | [SatPM2.5 V6.GL.03](https://sites.wustl.edu/acag/datasets/surface-pm2-5), corrected with Ministry of Environment stations |
| Independent | Median taxable income, 2013–15 average | [Ministry of Finance](https://data.gov.tw/dataset/103066) |
| Mechanism | Industrial PM2.5 emissions within 10 km, fading with distance | [TEDS 13.0](https://data.gov.tw/dataset/48201), base year 2023 |
| Controls | Starting PM2.5, share aged 65+, population density | Ministry of the Interior, December 2015 |

Income tables were matched to villages by name (7,694 of 7,696 matched). Published village medians are used as they are and were never recombined. Details are in [`data/README.md`](data/README.md).

### Methods

**1. Correcting the satellite data.** Ground stations are accurate, but only 72 villages have one. The satellite product covers every village but understates the change: at 75 stations PM2.5 fell by 11.8 µg/m³, and the raw satellite shows 2.3. For each period, the satellite's error at every station was smoothed into a map with a Gaussian process and used to correct the satellite grid. The correction was tested by leaving out one station at a time and predicting it from the others:

| Measure | Average drop (µg/m³) | Error (RMSE) | Correlation with stations |
|---|---|---|---|
| Raw satellite | 2.3 | 9.8 | 0.58 |
| Stations only, smoothed | 12.1 | 2.3 | 0.59 |
| **Corrected satellite** | **12.0** | **2.0** | **0.69** |

<img src="figures/fig_validation.png" alt="Scatter plot: satellite drop against station-measured drop at 75 stations, raw and corrected" width="480">

**2. One model, with variations.** For village *i* in area *a*:

$$
\Delta PM_{i} = \beta \ln(income_i) + \gamma PM^{start}_{i} + \delta_1 age65_i + \delta_2 \ln(density_i) + \mu_a + \varepsilon_i
$$

All models are OLS, weighted by population, with standard errors clustered by township (352).

| Model | Area effects | Tests |
|---|---|---|
| Base | County (19) | H1: the income gap at the same starting level |
| Variation 1 | Township (352), plus a split into within- and between-township income | H2: is the gap wider inside townships? |
| Variation 2 | County, plus nearby industry | H3: how much does the gap shrink? (Gelbach decomposition, 499 bootstrap draws) |

The income gap is reported as the difference in PM2.5 drop between a village at the 90th and one at the 10th percentile of income. The p-values are two-sided unless stated otherwise.

**3. Robustness.** The H1 model was re-run in 11 alternative versions that change the data, the years, the weights or the income measure.

## Results

### Everyone gained, and dirtier places gained most

Average PM2.5 fell from 25.9 to 13.5 µg/m³. The largest drops were in central and south-western Taiwan, which started dirtiest. Before any controls, the poorest fifth of the population gained 13.3 µg/m³ and the richest fifth 11.6.

<img src="figures/fig_map_drop.png" alt="Map of Taiwan's villages shaded by the drop in PM2.5" width="340">

### Hypotheses

| | Result | Verdict |
|---|---|---|
| **H1** | At the same starting level, richer villages gained 0.30 µg/m³ more (95% CI 0.09 to 0.50, p = 0.006) | Supported, but small |
| **H2** | Gap within townships 0.03 (p = 0.66), between townships 0.67 (p = 0.02). Test of "within larger than between": one-sided p = 0.98 | Not supported |
| **H3** | Villages near emitters improved less (p = 0.04), but adding industry only moves the gap from 0.30 to 0.28, or 6% (95% CI −0.4% to 16%, p = 0.08) | Weak support, at the 10% level only |

<img src="figures/fig_quintile_cond.png" alt="Extra drop in PM2.5 by income fifth compared with the poorest fifth, with controls" width="520">

Two factors mattered more than income. Comparing the 90th with the 10th percentile of each, starting pollution makes a difference of 6.8 µg/m³ and population density −1.0 µg/m³.

### How robust is H1?

The gap stays significant in 7 of 11 alternative models. It disappears when 2024 is the only end year, when only station data are used, when mean income replaces median income, and when age and density are left out. H1 is therefore best read as suggestive, and its exact size should not be relied on.

<img src="figures/fig_robustness.png" alt="Income gap with 95% confidence intervals in the main model and 11 alternatives" width="560">

### Answer to the research question

In absolute terms, no: poorer neighbourhoods gained more, because they started with dirtier air. Compared with richer neighbourhoods that started at the same level, they gained slightly less.

### Implications

- **Policy:** from the same start, dense urban neighbourhoods gained less, so they are a sensible next target.
- **ESG:** neighbours of large emitters improved less than others. Firms with large facilities can use this measure to report on their local impact.
- **Measurement:** satellite products need a ground correction before they are used to measure change. The raw product missed about 80% of the improvement.

### Limitations

- The satellite grid is about 1 km wide, so differences inside a township are hard to detect. Within counties, the corrected measure agrees only moderately with the stations (r ≈ 0.4).
- The correction rests on 75 stations.
- Emissions are for 2023, so plants that closed earlier are missing.
- Income is a village median. Tax records miss non-filers and say nothing about individual households.
- The results are associations, not causal effects.

**Change in station methods.** The 2013–15 monitors used an older method and may have read too high. This was tested by leaving out 2013 and by lowering the older readings by 20%:

| Baseline | Average drop (µg/m³) | H1 income gap (µg/m³) |
|---|---|---|
| As published (2013–15) | 12.4 (48%) | 0.30 (p = 0.006) |
| Without 2013 | 10.1 (43%) | 0.29 (p = 0.012) |
| 2013 lowered by 20% | 10.4 (44%) | 0.29 (p = 0.007) |
| All of 2013–15 lowered by 20% | 7.2 (35%) | 0.28 (p = 0.008) |

The verdicts on H1 and H2 stay the same, and nearby industry still explains only 5–6% of the gap. The size of the average improvement is therefore less certain than the comparison between neighbourhoods. The test assumes that the older monitors were off by a similar share everywhere.

**Future research** could use a finer PM2.5 surface, an emissions inventory from the start of the period, and household-level income.

## Contributors

- **Pavel Seliverstau**, National Chengchi University (NCCU): research question, hypotheses, data collection, analysis, interpretation and presentation

This is the final project for *Data Analysis for Sustainable Development: Theory and Applications*, NCCU, taught by Chung-pei Pien.

## Acknowledgments

- Chung-pei Pien for guidance and for the village maps and boundary-change code
- The Atmospheric Composition Analysis Group at Washington University in St. Louis for the satellite PM2.5 data
- Taiwan's Ministry of Environment, Ministry of Finance and Ministry of the Interior for open data
- Claude (Anthropic) was used for help with coding, analysis and drafting

## References

**Literature**

- Chen, Y.-M., Lin, W.-Y., & Chan, C.-C. (2014). The impact of petrochemical industrialisation on life expectancy and per capita income in Taiwan: an 11-year longitudinal study. *BMC Public Health*, 14, 247. https://doi.org/10.1186/1471-2458-14-247
- Colmer, J., Hardman, I., Shimshack, J., & Voorheis, J. (2020). Disparities in PM2.5 air pollution in the United States. *Science*, 369, 575–578.
- Currie, J., Voorheis, J., & Walker, R. (2023). What caused racial disparities in particulate exposure to fall? *American Economic Review*, 113(1), 71–97.
- Lin, P.-Y., Lo, Y.-Y., Lin, W.-Y., Wu, C.-D., Liang, W.-M., & Kuo, H.-W. (2025). Urban–rural disparity for socioeconomic inequality regarding PM2.5 exposure. *Aerosol and Air Quality Research*, 25, 30. https://doi.org/10.1007/s44408-025-00037-7
- Lung, S.-C. C., Lee, C.-R., & Hu, S.-C. (2014). Inequality of Asian-type neighborhood environmental quality in communities with different urbanization levels. *Environmental Science & Policy*, 38, 1–10. https://doi.org/10.1016/j.envsci.2013.10.009

**Methods**

- Gelbach, J. B. (2016). When do covariates matter? And which ones, and how much? *Journal of Labor Economics*, 34(2), 509–543.
- Lord, F. M. (1967). A paradox in the interpretation of group comparisons. *Psychological Bulletin*, 68(5), 304–305.
- Mundlak, Y. (1978). On the pooling of time series and cross section data. *Econometrica*, 46(1), 69–85.
- Shen, S., Li, C., van Donkelaar, A., Jacobs, N., Wang, C., & Martin, R. V. (2024). Enhancing global estimation of fine particulate matter concentrations by including geophysical a priori information in deep learning. *ACS ES&T Air*. https://doi.org/10.1021/acsestair.3c00054

**Data and tools**

- Atmospheric Composition Analysis Group. SatPM2.5 V6.GL.03, 1998–2024. Washington University in St. Louis. https://sites.wustl.edu/acag/datasets/surface-pm2-5
- Ministry of Environment, Taiwan. Air quality monitoring data; Taiwan Emission Data System (TEDS) 13.0.
- Ministry of Finance, Taiwan. Village income tax statistics, 2013–2015. https://data.gov.tw/dataset/103066
- Ministry of the Interior, Taiwan. Village population by age and village boundaries, December 2015.
- Pien, C.-p. twli-consolidation-gis. https://github.com/torrentpien/twli-consolidation-gis
- Python packages: pandas, geopandas, scikit-learn, pyfixest, matplotlib (versions in `requirements.txt`)
