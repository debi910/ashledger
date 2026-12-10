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
```

## Method and limits
- honest % = official % x (1 - disposal share). Disposal share = mine filling + low-lying area + overburden within the plant's state x sector top-3 avenues (2024-25). Only the top three avenues are published, so this is a lower bound, and it is a group average, not the plant's own mix.
- 11 plants commissioned recently are missing from the 2024-25 coordinate list and are shown in a list, not on the map.
