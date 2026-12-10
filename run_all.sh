#!/usr/bin/env bash
# Rebuild every derived file and app/data/*.json in the right order.
# Step 0 (needs the Year Book PDF, not in the repo):
#   python pipeline/parse_yearbook.py Fly_Ash_Year_Book_2026.pdf data/derived/yearbook_2025_26_plants.csv
set -euo pipefail
python pipeline/validate_yearbook.py
python pipeline/parse_avenues_2425.py data/raw_text/cea_ash_report_2024_25.txt
python pipeline/parse_annex_coords.py data/raw_text/cea_ash_report_2024_25.txt data/derived/annex1_plants_2024_25.csv
python pipeline/join.py        # writes app/data/plants.json
python pipeline/national.py    # writes app/data/national.json
python eval/backtest_states.py # held-out state backtest; writes raked_cells.json
python pipeline/uncertainty.py # adds ranges to plants.json and national.json (needs the three above)
python pipeline/mass_balance.py
python eval/bunching.py
python eval/breach_eval.py
