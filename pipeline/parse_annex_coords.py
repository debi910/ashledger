"""Parse Annexure-1 (189 plants: utility, plant, state, sector, capacity, lat, lon)
from the CEA 2024-25 fly ash report text (pdftotext -layout output).
Usage: python pipeline/parse_annex_coords.py data/raw_text/cea_ash_report_2024_25.txt data/derived/annex1_plants_2024_25.csv
"""
import csv, re, sys

ANCHOR = re.compile(r'^\s*(\d{1,3})\s+(.*?)\s+(Central|State|Private)\s+(N?PH)\s+(\d+(?:\.\d+)?)\s+(\d{1,2}\.\d+)\s+(\d{2,3}\.\d+)\s*$')
ALIAS = {'UP': 'Uttar Pradesh', 'MP': 'Madhya Pradesh'}

def pieces(line):
    return [(m.start(), m.group().strip()) for m in re.finditer(r'\S+(?: \S+)*', line)]

def main(src, out):
    lines = open(src, encoding='utf-8').read().splitlines()
    start = next(i for i, l in enumerate(lines) if 'List of 189 Thermal Power Plants' in l)
    end = next(i for i in range(start, len(lines)) if lines[i].strip() == 'Annexure-2')
    rows, cur = [], None
    for l in lines[start:end]:
        m = ANCHOR.match(l)
        if m:
            mid = pieces(l[:m.start(3)])[1:]  # drop sno
            if len(mid) < 3:
                continue
            util, tpp, state = mid[0][1], ' '.join(p for _, p in mid[1:-1]), mid[-1][1]
            cur = dict(sno=int(m.group(1)), utility=util, plant=tpp, state=ALIAS.get(state, state),
                       sector=m.group(3), ph=m.group(4), capacity_mw=float(m.group(5)),
                       lat=float(m.group(6)), lon=float(m.group(7)),
                       _tpp_x=mid[1][0], _state_x=mid[-1][0])
            rows.append(cur)
        elif cur and l.strip() and not re.match(r'^\s*\d+\s*$', l) and 'Sl no' not in l and '(MW)' not in l:
            for x, p in pieces(l):
                if x >= cur['_state_x'] - 2:
                    continue
                if x >= cur['_tpp_x'] - 6:
                    cur['plant'] += ' ' + p
                else:
                    cur['utility'] += ' ' + p
    for r in rows:
        r.pop('_tpp_x'); r.pop('_state_x')
        r['plant'] = re.sub(r'\s+', ' ', r['plant']).strip(' "')
    with open(out, 'w', newline='') as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
        w.writeheader(); w.writerows(rows)
    print(len(rows), 'rows ->', out, '| missing sno:', sorted(set(range(1, 190)) - {r['sno'] for r in rows}))

if __name__ == '__main__':
    main(sys.argv[1], sys.argv[2])
