// AshLedger audit core: the deterministic half of the auditor. The model only reads numbers off the page;
// this code decides what counts as product, disposal, unverified or not a use, matches the Year Book plant,
// and does the arithmetic. Mirrors RULES in agent/audit_agent.py (tests/core.test.mjs checks both agree).
const PLANTS = require('../app/data/plants.json');

const RULES = [
  ['not_a_use', /recirculat|re-?used as bed|bed material|sent to (ash )?pond|\bash ?pond\b|wet slurry|stored|stock|dyke|bund raising|emergenc/],
  ['disposal', /mine|mining|overburden|o\.?b\.? dump|low[- ]?lying|reclamation|land ?fill|backfill|void/],
  ['product', /cement|ppc|rmc|ready mix|concrete|brick|block|tile|road|highway|flyover|embankment|geo-?polymer|aggregate|clsm|cenosphere|asbestos|dam/],
  ['unverified', /agricultur|waste ?land|export|other|misc/],
];
const classify = label => { const s = String(label).toLowerCase(); for (const [c, re] of RULES) if (re.test(s)) return c; return 'unverified'; };

const words = t => new Set(String(t).toLowerCase().replace(/\btps\b/g, 'thermal power station').replace(/\b(expansion|extension)\b/g, 'expn').match(/[a-z0-9]+/g) || []);
const DOCS = PLANTS.map(p => words([p.plant, p.annex_name || '', p.utility, p.state].join(' ')));
const DF = new Map(); DOCS.forEach(d => d.forEach(w => DF.set(w, (DF.get(w) || 0) + 1)));
const idf = w => Math.log((PLANTS.length + 1) / ((DF.get(w) || 0) + 1));  // rare words (Neyveli) count, common ones (thermal) barely
function findPlant(name, capacity) {
  const q = [...words(name)];
  const tot = q.reduce((a, w) => a + idf(w), 0);
  if (!tot) return [];
  return PLANTS.map((p, i) => {
    let s = q.filter(w => DOCS[i].has(w)).reduce((a, w) => a + idf(w), 0) / tot;
    if (capacity && Math.abs((p.capacity_mw || 0) - capacity) < 1) s += 0.15;
    return { s, p };
  }).filter(x => x.s > 0).sort((a, b) => b.s - a.s).slice(0, 3).map(({ s, p }) => ({
    id: p.id, plant: p.plant, utility: p.utility, state: p.state, sector: p.sector, capacity_mw: p.capacity_mw,
    official_pct: p.official_pct, reuse_p05: p.honest_p05, reuse_p50: p.honest_p50, reuse_p95: p.honest_p95,
    yb_table: p.yb_table, yb_page: p.yb_page, match: Math.round(s * 100) / 100 }));
}

const num = v => { const x = typeof v === 'number' ? v : parseFloat(String(v).replace(/,/g, '')); return Number.isFinite(x) && x >= 0 ? x : null; };

// x: {station, capacity_mw, periods:[{period, generated_t, reported_total_t, rows:[{label, tonnes, page}]}]}
function audit(x) {
  const out = { station: String(x.station || '').slice(0, 200), capacity_mw: num(x.capacity_mw), periods: [] };
  for (const per of (Array.isArray(x.periods) ? x.periods : []).slice(0, 2)) {
    const rows = (Array.isArray(per.rows) ? per.rows : []).slice(0, 60)
      .map(r => ({ label: String(r.label || '').slice(0, 160), tonnes: num(r.tonnes), page: num(r.page) }))
      .filter(r => r.label && r.tonnes > 0)
      .map(r => ({ ...r, cls: classify(r.label) }));
    const by = { product: 0, disposal: 0, unverified: 0, not_a_use: 0 };
    rows.forEach(r => { by[r.cls] += r.tonnes; });
    Object.keys(by).forEach(k => { by[k] = Math.round(by[k] * 100) / 100; });
    const used = Object.values(by).reduce((a, b) => a + b, 0);
    const gen = num(per.generated_t), rep = num(per.reported_total_t);
    const flags = [];
    if (rep != null && Math.abs(rep - used) > Math.max(1, 0.005 * rep)) flags.push(`The rows add up to ${used.toLocaleString('en-IN')} t, but the report's own total says ${rep.toLocaleString('en-IN')} t.`);
    if (by.not_a_use > 0) flags.push(`${by.not_a_use.toLocaleString('en-IN')} t counted as "utilisation" is not a use: re-burned in the boiler, stored, or sent to a pond.`);
    if (by.disposal > 0) flags.push(`${by.disposal.toLocaleString('en-IN')} t counted as "utilisation" went into mines or low-lying land.`);
    const r = { period: per.period === 'cumulative' ? 'cumulative' : 'month', label: String(per.label || '').slice(0, 60), generated_t: gen, reported_used_t: rep ?? used, by_class_t: by, rows, flags };
    if (gen > 0) {
      r.official_pct = Math.round((rep ?? used) / gen * 10000) / 100;
      r.product_reuse_pct = Math.round(by.product / gen * 10000) / 100;
    }
    out.periods.push(r);
  }
  out.matches = findPlant(out.station, out.capacity_mw);
  return out;
}

module.exports = { classify, findPlant, audit, RULES };
