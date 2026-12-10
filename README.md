# AshLedger

India says its coal plants used **101.32%** of the fly ash they made in FY 2025-26. That figure counts ash dumped into mine voids and low-lying land as "utilisation". AshLedger separates real reuse (cement, bricks, roads, concrete) from disposal, plant by plant, from the government's own data.

## Data (all public, CEA)
| Source | What we use | Label |
|---|---|---|
| CEA Fly Ash Year Book 2026 (FY 2025-26), Tables 5.x | plant-wise ash generated / utilised / % | REAL |
| CEA Fly Ash Year Book 2026, Table 3.2 | national avenue-wise utilisation | REAL |
| CEA Fly Ash report 2024-25, Annexure-1 | plant sector + latitude/longitude | REAL |
| CEA Fly Ash report 2024-25, Table 4.2 | state x sector top-3 avenues | used as PROXY for each plant's disposal share |

PDFs are not committed (size). Extracted text of the 2024-25 report is in `data/raw_text/`.

## Pipeline
```
python pipeline/parse_yearbook.py Fly_Ash_Year_Book_2026.pdf data/derived/yearbook_2025_26_plants.csv
python pipeline/validate_yearbook.py
python pipeline/parse_avenues_2425.py
python pipeline/parse_annex_coords.py data/raw_text/cea_ash_report_2024_25.txt data/derived/annex1_plants_2024_25.csv
python pipeline/join.py   # -> app/data/plants.json
python pipeline/national.py
python pipeline/uncertainty.py   # adds calibrated 90% ranges to plants.json
python pipeline/mass_balance.py
python eval/bunching.py
python eval/breach_eval.py
```
Install: `pip install -r requirements.txt`.

## Method and limits
- honest % = official % x (1 - disposal share). Disposal share = mine filling + low-lying area + overburden within the plant's state x sector top-3 avenues (2024-25). Only the top three avenues are published, so this is a lower bound, and it is a group average, not the plant's own mix.
- 11 plants commissioned recently are missing from the 2024-25 coordinate list and are shown in a list, not on the map.

## Headline numbers (REAL, CEA Year Book 2026 Tables 3.2 and 3.9)
| | Official | Honest (product reuse only) | Share of "utilised" ash that was dumped |
|---|---|---|---|
| India | 101.32% | 78.94% | 22.1% (700.35 LMT) |
| Central sector | 106.19% | 93.02% | 12.4% |
| State sector | 93.74% | 81.67% | 12.9% |
| Private sector | 102.97% | 59.14% | 42.6% |

`python pipeline/national.py` reproduces these.

## Scored under international standards (`python pipeline/national.py`)
| | India rule | EU recycling (WFD 2008/98/EC Art.3(17)) | US EPA beneficial use (40 CFR 257.53) |
|---|---|---|---|
| India | 101.32% | 78.12% | 78.12% |
| Private sector | 102.97% | 58.76% | 58.76% |

## Forensic tests
- **Bunching at 100%** (`python eval/bunching.py`): excess-mass estimator (Chetty, Friedman, Olsen & Pistaferri 2011, QJE; Kleven 2016, Annu. Rev. Econ.), as used by Ghanem & Zhang (2014, JEEM 68(2)) on Chinese air-quality reports. 51 plants fall in 99-101% where a smooth fit expects 4.2 (excess 46.8, 95% bootstrap CI 34.7-59.3). 35 plants report exactly 100.00%, where 0.02 are expected. A pile-up shows rounding, a reporting convention or manipulation; it cannot say which.
- Robustness: 15 fits (polynomial degree 3-7 x windows 99-101, 98-102, 97-103) all give 4.7x or more. A Cattaneo-Jansson-Ma (2020) density test finds no jump just above 100% (p = 0.60): this is heaping at exactly 100%, not sorting over the line. Poisson chance of 35 exact-100% reports: p < 1e-90.
- **Calibrated ranges** (`python pipeline/uncertainty.py`): the unpublished remainder of each group's uses is split by Monte Carlo (10,000 draws), calibrated so plant disposal sums to the exact national 700.35 LMT. Each plant gets a 90% range for honest %.
- **Mass balance** (`python pipeline/mass_balance.py`): ash reported / coal burned per state x sector against CEA's own 35-50% coal-ash range. Low ratios in groups without lignite suggest under-reported ash (which inflates utilisation) or imported coal.

## The loophole bill and the cement lever
- India's ash notification (MoEFCC, 31 Dec 2021) charges Rs 1,000 per tonne of unutilised ash but counts low-lying land and mine filling as utilisation. If dumping did not count, India's plants would face up to **Rs 6,591 crore a year** in fine exposure (659.06 LMT x Rs 1,000/t). Exposure, not a bill: the rule uses a 3-year cycle and separate legacy-ash terms.
- Each tonne of dumped ash moved into blended cement displaces about a tonne of clinker, avoiding 0.83 t CO2 (NITI Aayog, Roadmap for Cement Sector Decarbonisation, 2026, p.5). All 700 LMT would be 58 Mt CO2: an upper bound, since PPC caps fly ash at 35% and distance strands some ash.

## Baseline check (`python eval/breach_eval.py`)
Seven ash-dyke breaches with public reports (2017-2023, `data/curated/ash_dyke_breaches.csv`, each with a source link). Rank of each breach plant among 196 plants (100 = flagged first):

| Signal | Mean rank | Breach plants in top quarter |
|---|---|---|
| Low official % (baseline) | 55 | 3/7 |
| Ash not reused this year (ours) | 82 | 6/7 |
| Plant size alone (second baseline) | 88 | 6/7 |

Our signal beats the official % but not plant size, so we do not claim it predicts breaches. Small n, and the dates do not line up with the FY 2025-26 data.

## App
Static site in `app/` (Leaflet vendored, no build step, no keys). Run locally: `cd app && python -m http.server`. Deploy: drag the `app` folder onto Netlify Drop, or serve it with GitHub Pages.
