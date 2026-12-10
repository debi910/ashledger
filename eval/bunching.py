"""Bunching test: do plants pile up at exactly 100% reported ash utilisation?

Method: excess-mass bunching estimator (Chetty, Friedman, Olsen & Pistaferri 2011, QJE; Kleven 2016,
Annual Review of Economics), as used to detect threshold manipulation in environmental reporting by
Ghanem & Zhang (2014, JEEM 68(2):203-225).
1. Histogram plant utilisation % in 1-pp bins over [50, 150).
2. Fit a degree-5 polynomial to bin counts, excluding the window [99, 101).
3. Counterfactual count in the window = polynomial prediction. Excess mass = observed - counterfactual.
4. 95% CI by bootstrapping plants (2,000 resamples).
Also an exact-value test: expected number of plants in [99.995, 100.005) under the smooth counterfactual.
Usage: python eval/bunching.py  -> app/data/bunching.json
"""
import json
import numpy as np

d = json.load(open('app/data/plants.json'))
x = np.array([p['official_pct'] for p in d])
LO, HI, W0, W1, DEG = 50, 150, 99, 101, 5
edges = np.arange(LO, HI + 1, 1.0)
mid = edges[:-1] + 0.5
win = (mid >= W0) & (mid < W1)

def estimate(v, deg=DEG, w0=W0, w1=W1):
    win = (mid >= w0) & (mid < w1)
    c, _ = np.histogram(v, edges)
    coef = np.polyfit(mid[~win] - 100, c[~win], deg)
    cf = np.clip(np.polyval(coef, mid - 100), 0, None)
    obs_w, cf_w = c[win].sum(), cf[win].sum()
    dens100 = cf[(mid > 99) & (mid < 101)].mean()  # plants per 1 pp near 100
    return c, cf, obs_w, cf_w, dens100

c, cf, obs_w, cf_w, dens = estimate(x)
rng = np.random.default_rng(42)
boot = []
for _ in range(2000):
    _, _, o, f, _ = estimate(rng.choice(x, len(x), replace=True))
    boot.append(o - f)
lo, hi = np.percentile(boot, [2.5, 97.5])
exact = int(np.sum(np.abs(x - 100) < 0.005))
exp_exact = dens * 0.01
out = dict(n=len(x), window=[W0, W1], observed_in_window=int(obs_w), counterfactual_in_window=round(float(cf_w), 2),
           excess=round(float(obs_w - cf_w), 2), excess_ci95=[round(float(lo), 2), round(float(hi), 2)],
           ratio=round(float(obs_w / cf_w), 1) if cf_w > 0 else None,
           exact_100=exact, expected_exact_100=round(float(exp_exact), 3),
           exact_100_plants=sorted([p['plant'] for p in d if abs(p['official_pct'] - 100) < 0.005]),
           hist=dict(bins=mid.tolist(), observed=c.tolist(), counterfactual=[round(float(v), 3) for v in cf]),
           method='Excess-mass bunching estimator (Chetty et al. 2011; Kleven 2016), polynomial degree 5, 1-pp bins, window [99,101), bootstrap 2000.')
# Robustness: vary polynomial degree and window
rob = []
for deg in (3, 4, 5, 6, 7):
    for w0, w1 in ((99, 101), (98, 102), (97, 103)):
        _, _, o, f, _ = estimate(x, deg, w0, w1)
        rob.append(dict(degree=deg, window=[w0, w1], observed=int(o), counterfactual=round(float(f), 2), ratio=round(float(o / f), 1) if f > 0 else None))
out['robustness'] = rob
out['robust_min_ratio'] = min(r['ratio'] for r in rob if r['ratio'])
# Exact-value test: P(count >= observed) under Poisson(expected)
from math import exp, factorial
lam = exp_exact
out['exact_100_poisson_p'] = float(f"{1 - sum(exp(-lam) * lam**k / factorial(k) for k in range(exact)):.3g}") if exact < 150 else 0.0
out['exact_100_poisson_log10p'] = round(float(exact * np.log10(lam) - np.log10(float(factorial(exact)))), 1)  # leading term
# Cattaneo, Jansson & Ma (2020) density discontinuity test at 100 (rddensity package)
try:
    from rddensity import rddensity
    r = rddensity(X=x, c=100)
    out['cjm_t'], out['cjm_p'] = round(float(r.test['t_jk']), 3), round(float(r.test['p_jk']), 3)
except Exception as e:  # optional dependency
    out['cjm_error'] = str(e)
json.dump(out, open('app/data/bunching.json', 'w'), indent=1)
print({k: out[k] for k in ['robust_min_ratio', 'exact_100_poisson_log10p', 'cjm_p', 'observed_in_window', 'counterfactual_in_window', 'excess', 'excess_ci95', 'ratio', 'exact_100', 'expected_exact_100']})
print('below 50 or >=150 excluded from fit:', int(np.sum((x < LO) | (x >= HI))))
