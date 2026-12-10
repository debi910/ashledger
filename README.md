# AshLedger

**Live site: https://ashledger-ashen.vercel.app/** · **Demo video (2 min): https://youtu.be/D6Vl9GxmobU**

India says its coal plants used **101.32%** of the fly ash they made in FY 2025-26. That figure counts **70.0 million tonnes** of ash dumped into old mine pits, low-lying land and overburden dumps as "utilisation". Only **78.94%** went into products. AshLedger separates real reuse (cement, bricks, roads, concrete) from disposal, plant by plant, from the government's own data, and audits a plant's own monthly report with an open AI model.

| Headline | Value | Label |
|---|---|---|
| Ash reported as "utilised", FY 2025-26 | 101.32% | REAL (CEA Year Book 2026, Table 3.2) |
| Ash that went into products | 78.94% | REAL |
| Ash dumped but counted as used | 70.0 Mt | REAL |
| Fines plants skip because dumping counts as use | Rs 5,492 crore a year | ESTIMATE (plant by plant) |
| CO2 avoided if a quarter of dumped ash went into cement | 14.5 Mt a year | SCENARIO |
| Error on 17 held-out state charts | 5.4 points (best simple guess: 13.7) | REAL test |

## What is on the site
1. **Where the ash went:** every tonne reported as "used", with the dumped part dropping below ground level.
2. **Move the ash out of the pits:** a slider for redirecting dumped ash into cement, showing CO2 and fines.
3. **Every plant, two ways:** a map and ranking of 196 plants, official % vs product-reuse %, each with a 90% range.
4. **Tested against numbers it never saw:** the held-out backtest (below).
5. **Live audit:** upload a plant's monthly ash report PDF, or try the real NLC sample. An open model reads the numbers; our code classifies the rows and adds them up.
6. **Evidence:** bunching at exactly 100%, a mass balance, NASA satellite views of ash ponds from 2019 and 2026, and ash-dyke breaches.

Who it is for: pollution control boards choosing which plants to inspect, cement and brick makers looking for ash, and journalists checking a plant's headline figure.

## Quick start
```
pip install -r requirements.txt
./run_all.sh                 # rebuild every number from the committed source text
pytest -q tests              # 30 Python tests
node --test tests/*.mjs      # 5 tests for the live auditor (model mocked, no key)
cd app && python -m http.server   # the site, without the live auditor
```

## Repository layout
| Path | What it holds |
|---|---|
| `pipeline/` | Parsing CEA tables, joining plants, national figures, uncertainty ranges, mass balance |
| `eval/` | Held-out state backtest, bunching test, breach check |
| `agent/` | Command-line auditor agent (Groq or Claude) and report fetcher |
| `api/` | Vercel function for the live auditor, plus the shared audit rules (`_core.js`) |
| `app/` | The static site (`index.html`, `app.js`, `auditor.js`, `style.css`, `data/*.json`) |
| `data/` | Extracted source text, transcribed state pies, breach list, derived CSVs |
| `tests/` | pytest and node tests, all run in CI |

## Data (all public, CEA)
| Source | What we use | Label |
|---|---|---|
| CEA Fly Ash Year Book 2026 (FY 2025-26), Tables 5.x | plant-wise ash generated / utilised / % | REAL |
| CEA Fly Ash Year Book 2026, Table 3.2 | national avenue-wise utilisation | REAL |
| CEA Fly Ash report 2024-25, Annexure-1 | plant sector + latitude/longitude | REAL |
| CEA Fly Ash report 2024-25, Table 4.2 | state x sector top-3 avenues | used as PROXY for each plant's disposal share |

PDFs are not committed (size). Extracted text of the 2024-25 report is in `data/raw_text/`.

## Pipeline
One command, in the right order: `./run_all.sh` (step 0 needs `Fly_Ash_Year_Book_2026.pdf` in the repo root; without it the script reuses the committed CSV). The steps:
```
python pipeline/parse_yearbook.py Fly_Ash_Year_Book_2026.pdf data/derived/yearbook_2025_26_plants.csv
python pipeline/validate_yearbook.py
python pipeline/parse_avenues_2425.py
python pipeline/parse_annex_coords.py data/raw_text/cea_ash_report_2024_25.txt data/derived/annex1_plants_2024_25.csv
python pipeline/join.py   # -> app/data/plants.json
python pipeline/national.py
python eval/backtest_states.py
python pipeline/uncertainty.py   # adds calibrated 90% ranges to plants.json
python pipeline/mass_balance.py
python eval/bunching.py
python eval/breach_eval.py
```
Install: `pip install -r requirements.txt`.

Tests: `pytest -q tests` (30 tests: the backtest beats every baseline; state pies reproduce the national total; totals reconcile with every CEA state table; headline numbers; range order; product reuse never above official; coordinates inside India; fine and CO2 arithmetic; bunching; breach sources; auditor classification rules and arithmetic) and `node --test tests/*.mjs` (the website's audit rules match the Python ones; the Vercel function works with a mocked model). On each push, GitHub Actions rebuilds every output from the committed source text, fails if any output changes by a single byte, and then runs both test suites.

## Method and limits
- Product-reuse % = official % x (1 - disposal share). Disposal share = mine filling + low-lying area + overburden. CEA publishes only each state x sector group's top three uses (2024-25), so the rest of each group's mix is filled by a calibrated Monte Carlo (below). The app shows the median and a 90% range. It is a group average, not the plant's own mix.
- CEA's own Year Book calls mine filling "an important volume-based disposal option" and says the Fly Ash Mission treats mine and low-lying fill strictly as a last resort (Section 4.4).
- Source caveat: in Table 3.9, Export and Overburden dumps carry identical values (8.59 LMT) in every sector column, which looks like a duplicated row. We count Overburden as disposal and Export as unverified, so the national figure would move by at most 0.27 points.
- 11 plants commissioned recently are missing from the 2024-25 list. Their sector is set by hand in `pipeline/join.py` (`SECTOR_OVERRIDE`); they are listed under the map, not plotted.

## Headline numbers (REAL, CEA Year Book 2026 Tables 3.2 and 3.9)
| | Official | Product reuse only | Share of "utilised" ash that was dumped |
|---|---|---|---|
| India | 101.32% | 78.94% | 22.1% (700.35 LMT) |
| Central sector | 106.19% | 93.02% | 12.4% |
| State sector | 93.74% | 81.67% | 12.9% |
| Private sector | 102.97% | 59.14% | 42.6% |

`python pipeline/national.py` reproduces these.

## Scored under international standards (`python pipeline/national.py`)
| | India rule | EU-style recycling (WFD 2008/98/EC Art.3(17), backfilling excluded) | EU-style, roads and embankments also counted as fill |
|---|---|---|---|
| India | 101.32% | 78.12% | 47.57% |

The roads column is a sensitivity check: road embankments are partly structural fill. We dropped a US EPA column after review, because its beneficial-use test is a case-by-case judgement, not a fixed list.

## Forensic tests
- **Bunching at 100%** (`python eval/bunching.py`): excess-mass estimator (Chetty, Friedman, Olsen & Pistaferri 2011, QJE; Kleven 2016, Annu. Rev. Econ.), as used by Ghanem & Zhang (2014, JEEM 68(2)) on Chinese air-quality reports. 51 plants fall in 99-101% where a smooth fit expects 4.2 (excess 46.8, 95% bootstrap CI 34.7-59.3). 35 plants report exactly 100.00%, where 0.02 are expected. A pile-up shows plants reporting to the 100% target (rounding, a reporting convention, or managing to the number); it cannot say which.
- Robustness: 15 fits (polynomial degree 3-7 x windows 99-101, 98-102, 97-103) all give 4.7x or more. A Cattaneo-Jansson-Ma (2020) density test finds no jump just above 100% (p = 0.60): this is heaping at exactly 100%, not sorting over the line.
- **Calibrated ranges** (`python pipeline/uncertainty.py`): the unpublished remainder of each group's uses is split by Monte Carlo (10,000 draws), calibrated so plant disposal sums to the exact national 700.35 LMT. Each plant gets a median and 90% range for product-reuse %. Cell means are raked to the FY 2025-26 state and sector totals first.
- **Mass balance** (`python pipeline/mass_balance.py`): ash reported / coal burned per state x sector against CEA's own 35-50% coal-ash range. Most low ratios are explained by imported coal (coastal plants) or lignite; the app says which applies. The rest could be under-reported ash, which would inflate utilisation.

## The loophole bill and the cement lever
- India's ash notification (MoEFCC, 31 Dec 2021) charges Rs 1,000 per tonne of unutilised ash but counts low-lying land and mine filling as utilisation. Summed plant by plant, fine exposure on official numbers is Rs 3,317 crore a year; if dumping did not count it is Rs 8,809 crore (Monte Carlo median, 90% range 8,626-9,001). The difference, **Rs 5,492 crore a year**, is the app's headline. Exposure, not a bill: the rule uses a 3-year cycle and separate legacy-ash terms.
- Each tonne of dumped ash moved into blended cement displaces about a tonne of clinker, avoiding 0.83 t CO2 (NITI Aayog, Roadmap for Cement Sector Decarbonisation, 2026, p.5). The app's headline is 25% of dumped ash redirected: 14.5 Mt CO2 a year. All 700 LMT would be 58 Mt CO2: a ceiling, since PPC caps fly ash at 35% and distance strands some ash.

## Backtest on held-out numbers (`python eval/backtest_states.py`)
The Year Book's state pages each carry a pie chart of where that state's ash went in FY 2025-26 (Figures 5.2-5.34). We transcribed all 17 (`data/curated/state_avenues_2025_26.csv`, with figure and page); they imply 701.3 LMT dumped nationally vs 700.35 in Table 3.2. Our estimate is built from the previous year's report, so the pies are a fair test.

| How each state's dumping share is guessed | Weighted mean abs. error | Spearman across 17 states |
|---|---|---|
| **AshLedger** (2024-25 state x sector mix, calibrated remainder) | **5.4 pp** | **0.88** |
| Sector average, same year (Table 3.9) | 13.7 pp | 0.53 |
| National average, 22% | 15.7 pp | 0.22 |
| Only ash above 100% was dumped (trust the official %) | 19.9 pp | -0.46 |

Error reduction vs the best baseline: 8.1 pp (95% bootstrap over states 2.4-14.8). Limits: this tests states, not plants (no plant-level ground truth exists); for dumped volume, plant size ranks the big states as well as we do. A raked estimator (iterative proportional fitting, Deming & Stephan 1940) is then fitted to all 17 state pies and 3 sector totals and used for the app's plant figures. It is not scored: a leave-one-state-out test of it leaks through the accounting identity (sector totals minus 16 states give the 17th).

## Baseline check (`python eval/breach_eval.py`)
Seven ash-dyke breaches with public reports (2017-2023, `data/curated/ash_dyke_breaches.csv`, each with a source link). Rank of each breach plant among 196 plants (100 = flagged first):

| Signal | Mean rank | Breach plants in top quarter |
|---|---|---|
| Low official % (baseline) | 55 | 3/7 |
| Ash not reused this year (ours) | 82 | 6/7 |
| Plant size alone (second baseline) | 88 | 6/7 |

Our signal beats the official % but not plant size, so we do not claim it predicts breaches. Small n, and the dates do not line up with the FY 2025-26 data.

## Auditor agent (`agent/audit_agent.py`)
Every coal plant must publish a monthly ash utilisation form (MoEFCC notification, 31 Dec 2021). These forms are hard to parse: rotated headers, merged cells, scanned letters. The agent gives Claude (claude-opus-5-5, SDK tool runner) the PDF and six tools: `find_plant` and `set_plant` match the station to its Year Book row; `record_generation`, `record_use` and `record_reported_total` log each figure with its page and row label; `compute_audit` does the arithmetic. **Classification and arithmetic are code, not model judgement** (`RULES` in the script, pinned by `tests/test_agent_rules.py`): each row is product, disposal, unverified, or not a use (ash re-burned as boiler bed material, stored, or sent to a pond). The audit flags rows that don't add up, disposal counted as use, and non-uses counted as use.

Two providers, same tools and same code-side audit: **Groq free tier** (`qwen/qwen3.8-27b`, vision + tool use; default) or **Claude** (`claude-opus-5-5`). Keys come from your shell (`GROQ_API_KEY`, or `ant auth login` / `ANTHROPIC_API_KEY`), never the repo. Free-tier care: SDK retries with backoff on 429s and timeouts, a pause between turns, 30 s between reports, 3 page images max per report, and already-audited reports are skipped.

Run: `python agent/fetch_reports.py` (downloads 9 published reports, one request every 3 s), then `python agent/audit_agent.py data/reports/*.pdf`. Output goes to `data/audits/`.

## Live auditor on the website (`api/audit.js`, Vercel)
Live: https://ashledger-ashen.vercel.app/

The same audit runs on the site: drop a plant's ash report PDF in the "Live audit" section, or press the sample button (NLC TPS-II Expansion, March 2026). The browser reads the PDF with pdf.js (vendored) and sends at most 12,000 characters of text and two page images. The Vercel function asks Groq (`qwen/qwen3.8-27b`) for one JSON extraction; **`api/_core.js` then classifies rows, adds them up, raises flags and matches the plant to its Year Book row** (same rules as the Python agent, checked by `tests/core.test.mjs`).

Free-tier care: one model call per report (fits the 8K tokens-a-minute limit), 6 audits per visitor per hour, at least 6 s between Groq calls, one retry after `retry-after` on a 429, a 45 s timeout, and identical uploads served from cache. Files are not stored.

Deploy: import the repo at vercel.com/new, framework preset "Other", no build command, output directory `app` (set by `vercel.json`). Add the environment variable `GROQ_API_KEY` (from console.groq.com) under Settings, Environment Variables, then deploy. Without the key the rest of the site works and the auditor says it is unavailable.

## App and deployment
Static site in `app/` with no build step. Leaflet, pdf.js and the fonts are vendored. The map's background tiles are OpenStreetMap (greyed); satellite images load live from NASA GIBS. Hosting is on Vercel (see the live auditor section). The site also runs on any static host, but the live auditor then says it is unavailable.

No secrets are in the repo. The only key, `GROQ_API_KEY`, lives in Vercel's environment settings.

## Credits and licences
Data: Central Electricity Authority (Fly Ash Year Book 2026; 2024-25 report), NASA GIBS (HLS imagery), NLC India Ltd (public ash disclosure), and NITI Aayog. Map data: © OpenStreetMap contributors. Libraries: Leaflet (BSD-2), pdf.js (Apache-2.0), and the Inter and Space Grotesk fonts (SIL OFL). Licence files are in `app/vendor/`. Built for Green Shift Hacks 2026.
