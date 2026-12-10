"""Mass-balance check: ash generated / coal burned, by state and sector (CEA Year Book 2026, Figures 5.x tables).
CEA's own Year Book states Indian coal ash content is 35-50% (key statistics table, p.1). A state-sector whose
reported ash is well below 35% of coal burned either burns low-ash fuel (lignite, imported coal) or under-reports
ash generated, which inflates its utilisation %. We report the implied ash share and, for groups below 35%,
the utilisation % if ash generated were 35% of coal (a sensitivity, not a finding of fact).
Usage: python pipeline/mass_balance.py  -> app/data/mass_balance.json
"""
import json, re

TXT = 'data/raw_text/cea_yearbook_2026.txt'
LIGNITE = re.compile(r'LIGNITE|NEYVELI|BARSINGSAR|AKRIMOTA|JALIPA|^THERMAL POWER STATION II$', re.I)  # plant name only
ROW = re.compile(r'^\s*([A-Za-z][A-Za-z &]+?)\s{2,}([\d.]+)\s+([\d.]+)\s+([\d.]+)\s+([\d.]+)\s*$')

def main():
    L = open(TXT, encoding='utf-8').read().splitlines()
    plants = json.load(open('app/data/plants.json'))
    rows = []
    for i, l in enumerate(L):
        if 'Coal Consumed (LMT)' in l and 'Ash Generation' in l:
            st = None
            for l2 in L[i + 1:i + 6]:
                m = ROW.match(l2)
                if not m:
                    continue
                name = m.group(1).strip()
                sec = 'All' if st is None else name.replace(' Sector', '')
                st = st or name
                coal, gen, util, pct = (float(x) for x in m.groups()[1:])
                grp = [p for p in plants if p['state'] == st and (sec == 'All' or p['sector'] == sec)]
                lig = [p['plant'] for p in grp if LIGNITE.search(p['plant'])]
                share = gen / coal * 100
                r = dict(state=st, sector=sec, coal_lmt=coal, ash_gen_lmt=gen, ash_util_lmt=util, official_pct=pct,
                         implied_ash_pct=round(share, 1), lignite_plants=lig,
                         flag='below 35%' if share < 35 else ('above 50%' if share > 50 else 'in range'))
                if share < 35:
                    r['util_pct_if_35pct_ash'] = round(util / (coal * 0.35) * 100, 2)
                    r['missing_ash_lmt_at_35pct'] = round(coal * 0.35 - gen, 2)
                rows.append(r)
    json.dump(rows, open('app/data/mass_balance.json', 'w'), indent=1)
    for r in rows:
        if r['sector'] != 'All' and r['flag'] != 'in range':
            print(r['state'], r['sector'], r['implied_ash_pct'], r['flag'], r['official_pct'], '->', r.get('util_pct_if_35pct_ash'), 'lignite:', len(r['lignite_plants']))
    print(len(rows), 'rows')

if __name__ == '__main__':
    main()
