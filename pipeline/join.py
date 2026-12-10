"""Join Year Book 2025-26 plant ash data (REAL) with Annexure-1 2024-25 coordinates/sector (REAL)
and state x sector top-3 avenue shares 2024-25 (used as a PROXY for each plant's disposal share).

honest_pct = official_util_pct * (1 - disposal_share)
disposal_share = share of utilised ash that went to Mine filling + Low Lying Area reclamation
                 (+ Overburden), within the top-3 avenues listed for the plant's state+sector.
                 Top-3 only -> this is a LOWER BOUND on disposal.
Usage: python pipeline/join.py
"""
import csv, json, re
from difflib import SequenceMatcher

YB = 'data/derived/yearbook_2025_26_plants_clean.csv'
AN = 'data/derived/annex1_plants_2024_25.csv'
AV = 'data/derived/avenues_state_sector_2024_25.csv'
OUT = 'app/data/plants.json'
DISPOSAL = {'Mine', 'Low Lying Area', 'Overburden'}
STOP = {'tps', 'tpp', 'stps', 'thermal', 'power', 'station', 'plant', 'project', 'super', 'ltd', 'limited',
        'the', 'of', 'stpp', 'stage', 'extn', 'exp', 'expn', 'ext', 'ii', 'i', 'iii', 'pvt', 'private', 'company',
        'generating', 'generation', 'umpp', 'and', 'co', 'ltd.'}

def toks(s):
    return {t for t in re.findall(r'[a-z0-9]+', s.lower()) if t not in STOP}

def sim(a, b):
    ta, tb = toks(a['plant']), toks(b['plant'])
    j = len(ta & tb) / max(1, len(ta | tb))
    r = SequenceMatcher(None, a['plant'].lower(), b['plant'].lower()).ratio()
    cap = 1.0 if abs(float(a['capacity_mw']) - float(b['capacity_mw'])) < 1 else 0.0
    name = 0.6 * j + 0.4 * r
    return name, name + 0.15 * cap

SECTOR_OVERRIDE = {  # plants not in Annexure-1; sector from the owning utility
    'BUXAR THERMAL POWER PROJECT': 'Central',        # SJVN (central PSU)
    'GHATAMPUR THERMAL POWER PROJECT': 'Central',    # NUPPL, NLC-UPRVUNL JV
    'PATRATU SUPER THERMAL': 'Central',              # PVUNL, NTPC JV
    'NORTH CHENNAI TPS STAGE 3': 'State',            # TNPGCL
    'YADADRI TPS': 'State',                          # TSGENCO
    'OBRA-C STPP': 'State', 'PANKI TPS EXT': 'State', 'JAWAHARPUR THERMAL POWER PLANT': 'State',  # UPRVUNL
    'MAADURGA THERMAL POWER COMPANY LTD.': 'Private',
    'TULSYAN NEC LIMITED': 'Private',
    'VEDANTA LIMITED CHHATTISGARH THERMAL POWER PLANT': 'Private',
}
# manual match fixes where fuzzy matching swaps units (roman numerals/digits are stripped as stopwords)
MATCH_OVERRIDE = {
    ('Andhra Pradesh', 'SEMBCORP ENERGY INDIA LIMITED PROJECT-2'): 'Sembcorp Energy India Limited Project-II',
    ('Andhra Pradesh', 'SEMBCORP ENERGY INDIA LIMITED (FORMERLY THERMAL POWERTECH CORPORATION INDIA LIMITED)'): 'Sembcorp Energy India Limited Project-I',
}

def guess_sector(util):
    u = util.upper()
    if any(k in u for k in ['NTPC', 'NLC', 'N.L.C', 'DVC', 'D.V.C', 'NSPCL', 'NTECL', 'NTPL', 'MUNPL', 'KBUNL', 'BRBCL', 'NPGC', 'PATRATU', 'MEJA', 'APCPL', 'JHABUA']):
        return 'Central'
    if any(k in u for k in ['GENCO', 'G.E.N', 'PGCL', 'P.G.C', 'GECL', 'VUNL', 'MAHAGENCO', 'RVUN', 'UPRVUNL', 'TANGEDCO', 'TNGECL', 'KPCL', 'WBPDCL', 'OPGC', 'HPGCL', 'PSPCL', 'APPDCL', 'TSGENCO', 'BSPGCL', 'MPPGCL', 'CSPGCL', 'TVNL', 'GSECL', 'DPL', 'SCCL', 'IPGCL', 'APGPCL', 'CESC']):
        return 'State' if 'CESC' not in u else 'Private'
    return 'Private'

def main():
    yb = [r for r in csv.DictReader(open(YB))]
    for r in yb:  # strip 'Grand Total' fragments that leaked from wrapped table rows
        for k in ('plant', 'utility'):
            r[k] = re.sub(r'\s*\b(Grand|Total)\b', '', r[k].replace('\n', ' ')).strip()
    an = [r for r in csv.DictReader(open(AN))]
    av = {(r['state'], r['sector']): r for r in csv.DictReader(open(AV))}
    # greedy best-pair matching within state
    pairs = []
    for i, y in enumerate(yb):
        for j, a in enumerate(an):
            if a['state'] == y['state']:
                name, score = sim(y, a)
                if name >= 0.3:
                    pairs.append((score, i, j))
    pairs.sort(reverse=True)
    used_y, used_a, match = set(), set(), {}
    for s, i, j in pairs:
        if s < 0.35 or i in used_y or j in used_a:
            continue
        used_y.add(i); used_a.add(j); match[i] = (j, s)
    # manual overrides first
    for i, y in enumerate(yb):
        key = (y['state'], y['plant'])
        if key in MATCH_OVERRIDE:
            j = next(j for j, a in enumerate(an) if a['plant'] == MATCH_OVERRIDE[key])
            for k, (jj, _) in list(match.items()):
                if jj == j:
                    del match[k]
            used_a.add(j); match[i] = (j, 1.0)
    # pass 2: same state, same capacity, among still-unmatched; prefer name/utility token overlap
    for i, y in enumerate(yb):
        if i in match:
            continue
        cands = [j for j, a in enumerate(an) if j not in used_a and a['state'] == y['state']
                 and abs(float(a['capacity_mw']) - float(y['capacity_mw'])) < 1]
        if len(cands) > 1:
            yt = toks(y['plant'] + ' ' + y['utility'])
            cands = [j for j in cands if yt & toks(an[j]['plant'] + ' ' + an[j]['utility'])]
        if len(cands) == 1:
            used_a.add(cands[0]); match[i] = (cands[0], 0.0)
    out = []
    for i, y in enumerate(yb):
        a = an[match[i][0]] if i in match else None
        sector = a['sector'] if a else SECTOR_OVERRIDE.get(y['plant'], guess_sector(y['utility']))
        avr = av.get((y['state'], sector)) or av.get((y['state'], 'All'))
        avsrc = f"{avr['state']}/{avr['sector']}" if avr else None
        avenues = []
        if avr:
            for k in (1, 2, 3):
                if avr[f'avenue{k}']:
                    avenues.append([avr[f'avenue{k}'], float(avr[f'avenue{k}_pct'])])
        disp = sum(p for n, p in avenues if n in DISPOSAL) / 100.0
        gen, util, pct = float(y['ash_gen_lmt']), float(y['ash_util_lmt']), float(y['util_pct'])
        honest = round(pct * (1 - disp), 2)
        out.append(dict(
            id=i, plant=y['plant'].replace('\n', ' '), utility=y['utility'].replace('\n', ' '), state=y['state'],
            capacity_mw=float(y['capacity_mw']), ash_gen_lmt=gen, ash_util_lmt=util, official_pct=pct,
            sector=sector, sector_src='annex1' if a else 'guess',
            lat=float(a['lat']) if a else None, lon=float(a['lon']) if a else None,
            annex_name=a['plant'] if a else None, match_score=round(match[i][1], 2) if a else None,
            avenues=avenues, avenue_src=avsrc, disposal_share=round(disp, 4), honest_pct=honest,
            disposed_lmt=round(util * disp, 2),
            unaccounted_lmt=round(max(0.0, gen - util * (1 - disp)), 2),
            fine_cr=round(max(0.0, gen - util * (1 - disp)) * 10, 1),  # 1 LMT x Rs 1000/t = Rs 10 crore
            official_fine_cr=round(max(0.0, gen - util) * 10, 1),
            yb_table=y['table'], yb_page=int(y['page'])))
    json.dump(out, open(OUT, 'w'), indent=0)
    m = sum(1 for o in out if o['lat'] is not None)
    print(f'{len(out)} plants, {m} with coordinates, {len(out)-m} unmatched -> {OUT}')
    for o in out:
        if o['lat'] is None:
            print('  UNMATCHED', o['state'], '|', o['plant'], '|', o['utility'])

if __name__ == '__main__':
    main()
