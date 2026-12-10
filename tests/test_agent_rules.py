"""The auditor agent's classification is code, not model judgement: pin it down."""
import importlib.util, pathlib, pytest
pytest.importorskip('anthropic')
spec = importlib.util.spec_from_file_location('audit_agent', pathlib.Path(__file__).resolve().parents[1] / 'agent/audit_agent.py')
m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m)

@pytest.mark.parametrize('label,cls', [
    ('Reused as bed material in CFBC Boiler', 'not_a_use'),
    ('Fly ash sent to Ash Pond as Wet slurry during emergencies', 'not_a_use'),
    ('Dry ESP Fly Ash Issued to Bricks/Blocks/Tiles industries (Outside)', 'product'),
    ('Pond Ash Issued to Bricks/Blocks/Tiles industries (Outside)', 'product'),
    ('Dry ESP Fly Ash Issued to Cement Industries', 'product'),
    ('Construction of Highways & Roads including flyovers', 'product'),
    ('Open cast mine', 'disposal'),
    ('Reclamation of low lying area', 'disposal'),
    ('Overburden dumps', 'disposal'),
    ('Agriculture / waste land development', 'unverified'),
])
def test_classify(label, cls):
    assert m.classify(label) == cls

def test_audit_arithmetic_and_flags():
    m.LEDGER.update(plant=None, generation=[], uses=[], reported_totals=[])
    m.record_generation.call({'tonnes': 1000, 'period': 'month', 'page': 1, 'row_label': 'Ash generated'})
    m.record_use.call({'row_label': 'Cement', 'tonnes': 500, 'period': 'month', 'page': 1})
    m.record_use.call({'row_label': 'Mine filling', 'tonnes': 300, 'period': 'month', 'page': 1})
    m.record_use.call({'row_label': 'Reused as bed material in CFBC Boiler', 'tonnes': 300, 'period': 'month', 'page': 1})
    m.record_reported_total.call({'tonnes': 1200, 'period': 'month', 'page': 1})
    import json
    r = json.loads(m.compute_audit.call({'period': 'month'}))
    assert r['official_pct'] == 120.0 and r['product_reuse_pct'] == 50.0
    assert len(r['flags']) == 3  # rows don't add up, not-a-use, disposal
