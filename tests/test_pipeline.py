"""Checks that the published numbers are what the sources say and that the outputs are internally consistent.
Run: pytest -q   (after ./run_all.sh, or on the committed app/data files)."""
import csv, json, pathlib
import pytest

ROOT = pathlib.Path(__file__).resolve().parents[1]
DATA = ROOT / 'app' / 'data'

def load(name):
    return json.loads((DATA / name).read_text())

@pytest.fixture(scope='module')
def plants():
    return load('plants.json')

@pytest.fixture(scope='module')
def nat():
    return load('national.json')

def test_196_plants_parsed(plants):
    assert len(plants) == 196

def test_plant_totals_reconcile_with_grand_total():
    rows = list(csv.DictReader(open(ROOT / 'data/derived/yearbook_2025_26_plants_clean.csv')))
    assert len(rows) == 196
    gen = sum(float(r['ash_gen_lmt']) for r in rows)
    assert abs(gen - 3129.19) < 0.5   # CEA Year Book 2026 Grand Total, LMT (plant rows sum to 3129.26)

def test_state_tables_reconcile():
    rows = list(csv.DictReader(open(ROOT / 'data/derived/yearbook_2025_26_plants_clean.csv')))
    for t in csv.DictReader(open(ROOT / 'data/derived/yearbook_2025_26_plants_totals.csv')):
        gen = sum(float(r['ash_gen_lmt']) for r in rows if r['table'] == t['table'])
        assert abs(gen - float(t['gen'])) < 0.1, t['state']

def test_national_headline_matches_cea(nat):
    assert nat['official_pct'] == 101.32
    assert nat['disposal_lmt'] == 700.35
    assert nat['honest_pct'] == 78.94

def test_product_reuse_formula(nat):
    assert nat['official_pct'] * (1 - nat['disposal_share']) == pytest.approx(nat['honest_pct'], abs=0.02)

def test_sector_values(nat):
    txt = json.dumps(nat['sectors'])
    for v in ('93.02', '81.67', '59.14'):
        assert v in txt

def test_ranges_ordered(plants):
    for p in plants:
        assert p['honest_p05'] <= p['honest_p50'] <= p['honest_p95'], p['plant']

def test_reuse_never_above_official(plants):
    for p in plants:
        assert p['honest_p95'] <= p["official_pct"] + 0.01  # output rounded to 0.01, p['plant']

def test_every_plant_has_sector_and_source_page(plants):
    for p in plants:
        assert p['sector'] in ('Central', 'State', 'Private'), p['plant']
        assert p['yb_table'] and p['yb_page']

def test_mapped_plants_inside_india(plants):
    pts = [p for p in plants if p.get('lat') is not None]
    assert len(pts) == 185
    for p in pts:
        assert 6 <= p['lat'] <= 37 and 68 <= p['lon'] <= 98, p['plant']

def test_plant_fine_headline(nat):
    u = nat['uncertainty']
    assert u['plant_fine_cr'][0] <= u['plant_fine_cr'][1] <= u['plant_fine_cr'][2]
    assert round(u['plant_fine_cr'][1] - u['plant_fine_cr_official_basis']) == 5492

def test_monte_carlo_calibrated_to_national_disposal(nat):
    lo, mid, hi = nat['uncertainty']['national_disposal_sim_lmt']
    assert lo <= 700.35 <= hi

def test_co2_scenario(nat):
    assert nat['co2_mt_if_all_dumped_to_cement'] == pytest.approx(700.35 / 10 * 0.83, abs=0.05)
    assert round(nat['co2_mt_if_all_dumped_to_cement'] * 0.25, 1) == 14.5

def test_bunching_result():
    b = load('bunching.json')
    assert b['observed_in_window'] == 51 and b['exact_100'] == 35
    lo, hi = b['excess_ci95']
    assert lo <= b['excess'] <= hi and b['robust_min_ratio'] >= 4.5

def test_breaches_have_sources():
    for r in csv.DictReader(open(ROOT / 'data/curated/ash_dyke_breaches.csv')):
        assert r['source_url'].startswith('https://')

def test_state_pies_reproduce_national_disposal():
    b = load('backtest.json')
    assert abs(b['pie_check_lmt'] - 700.35) < 2

def test_backtest_beats_baselines():
    m = {x['method']: x for x in load('backtest.json')['metrics']}
    ours = m['M1 ours-v1']['wmae_pp']
    assert all(ours < m[k]['wmae_pp'] for k in ('B1 national', 'B2 sector', 'B3 over-100'))
    assert load('backtest.json')['gap_vs_sector_pp_ci95'][0] > 0
