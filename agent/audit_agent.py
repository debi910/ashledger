"""AshLedger auditor agent: reads a power plant's published monthly fly ash report (PDF, scanned or not)
and audits it.

Under the MoEFCC ash notification (31 Dec 2021) every coal plant must publish how its ash was used. These
forms are messy (rotated headers, scanned letters), so a parser cannot read them reliably. Claude reads the
PDF; every number it extracts goes through tools, and the CODE, not the model, decides what counts as
product reuse, what counts as disposal, whether the rows add up, and how the plant compares with the
CEA Year Book. Each extracted number carries the page and row label it came from.

Usage:
  ant auth login   # or set ANTHROPIC_API_KEY
  python agent/audit_agent.py path/to/report.pdf [--out data/audits/name.json]

Model: claude-opus-5-5 through the SDK tool runner, with server-side refusal fallback enabled.
"""
import argparse, base64, difflib, json, pathlib, re, sys
import anthropic
from anthropic import beta_tool

ROOT = pathlib.Path(__file__).resolve().parents[1]
PLANTS = json.loads((ROOT / 'app/data/plants.json').read_text())

# Deterministic classification. Order matters: the first matching rule wins.
RULES = [
    ('not_a_use', r'recirculat|re-?used as bed|bed material|sent to (ash )?pond|wet slurry|stored|stock|dyke|bund raising|emergenc'),
    ('disposal', r'mine|mining|overburden|o\.?b\.? dump|low[- ]?lying|reclamation|land ?fill|backfill|void'),
    ('product', r'cement|ppc|rmc|ready mix|concrete|brick|block|tile|road|highway|flyover|embankment|geo-?polymer|aggregate|clsm|cenosphere|asbestos|dam'),
    ('unverified', r'agricultur|waste ?land|export|other|misc'),
]

def classify(label: str) -> str:
    s = label.lower()
    for cls, pat in RULES:
        if re.search(pat, s):
            return cls
    return 'unverified'

LEDGER = {'plant': None, 'generation': [], 'uses': [], 'reported_totals': []}

@beta_tool
def find_plant(name: str, capacity_mw: float = 0) -> str:
    """Look up a power plant in the CEA Fly Ash Year Book 2026 (FY 2025-26). Returns up to 6 closest matches
    with official figures, source table and page, and AshLedger's estimated product-reuse range.

    Args:
        name: Plant or station name plus owner and town as written in the report, e.g. "TPS-II Expansion NLC Neyveli".
        capacity_mw: Installed capacity in MW if the report states it (e.g. 2x250 MW -> 500), else 0.
    """
    norm = lambda t: re.sub(r'\b(expansion|extension)\b', 'expn', re.sub(r'\btps\b', 'thermal power station', t.lower()))
    q = norm(name)
    qt = set(re.findall(r'[a-z0-9]+', q))
    scored = []
    for p in PLANTS:
        cand = norm(' '.join(filter(None, [p['plant'], p.get('annex_name') or '', p['utility'], p['state']])))
        ct = set(re.findall(r'[a-z0-9]+', cand))
        s = 0.5 * difflib.SequenceMatcher(None, q, cand).ratio() + 0.5 * len(qt & ct) / max(1, len(qt))
        if capacity_mw and abs((p['capacity_mw'] or 0) - capacity_mw) < 1:
            s += 0.3
        scored.append((s, p))
    scored.sort(key=lambda x: -x[0])
    out = [{k: p.get(k) for k in ('id', 'plant', 'utility', 'state', 'sector', 'capacity_mw', 'ash_gen_lmt', 'ash_util_lmt',
                                     'official_pct', 'honest_p05', 'honest_p50', 'honest_p95', 'yb_table', 'yb_page')} | {'match': round(s, 2)}
           for s, p in scored[:6]]
    return json.dumps(out)

@beta_tool
def set_plant(yearbook_id: int, reason: str) -> str:
    """Record which Year Book plant this report belongs to. Use -1 if none of the matches is the same plant.

    Args:
        yearbook_id: The `id` from find_plant, or -1 for no match.
        reason: One sentence on why this is (or is not) the same plant.
    """
    LEDGER['plant'] = {'id': yearbook_id, 'reason': reason}
    return 'ok'

@beta_tool
def record_generation(tonnes: float, period: str, page: int, row_label: str) -> str:
    """Record ash generated, exactly as printed in the report.

    Args:
        tonnes: Ash generated, in tonnes (convert lakh tonnes x 100000 if the form uses LMT).
        period: "month" for the reporting month or "cumulative" for financial year to date.
        page: 1-based page number in the PDF where the figure appears.
        row_label: The row or column label printed next to the figure.
    """
    LEDGER['generation'].append(dict(tonnes=tonnes, period=period, page=page, row_label=row_label))
    return 'ok'

@beta_tool
def record_use(row_label: str, tonnes: float, period: str, page: int) -> str:
    """Record one line of ash utilisation from the report. Call once per non-zero line, using the most detailed
    rows (not subtotals or grand totals). Returns how AshLedger classifies the line.

    Args:
        row_label: The row label exactly as printed, e.g. "Reused as bed material in CFBC Boiler".
        tonnes: Tonnes on that row (sum the fly ash, pond ash and bottom ash columns for the row).
        period: "month" or "cumulative".
        page: 1-based PDF page.
    """
    cls = classify(row_label)
    LEDGER['uses'].append(dict(row_label=row_label, tonnes=tonnes, period=period, page=page, cls=cls))
    return f'classified as {cls}'

@beta_tool
def record_reported_total(tonnes: float, period: str, page: int) -> str:
    """Record the report's own grand total of ash utilised, so the code can check the rows add up.

    Args:
        tonnes: The grand total printed in the report.
        period: "month" or "cumulative".
        page: 1-based PDF page.
    """
    LEDGER['reported_totals'].append(dict(tonnes=tonnes, period=period, page=page))
    return 'ok'

@beta_tool
def compute_audit(period: str) -> str:
    """Compute the audit for one period from everything recorded so far. Call after recording all lines.

    Args:
        period: "month" or "cumulative".
    """
    uses = [u for u in LEDGER['uses'] if u['period'] == period]
    gen = sum(g['tonnes'] for g in LEDGER['generation'] if g['period'] == period)
    by = {c: round(sum(u['tonnes'] for u in uses if u['cls'] == c), 2) for c in ('product', 'disposal', 'unverified', 'not_a_use')}
    used = sum(by.values())
    rep = [t['tonnes'] for t in LEDGER['reported_totals'] if t['period'] == period]
    flags = []
    if rep and abs(rep[0] - used) > max(1.0, 0.005 * rep[0]):
        flags.append(f'rows sum to {used:,.2f} t but the report states {rep[0]:,.2f} t')
    if by['not_a_use'] > 0:
        flags.append(f'{by["not_a_use"]:,.2f} t reported as "utilisation" is not a use (re-burned, stored or sent to a pond)')
    if by['disposal'] > 0:
        flags.append(f'{by["disposal"]:,.2f} t counted as utilisation went to mines or low-lying land')
    res = dict(period=period, generated_t=gen, reported_used_t=rep[0] if rep else used, by_class_t=by)
    if gen > 0:
        res['official_pct'] = round((rep[0] if rep else used) / gen * 100, 2)
        res['product_reuse_pct'] = round(by['product'] / gen * 100, 2)
        res['product_plus_unverified_pct'] = round((by['product'] + by['unverified']) / gen * 100, 2)
    res['flags'] = flags
    LEDGER.setdefault('audits', {})[period] = res
    return json.dumps(res)

SYSTEM = """You audit Indian coal power plants' fly ash utilisation reports for AshLedger.
Read the attached report. Then:
1. Call find_plant with the station name, then set_plant with the matching id (or -1 if none truly matches).
2. Record ash generated (record_generation) and every non-zero utilisation line (record_use), for the reporting
   month and, if shown, the cumulative financial-year figures. Use the most detailed rows, never subtotals.
   Sum the fly ash, pond ash and bottom ash columns of a row into one figure. Record the report's grand total
   with record_reported_total.
3. Call compute_audit for each period you recorded.
4. Reply with a short plain-English audit (under 150 words): what the plant reports, how much went into
   products, what the code flagged, and how it compares with the plant's Year Book entry and AshLedger's
   estimate. Cite page numbers. Never invent a number: only use what you read or what the tools returned.
   If a figure is unreadable, say so instead of guessing."""

def run(pdf: pathlib.Path) -> dict:
    client = anthropic.Anthropic()
    data = base64.standard_b64encode(pdf.read_bytes()).decode()
    runner = client.beta.messages.tool_runner(
        model='claude-opus-5-5',
        max_tokens=16000,
        output_config={'effort': 'high'},
        betas=['server-side-fallback-2026-07-01'],
        fallbacks='default',
        system=SYSTEM,
        tools=[find_plant, set_plant, record_generation, record_use, record_reported_total, compute_audit],
        messages=[{'role': 'user', 'content': [
            {'type': 'document', 'source': {'type': 'base64', 'media_type': 'application/pdf', 'data': data}},
            {'type': 'text', 'text': f'Audit this report ({pdf.name}).'}]}],
    )
    final = None
    for message in runner:
        final = message
    if final is None or final.stop_reason == 'refusal':
        raise SystemExit('The model declined this document.')
    summary = '\n'.join(b.text for b in final.content if b.type == 'text')
    return LEDGER | {'source_file': pdf.name, 'summary': summary, 'model': final.model}

if __name__ == '__main__':
    ap = argparse.ArgumentParser()
    ap.add_argument('pdf', type=pathlib.Path)
    ap.add_argument('--out', type=pathlib.Path)
    a = ap.parse_args()
    out = a.out or ROOT / 'data/audits' / (a.pdf.stem + '.json')
    try:
        result = run(a.pdf)
    except anthropic.AuthenticationError:
        sys.exit('No working Anthropic credentials: run `ant auth login` or set ANTHROPIC_API_KEY.')
    out.write_text(json.dumps(result, indent=1))
    print(result['summary'])
    print(f'\nSaved {out}')
