"""Parse CEA 2024-25 report Table 4.2: state x sector, top-3 ash utilisation avenues (% of utilisation).
Input: pdftotext -layout text of 'Report on Ash Generation and Utilization ... 2024-25' (CEA, Jan 2026).
Output: data/derived/avenues_state_sector_2024_25.csv"""
import re, csv, sys
lines = open(sys.argv[1] if len(sys.argv) > 1 else 'data/raw_text/cea_ash_report_2024_25.txt').read().splitlines()
start = next(i for i,l in enumerate(lines) if "Table 4.2" in l)
end = next(i for i,l in enumerate(lines) if i > start and l.strip().startswith("4.5."))
AV = ["Cement","Road","Bricks","Concrete","Mine","Low Lying","Low","Agriculture","Other","Geo-","Export of"]
NAMES = {"Low":"Low Lying Area","Low Lying":"Low Lying Area","Geo-":"Geo-polymer","Export of":"Export of ash"}
STATE_NAMES = {"Andhra":"Andhra Pradesh","MP":"Madhya Pradesh","UP":"Uttar Pradesh","West Bengal":"West Bengal","Tamil Nadu":"Tamil Nadu"}
out = []; state = None
row = re.compile(r"^\s*([A-Za-z][A-Za-z ]*?)\s+([\d.]+)\s+([\d.]+)\s+([\d.]+)\s+([\d.]+)\s+(.*)$")
for l in lines[start:end]:
    m = row.match(l)
    if not m: continue
    name, cap, gen, util, pct, rest = m.groups()
    name = name.strip()
    if name == "Grand Total": sector, st = "All", "India"
    elif name in ("Central","Private","State"): sector, st = name, state
    else:
        state = STATE_NAMES.get(name, name); sector, st = "All", state
    av = re.findall(r"(Cement|Road|Bricks|Concrete|Mine|Low Lying|Low|Agriculture|Other|Geo-|Export of|Lying)\s+([\d.]+)", rest)
    av = [(NAMES.get(a, a), float(v)) for a, v in av]
    r = dict(state=st, sector=sector, capacity_mw=cap, ash_gen_lmt=gen, ash_util_lmt=util, util_pct=pct)
    for k, (a, v) in enumerate(av[:3], 1): r[f"avenue{k}"] = a; r[f"avenue{k}_pct"] = v
    out.append(r)
f = "data/derived/avenues_state_sector_2024_25.csv"
w = csv.DictWriter(open(f, "w", newline=""), fieldnames=["state","sector","capacity_mw","ash_gen_lmt","ash_util_lmt","util_pct"]+[f"avenue{k}{s}" for k in (1,2,3) for s in ("","_pct")])
w.writeheader(); w.writerows(out); print(len(out), "rows ->", f)
