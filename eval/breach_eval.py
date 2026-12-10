"""Baseline check: do plants with past ash-dyke breaches look riskier under
(a) the official utilisation % (baseline: lower % = more ash left over), or
(b) AshLedger's unreused ash this year (gen - utilised*(1-disposal share)), in LMT?
Reports each breach plant's percentile rank among all 196 plants (100 = flagged as most at risk).
Caveats: n=7, breaches are 2017-2023 while ash data is FY 2025-26, so this is illustrative, not predictive.
Usage: python eval/breach_eval.py
"""
import csv, json

d = json.load(open('app/data/plants.json'))
br = list(csv.DictReader(open('data/curated/ash_dyke_breaches.csv')))
n = len(d)

def pct_rank(key, reverse):
    # average ranks for ties; 100 = flagged first (most at risk)
    vals = [(-o[key] if reverse else o[key]) for o in d]
    srt = sorted(vals)
    out = {}
    for o, v in zip(d, vals):
        lo = srt.index(v); hi = len(srt) - 1 - srt[::-1].index(v)
        r = (lo + hi) / 2  # 0 = most at risk
        out[o['id']] = 100 * (n - 1 - r) / (n - 1)
    return out

base = pct_rank('official_pct', reverse=False)
ours = pct_rank('unaccounted_lmt', reverse=True)
hon = pct_rank('honest_pct', reverse=False)
size = pct_rank('ash_gen_lmt', reverse=True)  # second baseline: plant size alone
rows = []
for b in br:
    o = next(o for o in d if o['plant'] == b['yearbook_plant'])
    rows.append((b['date'], o['plant'], o['official_pct'], o['honest_pct'], o['unaccounted_lmt'], base[o['id']], hon[o['id']], ours[o['id']], size[o['id']]))
print(f"{'date':10} {'plant':28} {'off%':>7} {'hon%':>7} {'unreused':>8} | {'rank:off%':>9} {'rank:hon%':>9} {'rank:unreused':>13} {'rank:size':>9}")
for r in rows:
    print(f"{r[0]:10} {r[1][:28]:28} {r[2]:7.2f} {r[3]:7.2f} {r[4]:8.2f} | {r[5]:9.0f} {r[6]:9.0f} {r[7]:13.0f} {r[8]:9.0f}")
m = lambda k: sum(r[k] for r in rows) / len(rows)
top = lambda k: sum(r[k] >= 75 for r in rows)
print(f"\nmean percentile  official%={m(5):.0f}  honest%={m(6):.0f}  unreused LMT={m(7):.0f}  size={m(8):.0f}")
print(f"in top quartile  official%={top(5)}/{len(rows)}  honest%={top(6)}/{len(rows)}  unreused LMT={top(7)}/{len(rows)}  size={top(8)}/{len(rows)}")
print('Verdict: our unreused-ash score beats the official % but does NOT beat plant size alone. Breaches cluster at big plants.')
json.dump({'n': len(rows), 'mean_pct_official': round(m(5)), 'mean_pct_honest': round(m(6)), 'mean_pct_unreused': round(m(7)),
           'topq_official': top(5), 'topq_honest': top(6), 'topq_unreused': top(7), 'mean_pct_size': round(m(8)), 'topq_size': top(8),
           'rows': [dict(zip(['date', 'plant', 'official_pct', 'honest_pct', 'unreused_lmt', 'rank_official', 'rank_honest', 'rank_unreused', 'rank_size'], r)) for r in rows]},
          open('app/data/breach_eval.json', 'w'), indent=1)
json.dump(br, open('app/data/breaches.json', 'w'), indent=1)
