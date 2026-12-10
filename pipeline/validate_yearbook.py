"""Clean parsed Year Book plant rows and check them against the report's own state Grand Totals and national total."""
import csv, sys, re
from collections import defaultdict
rows = [r for r in csv.DictReader(open("data/derived/yearbook_2025_26_plants.csv")) if r["sno"].isdigit()]
for r in rows:
    r["utility"] = r["utility"].replace("Grand Total", "").strip()
tot = {r["table"]: r for r in csv.DictReader(open("data/derived/yearbook_2025_26_plants_totals.csv"))}
by = defaultdict(lambda: [0.0, 0.0, 0])
for r in rows:
    b = by[r["table"]]; b[0] += float(r["ash_gen_lmt"]); b[1] += float(r["ash_util_lmt"]); b[2] += 1
ok = True
for t in sorted(by, key=lambda x: float(x.split(".")[1])):
    g, u, n = by[t]; T = tot.get(t)
    st = rows[[r["table"] for r in rows].index(t)]["state"]
    if T:
        dg, du = g - float(T["gen"]), u - float(T["util"])
        flag = "OK" if abs(dg) < 0.1 and abs(du) < 0.1 else "MISMATCH"
        ok &= flag == "OK"
        print(f"{t:5} {st:15} plants={n:3} gen={g:8.2f} (report {T['gen']:>8}) util={u:8.2f} (report {T['util']:>8}) {flag}")
    else:
        print(f"{t:5} {st:15} plants={n:3} gen={g:8.2f} util={u:8.2f} (no total row parsed)")
G = sum(v[0] for v in by.values()); U = sum(v[1] for v in by.values())
print(f"ALL plants={len(rows)} gen={G:.2f} util={U:.2f} pct={100*U/G:.2f}  (report Table 3.1: 196 plants, 3129.19, 3170.48, 101.32%)")
with open("data/derived/yearbook_2025_26_plants_clean.csv", "w", newline="") as f:
    w = csv.DictWriter(f, fieldnames=list(rows[0].keys())); w.writeheader(); w.writerows(rows)
