"""National and sector 'honest utilisation' from CEA Fly Ash Year Book 2026 (FY 2025-26).
Values transcribed from Table 3.2 (p.11, national avenues) and Table 3.9 (p.17, avenues by sector);
sector utilisation % from the Year Book text (p.16). All REAL.
Usage: python pipeline/national.py  -> app/data/national.json
"""
import json

GEN, UTIL = 3129.19, 3170.48  # LMT, Year Book Table 3.1 totals
AVENUES = {  # LMT: [Central, State, Private] (Table 3.9); totals match Table 3.2
    'Bricks/blocks/tiles': [113.08, 274.90, 115.95],
    'Cement (PPC)': [230.49, 330.27, 322.41],
    'Roads & flyovers': [703.29, 148.82, 103.90],
    'Concrete (cement replacement)': [25.71, 18.82, 30.53],
    'Hydro dams': [0.00, 0.59, 0.00],
    'Low-lying land reclamation': [55.46, 92.25, 165.11],
    'Mine filling': [99.17, 20.30, 259.47],
    'Agriculture/wasteland': [0.06, 15.97, 0.74],
    'Geopolymer products': [25.70, 0.01, 0.03],
    'Sintered aggregate': [0.06, 0.00, 0.00],
    'Export': [1.02, 4.85, 2.72],
    'Overburden dumps': [1.02, 4.85, 2.72],
    'Others': [0.00, 0.00, 0.21],
}
DISPOSAL = ['Low-lying land reclamation', 'Mine filling', 'Overburden dumps']
FINE_RS_PER_T = 1000  # MoEFCC ash notification, 31 Dec 2021 (reported by ThePrint)
CO2_PER_T_CLINKER = 0.83  # t CO2 avoided per t clinker displaced, NITI Aayog cement roadmap p.5 (citing IEA)
SECTOR_PCT = {'Central': 106.19, 'State': 93.74, 'Private': 102.97}  # Year Book p.16

# How each CEA avenue is treated under two external standards.
# EU: Waste Framework Directive 2008/98/EC Art.3(17) recycling excludes backfilling; Art.3(17a) backfilling =
#     reclamation of excavated areas; Art.3(19) disposal. US: 40 CFR 257.53 beneficial use of CCR (4 criteria;
#     unencapsulated non-roadway land placement >= 12,400 t needs documented release data; coal mines are outside
#     the CCR landfill/beneficial-use scheme; sand/gravel pits and quarries receiving CCR are CCR landfills).
CLASS = {  # avenue: (EU class, US EPA class)
    'Bricks/blocks/tiles': ('recycling', 'beneficial'),
    'Cement (PPC)': ('recycling', 'beneficial'),
    'Roads & flyovers': ('recycling', 'beneficial'),  # roadway applications exempt from the 12,400 t test
    'Concrete (cement replacement)': ('recycling', 'beneficial'),
    'Hydro dams': ('recycling', 'beneficial'),
    'Geopolymer products': ('recycling', 'beneficial'),
    'Sintered aggregate': ('recycling', 'beneficial'),
    'Agriculture/wasteland': ('other recovery', 'conditional'),
    'Low-lying land reclamation': ('backfilling', 'not documented'),
    'Mine filling': ('backfilling', 'outside rule'),
    'Overburden dumps': ('disposal', 'disposal'),
    'Export': ('unverified', 'unverified'),
    'Others': ('unverified', 'unverified'),
}

def standards(av, gen):
    eu = sum(v for a, v in av.items() if CLASS[a][0] == 'recycling')
    eu_rec = eu + sum(v for a, v in av.items() if CLASS[a][0] in ('backfilling', 'other recovery'))
    us = sum(v for a, v in av.items() if CLASS[a][1] == 'beneficial')
    no_roads = eu - av['Roads & flyovers']
    return dict(product_reuse_excl_roads_pct=round(no_roads / gen * 100, 2), eu_recycling_pct=round(eu / gen * 100, 2), eu_recovery_incl_backfill_pct=round(eu_rec / gen * 100, 2),
                us_beneficial_pct=round(us / gen * 100, 2))

def main():
    sectors = []
    for k, name in enumerate(['Central', 'State', 'Private']):
        util = sum(v[k] for v in AVENUES.values())
        disp = sum(AVENUES[a][k] for a in DISPOSAL)
        gen = util / (SECTOR_PCT[name] / 100)
        sectors.append(dict(**standards({a: v[k] for a, v in AVENUES.items()}, gen), sector=name, util_lmt=round(util, 2), disposal_lmt=round(disp, 2), gen_lmt_derived=round(gen, 2),
                            official_pct=SECTOR_PCT[name], disposal_share=round(disp / util, 4),
                            honest_pct=round((util - disp) / gen * 100, 2),
                            honest_unused_lmt=round(max(0, gen - (util - disp)), 2),
                            fine_cr=round(max(0, gen - (util - disp)) * 1e5 * FINE_RS_PER_T / 1e7, 1)))
    tot = {a: round(sum(v), 2) for a, v in AVENUES.items()}
    disp = sum(tot[a] for a in DISPOSAL)
    assert abs(sum(tot.values()) - UTIL) < 0.05, sum(tot.values())
    out = dict(gen_lmt=GEN, util_lmt=UTIL, official_pct=round(UTIL / GEN * 100, 2), disposal_lmt=round(disp, 2),
               disposal_share=round(disp / UTIL, 4), honest_pct=round((UTIL - disp) / GEN * 100, 2),
               honest_unused_lmt=round(GEN - (UTIL - disp), 2),
               fine_cr=round((GEN - (UTIL - disp)) * 1e5 * FINE_RS_PER_T / 1e7, 1),
               fine_rs_per_t=FINE_RS_PER_T, co2_per_t_clinker=CO2_PER_T_CLINKER,
               co2_mt_if_all_dumped_to_cement=round(disp * 1e5 * CO2_PER_T_CLINKER / 1e6, 2),
               standards=standards(tot, GEN), classes=CLASS,
               avenues=tot, disposal_avenues=DISPOSAL, sectors=sectors,
               note='Export (8.59) and Overburden dumps (8.59) carry identical values in every sector column of Table 3.9; possible duplicate row in the source.',
               source='CEA, Fly Ash Generation at Coal/Lignite Based Thermal Power Stations and its Utilization in the Country, FY 2025-26 (Year Book 2026), Tables 3.2 and 3.9')
    json.dump(out, open('app/data/national.json', 'w'), indent=1)
    print(out['standards'])
    print({k: out[k] for k in ['official_pct', 'disposal_lmt', 'disposal_share', 'honest_pct', 'honest_unused_lmt', 'fine_cr', 'co2_mt_if_all_dumped_to_cement']}, [(s['sector'], s['honest_pct'], s['eu_recycling_pct'], s['us_beneficial_pct']) for s in sectors])

if __name__ == '__main__':
    main()
