"""Backtest: predict each state's FY 2025-26 disposal (mine + low-lying + overburden) and score against the
state pie charts in the CEA Year Book 2026 (Figures 5.2-5.34), which no estimate below was fitted to.

Ground truth (REAL): data/curated/state_avenues_2025_26.csv, transcribed from the 17 state pies (whole %).
Check: the pies imply 701.3 LMT national disposal vs 700.35 in Table 3.2.

Estimators (each predicts disposal LMT per state):
  B1 national   - every plant dumps the national share (22.09%, Table 3.2)
  B2 sector     - every plant dumps its sector's share (Table 3.9, same year)
  B3 over-100   - only ash reported above 100% was dumped: max(0, used - generated)
  M1 ours-v1    - last year's (2024-25) state x sector top-3 mix, remainder calibrated (pipeline/uncertainty.py mean)
Not scored: the raked estimator (M1 raked to this year's 3 sector totals and 17 state totals, iterative
proportional fitting, Deming & Stephan 1940). A leave-one-state-out test of it leaks: the sector totals minus the
other 16 states pin down the held-out state almost exactly (0.4 pp error), so that number would be meaningless.
We use the raked cells for the app's plant estimates because they agree with every published total, not because
they were tested.
Metrics: utilisation-weighted mean absolute error of the state disposal share (pp), total absolute error (LMT),
Spearman rank correlation across states.
Writes app/data/backtest.json. Also writes app/data/raked_cells.json (raked disposal share per state x sector) for pipeline/uncertainty.py.
"""
import csv, json
import numpy as np

plants = json.load(open('app/data/plants.json'))
nat = json.load(open('app/data/national.json'))
truth_rows = list(csv.DictReader(open('data/curated/state_avenues_2025_26.csv')))
truth_share = {r['state']: (int(r['mine']) + int(r['low_lying']) + int(r['ob_dumps'])) / 100 for r in truth_rows}
states = [r['state'] for r in truth_rows]
sectors = ['Central', 'State', 'Private']
sec_share = {s['sector']: s['disposal_share'] for s in nat['sectors']}
sec_disp = {s['sector']: s['disposal_lmt'] for s in nat['sectors']}

# remainder calibration factor, same as pipeline/uncertainty.py
util = np.array([p['ash_util_lmt'] for p in plants]); gen = np.array([p['ash_gen_lmt'] for p in plants])
dmin = np.array([p['disposal_share'] for p in plants])
rem = np.array([max(0.0, 100 - sum(v for _, v in p['avenues'])) / 100 if p['avenues'] else 0.0 for p in plants])
f = float(np.clip((nat['disposal_lmt'] - (util * dmin).sum()) / (util * rem).sum(), 0.01, 0.99))
prior = dmin + f * rem  # M1 expected disposal share per plant

U = {(s, c): 0.0 for s in states for c in sectors}; X0 = dict.fromkeys(U, 0.0)
for i, p in enumerate(plants):
    U[(p['state'], p['sector'])] += util[i]; X0[(p['state'], p['sector'])] += util[i] * prior[i]
Us = {s: sum(U[(s, c)] for c in sectors) for s in states}
truth_lmt = {s: Us[s] * truth_share[s] for s in states}

def rake(x0, keep_states, iters=500):
    x = dict(x0)
    for _ in range(iters):
        for c in sectors:  # sector margins (Table 3.9)
            tot = sum(x[(s, c)] for s in states)
            if tot > 0:
                for s in states: x[(s, c)] *= sec_disp[c] / tot
        for s in keep_states:  # state margins (pies), held-out state excluded
            tot = sum(x[(s, c)] for c in sectors)
            if tot > 0:
                for c in sectors: x[(s, c)] *= truth_lmt[s] / tot
        for k in x: x[k] = min(x[k], U[k])  # a cell cannot dump more than it used
    return x

pred = {m: {} for m in ['B1 national', 'B2 sector', 'B3 over-100', 'M1 ours-v1']}
for s in states:
    idx = [i for i, p in enumerate(plants) if p['state'] == s]
    pred['B1 national'][s] = Us[s] * nat['disposal_share']
    pred['B2 sector'][s] = sum(util[i] * sec_share[plants[i]['sector']] for i in idx)
    pred['B3 over-100'][s] = sum(max(0.0, util[i] - gen[i]) for i in idx)
    pred['M1 ours-v1'][s] = sum(util[i] * prior[i] for i in idx)

def spearman(a, b):
    ra = np.argsort(np.argsort(a)); rb = np.argsort(np.argsort(b))
    return float(np.corrcoef(ra, rb)[0, 1])

w = np.array([Us[s] for s in states]); t = np.array([truth_share[s] for s in states])
res = []
for m, d in pred.items():
    ps = np.array([d[s] / Us[s] for s in states])
    res.append(dict(method=m, wmae_pp=round(float((np.abs(ps - t) * w).sum() / w.sum() * 100), 2),
                    abs_err_lmt=round(float(sum(abs(d[s] - truth_lmt[s]) for s in states)), 1),
                    spearman=round(spearman(ps, t), 2)))
# bootstrap over states: how sure is the gap between our estimate and the best baseline (sector average)?
rng = np.random.default_rng(2026)
pm1 = np.array([pred['M1 ours-v1'][s] / Us[s] for s in states]); pb2 = np.array([pred['B2 sector'][s] / Us[s] for s in states])
diffs = []
for _ in range(5000):
    k = rng.integers(0, len(states), len(states))
    diffs.append(((np.abs(pb2[k] - t[k]) - np.abs(pm1[k] - t[k])) * w[k]).sum() / w[k].sum() * 100)
gap_ci = [round(float(x), 2) for x in np.percentile(diffs, [2.5, 50, 97.5])]
print('error reduction vs sector baseline, pp [2.5, 50, 97.5]:', gap_ci)
for r in res: print(r)
per_state = [dict(state=s, truth_pct=round(truth_share[s] * 100, 1), util_lmt=round(Us[s], 2),
                  **{m: round(pred[m][s] / Us[s] * 100, 1) for m in pred}) for s in states]
xa = rake(X0, states)
cells = {f'{s}|{c}': dict(raked=round(xa[(s, c)] / U[(s, c)], 4), prior=round(X0[(s, c)] / U[(s, c)], 4)) for (s, c) in U if U[(s, c)] > 0}
print('raked fit: max state error LMT', round(max(abs(sum(xa[(s, c)] for c in sectors) - truth_lmt[s]) for s in states), 3),
      '| max sector error LMT', round(max(abs(sum(xa[(s, c)] for s in states) - sec_disp[c]) for c in sectors), 3))
json.dump(dict(metrics=res, gap_vs_sector_pp_ci95=gap_ci, per_state=per_state, remainder_f=round(f, 3),
               pie_check_lmt=round(sum(truth_lmt.values()), 1),
               note='Ground truth: CEA Year Book 2026 state pies (Figures 5.2-5.34), whole percentages. No estimate was fitted to them.'),
          open('app/data/backtest.json', 'w'), indent=1)
json.dump(cells, open('app/data/raked_cells.json', 'w'), indent=0)
