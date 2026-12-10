# Changelog

## 2026-12-10 (IST)
- Parse CEA Fly Ash Year Book 2026 (FY 2025-26) plant tables: 196 plants. All 16 state tables reconcile with the report's Grand Totals (3129.26 vs 3129.19 LMT generated; 101.32% utilisation).
- Parse CEA 2024-25 report Annexure-1 (189 plants: sector, coordinates) and Table 4.2 (state x sector top-3 utilisation avenues).
- Join the two: 185 of 196 plants matched to coordinates (11 newer plants are not in Annexure-1).
- First "honest utilisation" estimate per plant: official % x (1 - disposal share), disposal = mine filling + low-lying land + overburden (PROXY from state x sector avenues, lower bound).
- National and sector honest utilisation from Tables 3.2 and 3.9: 101.32% official vs 78.94% honest; private sector 59.14%.
- Breach baseline check: 7 sourced breaches; our score beats official % but ties plant size. Reported as such.
- Static web app: map with Official/Honest toggle, plant cards with REAL/PROXY labels, ranking table, plant disclosure scorer (NLC TPS-II Expansion March 2026 sample), breach panel, method and sources.
- Add the loophole bill: fine exposure at the 2021 ash rule's Rs 1,000/t if dumping did not count as use. India Rs 6,591 crore a year (private sector Rs 3,984 crore). Per plant: official vs honest fine exposure (PROXY).
- Add the cement lever: slider moves dumped ash into blended cement; CO2 avoided at 0.83 t per t clinker (NITI Aayog 2026, p.5). Labelled SIMULATED; upper bound 58 Mt CO2.
- Shrink breach panel to a side check; state plainly that plant size explains it as well.
