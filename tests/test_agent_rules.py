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
    ('Ash pond', 'not_a_use'),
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

def test_groq_loop_with_fake_client(tmp_path):
    """Drive the Groq tool loop with a scripted fake client: checks message plumbing, not the model."""
    import json, types, shutil
    pdf = pathlib.Path('/mnt/project-files/uploads/hearth/b56f7027-5ed4-45f4-a9f4-3f618185ded2')
    if not pdf.exists():
        pytest.skip('sample report not available')
    script = [
        [('find_plant', {'name': 'Neyveli II Expansion', 'capacity_mw': 500})],
        [('set_plant', {'yearbook_id': 133, 'reason': 'same station'}),
         ('record_generation', {'tonnes': 15242.96, 'period': 'month', 'page': 1, 'row_label': 'Ash generated'}),
         ('record_use', {'row_label': 'Bricks', 'tonnes': 9739.92, 'period': 'month', 'page': 1}),
         ('record_use', {'row_label': 'Reused as bed material in CFBC Boiler', 'tonnes': 5503.04, 'period': 'month', 'page': 2}),
         ('record_reported_total', {'tonnes': 15242.96, 'period': 'month', 'page': 2})],
        [('compute_audit', {'period': 'month'})],
        [],
    ]
    class Fake:
        def __init__(s): s.i = 0; s.chat = types.SimpleNamespace(completions=s)
        def create(s, **kw):
            step = script[s.i]; s.i += 1
            calls = [types.SimpleNamespace(id=f'c{s.i}{j}', function=types.SimpleNamespace(name=n, arguments=json.dumps(a))) for j, (n, a) in enumerate(step)]
            msg = types.SimpleNamespace(content='' if calls else 'done', tool_calls=calls or None)
            return types.SimpleNamespace(choices=[types.SimpleNamespace(message=msg)])
    m.LEDGER.update(plant=None, generation=[], uses=[], reported_totals=[])
    p = tmp_path / 'r.pdf'; shutil.copy(pdf, p)
    r = m.run_groq(p, client=Fake(), pause=0)
    a = r['audits']['month']
    assert r['plant']['id'] == 133 and a['by_class_t']['not_a_use'] == 5503.04
    assert a['product_reuse_pct'] == round(9739.92 / 15242.96 * 100, 2)
