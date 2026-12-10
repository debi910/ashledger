# Changelog

## 2026-12-11 (IST), early: live auditor
- "Live audit" section: upload a plant's ash report PDF, or try the NLC TPS-II Expansion March 2026 sample. PDF read in the browser (pdf.js vendored).
- Vercel function api/audit.js: one Groq extraction call (qwen/qwen3.8-27b, free tier), key from a Vercel environment variable; rate limit 6 per visitor per hour, 6 s spacing, retry-after on 429, cache.
- api/_core.js: JS port of the audit rules, sums, flags and Year Book plant matching. "Ash pond" rows now count as not a use in both versions.
- CI runs the node tests (mocked model, no key).
- Map tiles moved from CARTO (now needs an API key) to OpenStreetMap, greyed.
- README rewritten: live link, headline table, site tour, quick start, repository layout, credits.
- Live on Vercel; first real audit of the NLC sample matched the PDF row for row. When a period has no ash-generated figure, show the product share of reported use instead of blank percentages.

## 2026-12-10 (IST), night: redesign
- New visual system: Space Grotesk + Inter (vendored, OFL), white ground, ink, signal green for product reuse, red for dumping; sticky section nav with reading progress.
- Hero picture: every tonne reported as used, by avenue; the dumped part drops below ground into a pit (toggle As reported / Where it went).
- Lever meters, animated backtest dumbbell chart and error bars, count-up figures. Motion is transform-only and off under prefers-reduced-motion; scripts deferred, two fonts preloaded.

## 2026-12-10 (IST), evening: held-out backtest
- Transcribe the 17 FY 2025-26 state avenue pies from the Year Book (Figures 5.2-5.34); they reproduce the national disposal total (701.3 vs 700.35 LMT).
- Backtest (eval/backtest_states.py): our estimate misses each state's real dumping share by 5.4 pp vs 13.7 (sector average), 15.7 (national average) and 19.9 (trust the official %); Spearman 0.88 vs 0.53, 0.22, -0.46. Bootstrap gap vs best baseline 2.4-14.8 pp.
- Rake plant estimates to all 17 state pies and 3 sector totals (IPF). Leave-one-state-out score for the raked model dropped as leaky.
- Plant-level fine headline moves from Rs 5,306 to Rs 5,492 crore a year (90% range of the total 8,626-9,001 vs 3,317 official basis).
- App: new "Tested against numbers it never saw" section.
- Auditor agent (agent/audit_agent.py): Claude reads a plant's monthly ash report PDF; tools log each figure with page and row; code classifies and checks arithmetic. 11 rule tests.

## 2026-12-10 (IST), after independent review
- Three reviews (industry expert, software engineer, hackathon judge). Fixes below.
- Rename "honest %" to "Product-reuse %" and quote CEA's own Section 4.4 on mine filling.
- Fines now summed plant by plant: Rs 3,317 crore official basis vs Rs 8,623 crore if dumping did not count (90% range 8,471-8,783); headline difference Rs 5,306 crore. CO2 headline set at 25% redirected (14.5 Mt); 58 Mt kept as a ceiling.
- Fix the sector of 11 unmatched plants (SECTOR_OVERRIDE) and the two Sembcorp units' match.
- Plants show the Monte Carlo median with a 90% range; breach ranks use average ties; Poisson p-value removed (it overstated significance).
- run_all.sh runs the pipeline in the right order.
- Standards table: drop the US EPA column, add a roads-as-fill sensitivity (47.57%).
- Mass balance explains low ratios by imported coal or lignite where that applies; bunching reframed as reporting to the 100% target.
- App restructured: who uses it, the cement lever near the top, evidence folded into sections, Mt units, keyboard-accessible table rows, escaped text, phone layout with no sideways scroll.
- README notes the possible duplicate Export/Overburden row in Table 3.9.
- Add a pytest suite (15 checks) and GitHub Actions CI that rebuilds all outputs and checks they reproduce byte for byte. The tests caught 2 plants where the estimate sat 0.05 pp above the official % (CEA rounding); capped at the official %.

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
- Standards re-score: India 101.32% under its own rule is 78.12% under the EU WFD recycling definition and US EPA 40 CFR 257.53 beneficial use; private sector 58.76%. Plants below the rule's 80% floor: 35 official -> 80 honest.
- Forensic test 1 (eval/bunching.py): excess-mass bunching estimator (Chetty et al. 2011; Kleven 2016; Ghanem & Zhang 2014). 51 plants in 99-101% vs 4.2 expected (12x; excess 46.8, 95% CI 34.7-59.3). 35 plants report exactly 100.00% vs 0.02 expected; 29 of them private.
- Forensic test 2 (pipeline/mass_balance.py): ash generated / coal burned by state x sector against CEA's own 35-50% ash range. Flags domestic-coal groups below 35% (e.g. Punjab State 28.7% at 204.67% utilisation) and two groups above 50% (Tamil Nadu State 60.5%).
- Bunching robustness (15 specifications, min 4.7x), Poisson exact-value test (p < 1e-90), Cattaneo-Jansson-Ma density test (p = 0.60: heaping, not sorting).
- Calibrated Monte Carlo (pipeline/uncertainty.py): 90% range for every plant's honest %, calibrated to the national disposal total.
- requirements.txt.
