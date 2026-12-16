# TRI Annual Reports 2017–2021: data index for the plucking-window FYP

All page numbers are **PDF page numbers** (what a PDF viewer shows). Every value in the CSVs was checked against its cited page.

## Extracted datasets (CSV)

| File | Rows | What it is |
|---|---|---|
| `tri_agromet_monthly_2017_2021.csv` | 348 | Monthly weather for 6 TRI stations × 5 years (Deniyaya has no 2020 table) |
| `tri_centre_monthly_green_leaf_2017_2021.csv` | 168 | Monthly green-leaf harvest (kg), factory price and income for the TRI centres' own plucking fields |
| `tri_leaf_weather_merged_2017_2021.csv` | 168 | Harvest joined to same-site weather for the same month and the previous month (`_lag1`) |

### 1. Monthly agro-met tables ("Meteorological Observations" appendix)

| Station | Elev. (m) | 2017 | 2018 | 2019 | 2020 | 2021 |
|---|---|---|---|---|---|---|
| St Coombs, Talawakelle | 1394 | p295 | p296 | p328 | p309 | p316 |
| Ratnapura | 29 | p296 | p297 | p329 | p310 | p317 |
| Hantane, Kandy | 762 | p297 | p298 | p330 | p311 | p318 |
| Passara | 1120 | p298 | p299 | p331 | p312 | p319 |
| Kottawa, Galle | 30 | p299 | p300 | p332 | p313 | p320 |
| Deniyaya | 250 | p300 | p301 | p333 | — | p321 |

Variables: Tmax/Tmin, RH at 08:30 and 15:30, sunshine (h/day), rainfall (mm), wet days, evaporation, wind (km/h). Some stations also report soil temperature at 20 cm. Column order changes between years, so each table was mapped by hand. Every station-year rainfall total matches the "Total" row printed in the report.

Data-quality notes (see the `qc_flag` column):
- Passara, Kottawa (all years) and Kandy 2020 report evaporation in mm/day. It was converted to mm/month in `evap_mm_month`, and the original value is kept in `evap_as_reported`.
- Kandy June Tmin (27.3, 26.6 and 28.0 °C in 2017–2019) is almost certainly a typo, so treat it as missing.
- Values missing in the reports: St Coombs Tmax/Tmin (Jan 2019, Sep–Dec 2020, Jan 2021); Kandy Jan 2020 rainfall; Ratnapura Feb–Mar 2017 evaporation; and a few others.
- The St Coombs *estate* rainfall written in the estate section (e.g. 3,358 mm in 2018) does not match the station table (2,542.7 mm). Use the station table.

### 2. Monthly green-leaf harvest from TRI centres' plucking fields

| Centre | Plucking area (ha) | 2017 | 2018 | 2019 | 2020 | 2021 |
|---|---|---|---|---|---|---|
| Passara (Uva) | 3.80 | p236 | p216 | p244–245 | p239 | p240 |
| Kottawa (Galle) | 5.31 / 5.48 / 4.57 / 2.57 / 2.73 | p241 | p222 | p249 | not reported | p245 |
| Hantane (Kandy) | ~7.0–7.5 | — | p211 | p240 | p236 | p235 |
| Deniyaya | 0.12 (suspect) | — | — | — | — | p250 |

Annual totals all match the reports. Plucking areas come from the land-use table in each centre's section: Passara p233/p212/p241/p237/p237, Galle p237/p218/p246/p241/p241, Kandy p208/p237/p233/p232. For Kandy no plucking area is stated, so the area used is seedling + VP tea. Kandy Jan 2018 was sold in two lots (299 + 807 kg), and the price shown is the weighted average.

## Useful passages for the proposal and methodology (not tabular)

| Report, page | Content | Use |
|---|---|---|
| 2021 p163–164 | Plucking rounds of manual and mechanical systems "were dependent on shoot growth as affected by prevailing weather conditions mainly rainfall and temperature". Manual selective rounds 7–14 days (St Coombs) and 7–21 days (Passara); mechanical rounds 14–30 days | Direct TRI evidence that round timing depends on weather. Cite it in the problem statement and use it to justify the features |
| 2021 p144–145 | St Coombs Field 9 (TRI 2025) RCBD trial, Nov–Dec 2021: harvesting at 5-, 7- and 10-day intervals. Yield was highest at 5 days and lowest at 10 days (P<0.01), and blister blight rose with longer intervals | Shows that interval choice changes yield, and gives realistic bounds for the prediction target (5–10 days) |
| 2021 p185 | Survey of 550 smallholders: 76% of those short of labour report crop damage from delayed plucking rounds; 3 rounds/month is the most common practice | Consequence evidence and stakeholder need. Note: the rounds/month table repeats the numbers of the labour-scarcity table (100/330/116/4), so it may be a copy error. Check before citing |
| 2020 p166 | Manual harvesting at 7-day rounds vs mechanical at 21-day rounds; "mechanical plucking rounds were based on the growth of tea shoots" | Supports round length as a function of shoot growth |
| 2017 p197 | Plucker requirement depends on yield, plucking-round length, norm and plucker intake. Yield varies with region, weather, age, VP/seedling and pruning-cycle year | Problem statement and candidate features (pruning cycle) |
| 2020 p112, 2021 p116 | An automated weather station was installed at St Coombs Field 3B, recording T, RH, rainfall and sunshine from 12 Aug 2020. TRI also uses a weekly-weather logistic model (Peiris et al. 2012) for blister blight | Ask TRI for this sub-daily data. It is also a precedent for weekly weather aggregation |
| 2017 p162 | TRI climate–yield modelling: temperature has a stronger effect than rainfall | Feature justification and literature |
| 2020 p102 | Weekly green-leaf yield recorded in 6 plots (3 rain-fed, 3 irrigated) of TRI 2021 | Another weekly plot-level series to request |
| C/MET project: 2017 p167, 2018 p142, 2019 p164, 2020 p160, 2021 p158 | TRI maintains the 6 agro-met stations and sends monthly summaries to the Sri Lanka Tea Board | Name these stations in the data request (ask for daily records) |
| St Coombs crop & yield: 2017 p274, 2018 p253, 2019 p283, 2020 p273, 2021 p276 | Annual made tea: 2017 252,623 kg (1,771 kg/ha); 2018 267,792 (1,876); 2019 265,921 (1,866); 2020 230,422 (1,695); 2021 239,995 (1,811). Split by Upper/Lower vs Lamiliere | Annual context. St Coombs is the best place to ask for field-level, per-round plucking records |

## Limits
- Monthly totals are coarser than the 5–14-day plucking rounds being predicted. This data is suitable for **pretraining, seasonality analysis and a baseline**, not for supervised round-level training.
- 168 monthly harvest points across 4 sites is small. This fits the semi-/self-supervised framing: there is plenty of unlabelled weather data and only a few labels.
