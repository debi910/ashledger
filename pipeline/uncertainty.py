"""Calibrated Monte Carlo ranges for each plant's honest utilisation.

What we do not know per plant: how much of the uses CEA leaves out of its top-3 table (the 'remainder')
is disposal. Lower bound: none of it (our point estimate). Upper bound: all of it.
Calibration: the national FY 2025-26 disposal total is known exactly (700.35 LMT, Year Book Table 3.2).
We pick the mean disposal fraction of the remainder, f, so the plant-level sum matches that total, then draw
each plant's fraction from Beta(2f, 2(1-f)) (wide: mean f, a+b=2) to spread the uncertainty.
Output: honest_p05 / honest_p50 / honest_p95 per plant, plus the calibration check.
Not covered: plant-to-group differences (CEA does not publish plant avenue data) and year-to-year drift.
Usage: python pipeline/uncertainty.py   (run after join.py, national.py and eval/backtest_states.py)
"""
import json
import numpy as np

P = 'app/data/plants.json'
d = json.load(open(P))
nat = json.load(open('app/data/national.json'))
util = np.array([p['ash_util_lmt'] for p in d])
gen = np.array([p['ash_gen_lmt'] for p in d])
dmin = np.array([p['disposal_share'] for p in d])
rem = np.array([max(0.0, 100 - sum(v for _, v in p['avenues'])) / 100 if p['avenues'] else 0.0 for p in d])

f = (nat['disposal_lmt'] - (util * dmin).sum()) / (util * rem).sum()
f = float(np.clip(f, 0.01, 0.99))
rng = np.random.default_rng(2026)
N = 10000
frac = rng.beta(2 * f, 2 * (1 - f), size=(N, len(d)))
disp = dmin + frac * rem
# Rake to this year's published totals: scale each state x sector cell so its expected disposal matches the
# raked cell share from eval/backtest_states.py (fits all 17 state pies and 3 sector totals of FY 2025-26).
cells = json.load(open('app/data/raked_cells.json'))
k = np.array([(lambda c: c['raked'] / c['prior'] if c and c['prior'] > 0 else 1.0)(cells.get(f"{p['state']}|{p['sector']}")) for p in d])
disp = np.clip(disp * k, 0, 1)
honest = np.where(gen > 0, util * (1 - disp) / np.where(gen > 0, gen, 1) * 100, 0)  # same util/gen basis for all draws
# CEA's printed % and util/gen differ by up to ~0.05 pp from rounding; never show reuse above the printed official %.
honest = np.minimum(honest, np.array([p['official_pct'] for p in d]))
tot = (util * disp).sum(axis=1)
# Plant-level fine exposure (Rs crore) at Rs 1,000/t on ash not put to product reuse; no netting across plants.
unused = np.clip(gen - util * (1 - disp), 0, None)  # LMT per plant per draw
fine = unused * 10  # 1 LMT x Rs 1000/t = Rs 10 crore
fine_tot = fine.sum(axis=1)
fine_p50 = np.percentile(fine, 50, axis=0)
p05, p50, p95 = np.percentile(honest, [5, 50, 95], axis=0)
for i, p in enumerate(d):
    p['honest_p05'], p['honest_p50'], p['honest_p95'] = round(float(p05[i]), 2), round(float(p50[i]), 2), round(float(p95[i]), 2)
    p['fine_cr_p50'] = round(float(fine_p50[i]), 1)
json.dump(d, open(P, 'w'), indent=0)
cal = dict(remainder_disposal_fraction=round(f, 3), draws=N,
           national_disposal_sim_lmt=[round(float(x), 1) for x in np.percentile(tot, [5, 50, 95])],
           national_disposal_real_lmt=nat['disposal_lmt'],
           point_estimate_sum_lmt=round(float((util * dmin).sum()), 2),
           plant_fine_cr=[round(float(x)) for x in np.percentile(fine_tot, [5, 50, 95])],
           plant_fine_cr_official_basis=round(float(sum(max(0.0, p['ash_gen_lmt'] - p['ash_util_lmt']) * 10 for p in d))),
           note='Ranges assume each plant matches its state x sector group average; plant-to-group differences are not modelled.',
           mean_interval_width_pp=round(float((p95 - p05)[gen > 0].mean()), 2))
nat['uncertainty'] = cal
json.dump(nat, open('app/data/national.json', 'w'), indent=1)
print(cal)
