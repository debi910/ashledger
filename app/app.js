// AshLedger front end. All numbers come from data/*.json, built by run_all.sh (pipeline/ and eval/).
const $ = s => document.querySelector(s);
const fmt = (x, d = 2) => x == null || isNaN(x) ? '—' : Number(x).toLocaleString('en-IN', { maximumFractionDigits: d, minimumFractionDigits: d });
const mt = lmt => lmt / 10; // 1 lakh tonnes = 0.1 million tonnes
const esc = s => String(s).replace(/[&<>"']/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
const safeUrl = u => /^https:\/\//.test(u) ? u : '#';
const COLORS = [[50, '#d93a3f', 'under 50%'], [80, '#f08a4b', '50-80%'], [100, '#c9cf5f', '80-100%'], [Infinity, '#00a862', '100% or more']];
const colorFor = p => COLORS.find(c => p < c[0])[1];
const dot = p => `<i class="dot" style="background:${colorFor(p)}"></i>`;
const REUSE = 'honest_p50'; // displayed product-reuse estimate (median of calibrated range)
let NAT, mode = REUSE, plants = [], markers = new Map(), map, EXACT = new Set();

Promise.all(['data/national.json', 'data/plants.json', 'data/breach_eval.json', 'data/breaches.json', 'data/bunching.json', 'data/mass_balance.json', 'data/backtest.json']
  .map(u => fetch(u).then(r => r.json()))).then(([nat, pl, ev, br, bu, mb, bt]) => {
  NAT = nat;
  plants = pl.map(p => ({ ...p, disposed_est: Math.max(0, p.ash_util_lmt - p[REUSE] / 100 * p.ash_gen_lmt), gap: p.official_pct - p[REUSE] }));
  hero(nat); lever(nat); initMap(); drawMarkers(); legend(); table();
  standards(nat, plants); bunching(bu); massBalance(mb); satellite(); scorer(); breaches(ev, br); backtest(bt);
  const u = nat.uncertainty;
  $('#m-fine-off').textContent = `₹${fmt(u.plant_fine_cr_official_basis, 0)} crore`;
  $('#m-fine-hon').textContent = `₹${fmt(u.plant_fine_cr[1], 0)} crore, 90% range ₹${fmt(u.plant_fine_cr[0], 0)}-${fmt(u.plant_fine_cr[2], 0)} crore`;
});

function hero(n) {
  const u = n.uncertainty;
  $('#h-off').textContent = fmt(n.official_pct) + '%';
  $('#h-hon').textContent = fmt(n.honest_pct) + '%';
  $('#h-disp').textContent = fmt(mt(n.disposal_lmt), 1) + ' million tonnes';
  $('#h-share').textContent = fmt(n.disposal_share * 100, 1) + '%';
  $('#h-fine').textContent = '₹' + fmt(u.plant_fine_cr[1] - u.plant_fine_cr_official_basis, 0) + ' cr';
  $('#h-co2').textContent = fmt(n.disposal_lmt * 0.25 * 1e5 * n.co2_per_t_clinker / 1e6, 1) + ' Mt';
  flow(n); countUp();
}

function lever(n) {
  const upd = () => {
    const f = $('#slider').value / 100, moved = n.disposal_lmt * f;
    const co2 = moved * 1e5 * n.co2_per_t_clinker / 1e6;
    const hon = (n.util_lmt - n.disposal_lmt + moved) / n.gen_lmt * 100;
    $('#s-pct').textContent = Math.round(f * 100) + '%';
    $('#s-t').textContent = fmt(mt(moved), 1);
    $('#s-co2').textContent = fmt(co2, 1);
    $('#s-fine').textContent = '₹' + fmt(moved * 10, 0);
    $('#s-hon').textContent = fmt(hon, 1) + '%';
    const sl = $('#slider'); sl.style.setProperty('--p', sl.value + '%');
    const top = 110;
    $('#m-reuse').textContent = fmt(hon, 1) + '%'; $('#m-reuse-bar').style.width = Math.min(hon, top) / top * 100 + '%';
    $('#m-100').style.left = 100 / top * 100 + '%';
    const left = n.disposal_lmt - moved;
    $('#m-dump').textContent = fmt(mt(left), 1) + ' Mt'; $('#m-dump-bar').style.width = left / n.disposal_lmt * 100 + '%';
    $('#s-ctx').textContent = `Today ${fmt(mt(n.avenues['Cement (PPC)']), 1)} million tonnes of ash already go into cement (CEA Table 3.2). This scenario adds ${fmt(mt(moved), 1)} million tonnes, ${fmt(moved / n.avenues['Cement (PPC)'] * 100, 0)}% more than today.`;
  };
  $('#slider').oninput = upd; upd();
}

function initMap() {
  map = L.map('map', { scrollWheelZoom: false }).setView([22.5, 80.5], 5);
  L.tileLayer('https://tile.openstreetmap.org/{z}/{x}/{y}.png', {
    attribution: '&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> contributors', maxZoom: 12, className: 'base-tiles'
  }).addTo(map);
  $('#t-off').onclick = () => setMode('official_pct');
  $('#t-hon').onclick = () => setMode(REUSE);
  const un = plants.filter(p => p.lat == null);
  $('#unmapped').textContent = `Not on the map (newer plants with no coordinates in CEA's 2024-25 list): ` +
    un.map(p => `${titleCase(p.plant)} (${fmt(p.official_pct)}%)`).join(', ') + '. They are in the table below.';
}

function setMode(m) {
  mode = m;
  $('#t-off').classList.toggle('on', m === 'official_pct'); $('#t-off').setAttribute('aria-pressed', m === 'official_pct');
  $('#t-hon').classList.toggle('on', m === REUSE); $('#t-hon').setAttribute('aria-pressed', m === REUSE);
  drawMarkers();
}

function drawMarkers() {
  markers.forEach(m => m.remove()); markers.clear();
  plants.filter(p => p.lat != null).sort((a, b) => b.ash_gen_lmt - a.ash_gen_lmt).forEach(p => {
    const m = L.circleMarker([p.lat, p.lon], {
      radius: 3 + Math.sqrt(p.ash_gen_lmt) * 1.6, color: '#ffffff', weight: 1,
      fillColor: colorFor(p[mode]), fillOpacity: .82
    }).addTo(map);
    m.bindTooltip(`${esc(titleCase(p.plant))}: ${fmt(p[mode])}%`);
    m.on('click', () => showCard(p));
    markers.set(p.id, m);
  });
}

function legend() {
  $('#legend').innerHTML = COLORS.map(c => `<span><i style="background:${c[1]}"></i>${c[2]}</span>`).join('');
}

function showCard(p) {
  const DISP = ['Mine', 'Low Lying Area', 'Overburden'];
  const av = p.avenues.map(([n, v]) => `<div class="k"><span>${esc(n)}${DISP.includes(n) ? ' <span class="tag proxy">DISPOSAL</span>' : ''}</span><b>${fmt(v)}%</b></div>`).join('');
  $('#card').innerHTML = `
    <h3>${esc(titleCase(p.plant))}</h3>${EXACT.has(p.plant) ? '<span class="badge">Reports exactly 100.00%</span>' : ''}
    <div class="muted">${esc(p.utility)} · ${esc(p.state)} · ${esc(p.sector)} · ${fmt(p.capacity_mw, 0)} MW</div>
    <div class="pct2"><div><div class="muted small">Official</div><div class="v">${fmt(p.official_pct)}%</div></div>
      <div><div class="muted small">Product reuse (estimate)</div><div class="v">${dot(p[REUSE])}${fmt(p[REUSE], 1)}%</div><div class="small muted">range ${fmt(p.honest_p05, 1)}-${fmt(p.honest_p95, 1)}%</div></div></div>
    <div class="k"><span>Ash generated <span class="tag real">REAL</span></span><b>${fmt(mt(p.ash_gen_lmt))} Mt</b></div>
    <div class="k"><span>Ash reported used <span class="tag real">REAL</span></span><b>${fmt(mt(p.ash_util_lmt))} Mt</b></div>
    <div class="k"><span>Of which dumped <span class="tag proxy">ESTIMATE</span></span><b>${fmt(mt(p.disposed_est))} Mt</b></div>
    <div class="k"><span>Fine at ₹1,000/t: official → if dumping didn't count</span><b>₹${fmt(p.official_fine_cr, 0)} → ₹${fmt(p.fine_cr_p50, 0)} cr</b></div>
    <p class="small muted" style="margin:10px 0 4px">Mix of uses for ${esc(p.avenue_src.replace('/', ', '))} plants, FY 2024-25 (group average, top three):</p>
    ${av || '<p class="small muted">No group data.</p>'}
    <p class="small muted">The estimate assumes this plant matches its group (mix from CEA 2024-25 report, Table 4.2). Plant figures: CEA Year Book 2026, Table ${esc(p.yb_table)}, p.${p.yb_page}.</p>`;
}

function table() {
  const draw = () => {
    const k = $('#sort').value;
    const rows = [...plants].sort((a, b) => b[k] - a[k]).slice(0, 20);
    $('#rank tbody').innerHTML = rows.map((p, i) => `<tr tabindex="0" data-id="${p.id}"><td>${i + 1}</td><td>${esc(titleCase(p.plant))}</td><td>${esc(p.state)} · ${esc(p.sector)}</td>
      <td class="n">${fmt(mt(p.ash_gen_lmt))}</td><td class="n">${fmt(p.official_pct)}%</td>
      <td class="n">${dot(p[REUSE])}<b>${fmt(p[REUSE], 1)}%</b> <span class="small muted">(${fmt(p.honest_p05, 0)}-${fmt(p.honest_p95, 0)})</span></td>
      <td class="n">${fmt(p.official_fine_cr, 0)} → <b>${fmt(p.fine_cr_p50, 0)}</b></td></tr>`).join('');
    $('#rank tbody').querySelectorAll('tr').forEach(tr => {
      const open = () => {
        const p = plants.find(x => x.id == tr.dataset.id); showCard(p);
        if (p.lat != null) map.setView([p.lat, p.lon], 8);
        $('#map-sec').scrollIntoView({ behavior: 'smooth' });
      };
      tr.onclick = open; tr.onkeydown = e => { if (e.key === 'Enter') open(); };
    });
  };
  $('#sort').onchange = draw; draw();
}

function standards(n, pl) {
  const below = grp => grp.filter(p => p.official_pct < 80).length;
  const belowR = grp => grp.filter(p => p[REUSE] < 80).length;
  const row = (name, o, grp) => `<tr><td>${name}</td><td class="n">${fmt(o.official_pct)}%</td><td class="n"><b>${fmt(o.eu_recycling_pct)}%</b></td><td class="n">${fmt(o.product_reuse_excl_roads_pct)}%</td><td class="n">${below(grp)} → <b>${belowR(grp)}</b> of ${grp.length}</td></tr>`;
  $('#stbl tbody').innerHTML = row('India', { official_pct: n.official_pct, ...n.standards }, pl) +
    n.sectors.map(s => row(s.sector + ' sector', s, pl.filter(p => p.sector === s.sector))).join('');
}

function bunching(b) {
  const W = 640, H = 260, m = { l: 34, r: 10, t: 12, b: 30 };
  const bins = b.hist.bins, ob = b.hist.observed, cf = b.hist.counterfactual;
  const ymax = Math.max(...ob) * 1.05, bw = (W - m.l - m.r) / bins.length;
  const X = i => m.l + i * bw, Y = v => H - m.b - v / ymax * (H - m.t - m.b);
  let svg = `<svg viewBox="0 0 ${W} ${H}" role="img" aria-label="Histogram of plant utilisation percent with fitted smooth curve">`;
  [0, 10, 20, 30, 40].filter(v => v < ymax).forEach(v => svg += `<line x1="${m.l}" x2="${W - m.r}" y1="${Y(v)}" y2="${Y(v)}" stroke="#e3e6ea"/><text x="${m.l - 6}" y="${Y(v) + 4}" font-size="10" text-anchor="end" fill="#5d6470">${v}</text>`);
  bins.forEach((c, i) => {
    const inW = c >= b.window[0] && c < b.window[1];
    if (ob[i] > 0) svg += `<rect x="${X(i) + 1}" y="${Y(ob[i])}" width="${bw - 2}" height="${H - m.b - Y(ob[i])}" rx="1.5" fill="${inW ? '#d93a3f' : '#c5cad1'}"><title>${c - 0.5}-${c + 0.5}%: ${ob[i]} plants (smooth curve expects ${cf[i].toFixed(1)})</title></rect>`;
  });
  svg += `<polyline fill="none" stroke="#0b0d10" stroke-width="2" points="${bins.map((c, i) => `${X(i) + bw / 2},${Y(cf[i])}`).join(' ')}"/>`;
  [50, 75, 100, 125, 150].forEach(v => { const i = v - bins[0] + 0.5; svg += `<text x="${X(i)}" y="${H - 10}" font-size="10" text-anchor="middle" fill="#5d6470">${v}%</text>`; });
  svg += `</svg><div class="legend"><span><i style="background:#c5cad1"></i>plants per 1-point bin</span><span><i style="background:#d93a3f"></i>99-101% window</span><span><i style="background:#0b0d10;border-radius:0;height:2px"></i>smooth curve</span></div>`;
  $('#hist').innerHTML = svg;
  $('#bunch-out').innerHTML = `<div class="bstat"><div class="v">${b.observed_in_window} vs ${fmt(b.counterfactual_in_window, 1)}</div><div class="small muted">plants in the 99-101% window, observed vs expected from the smooth curve (${b.ratio}×)</div></div>
    <div class="k"><span>Excess plants (95% bootstrap interval)</span><b>${fmt(b.excess, 1)} (${fmt(b.excess_ci95[0], 1)}-${fmt(b.excess_ci95[1], 1)})</b></div>
    <div class="k"><span>Report exactly 100.00%</span><b>${b.exact_100} plants</b></div>
    <div class="k"><span>Holds across 15 curve choices</span><b>${b.robust_min_ratio}× or more</b></div>
    <div class="k"><span>Jump just above 100%? (Cattaneo-Jansson-Ma test)</span><b>No, p = ${b.cjm_p}</b></div>
    <p class="small muted">Plants are not nudged just over 100%. A large group reports ash used as exactly equal to ash made.</p>`;
  EXACT = new Set(b.exact_100_plants);
  $('#exact-list').textContent = b.exact_100_plants.map(titleCase).join(', ') + '.';
}

const IMPORTED = /MUNDRA|UDUPI|SALAYA|SIMHAPURI|THAMMINAPATNAM|SEMBCORP|HINDUJA|ILFS|MUTIARA|SEPC|OPG|TROMBAY|DAHANU|^APL$|HALDIA|BUDGE|VIJAYANAGAR|JSW/i;
function massBalance(rows) {
  const r = rows.filter(r => r.sector !== 'All' && r.flag !== 'in range').sort((a, b) => a.implied_ash_pct - b.implied_ash_pct);
  $('#mbtbl tbody').innerHTML = r.map(x => {
    const grp = plants.filter(p => p.state === x.state && p.sector === x.sector);
    const imp = grp.filter(p => IMPORTED.test(p.plant)).map(p => titleCase(p.plant));
    const why = x.flag === 'above 50%' ? 'Above CEA\'s own 50% ceiling: possibly an error in the source table.'
      : [x.lignite_plants.length ? 'Lignite: ' + x.lignite_plants.map(titleCase).join(', ') : '', imp.length ? 'Coastal plants likely on imported coal: ' + imp.join(', ') : ''].filter(Boolean).join('. ') || 'No lignite or coastal plant: worth asking why.';
    return `<tr><td>${esc(x.state)} · ${esc(x.sector)}</td><td class="n">${fmt(mt(x.coal_lmt))}</td><td class="n">${fmt(mt(x.ash_gen_lmt))}</td>
      <td class="n"><b>${fmt(x.implied_ash_pct, 1)}%</b></td><td class="n">${fmt(x.official_pct)}%</td><td class="small">${esc(why)}</td></tr>`;
  }).join('');
}

// Satellite pairs: cloud-free dry-season dates from NASA GIBS HLS S30 (checked < 0.3% cloud pixels).
const SAT = [
  { key: 'SASAN POWER LIMITED', name: 'Sasan, Madhya Pradesh', lat: 23.962, lon: 82.64, dates: ['2019-02-05', '2026-02-03'],
    note: 'Site of the April 2020 dyke breach. The eastern ash compartment looks almost fully covered with dry ash by 2026.' },
  { key: 'O.P. JINDAL SUPER TPP(STAGE-II)', name: 'Tamnar (OP Jindal), Chhattisgarh', lat: 22.12, lon: 83.456, dates: ['2019-02-10', '2026-02-08'],
    note: 'The ash pond north of the plant is still in use in 2026 and still holds water and ash.' },
];
const gibs = (lat, lon, d, h = 0.035, px = 512) => `https://gibs.earthdata.nasa.gov/wms/epsg4326/best/wms.cgi?SERVICE=WMS&REQUEST=GetMap&VERSION=1.3.0&LAYERS=HLS_S30_Nadir_BRDF_Adjusted_Reflectance&STYLES=&CRS=EPSG:4326&BBOX=${lat - h},${lon - h},${lat + h},${lon + h}&WIDTH=${px}&HEIGHT=${px}&FORMAT=image/jpeg&TIME=${d}`;
function satellite() {
  $('#sat').innerHTML = SAT.map(s => {
    const p = plants.find(x => x.plant === s.key);
    const nums = p ? `Official ${fmt(p.official_pct)}%; product-reuse estimate ${fmt(p[REUSE], 1)}% (group estimate). ` : '';
    return `<div><h3>${s.name}</h3><div class="pair">${s.dates.map(d => `<figure><img loading="lazy" alt="${s.name} on ${d}, true-colour satellite image" src="${gibs(s.lat, s.lon, d)}"><figcaption>${d}</figcaption></figure>`).join('')}</div><p class="small">${nums}${s.note}</p></div>`;
  }).join('');
}

// Plant disclosure scorer. Sample = NLC TPS-II Expansion, March 2026 monthly report (tonnes).
const FIELDS = [
  ['gen', 'Ash generated (fly + bottom ash), t', '', 15242.96],
  ['bricks', 'Bricks / blocks / tiles', 'r', 9739.92], ['cement', 'Cement and concrete', 'r', 0],
  ['roads', 'Roads and embankments', 'r', 0], ['other_r', 'Geopolymer, agriculture, export', 'r', 0],
  ['grey', 'Recirculated, dyke raising, other', 'g', 5503.04],
  ['lowland', 'Low-lying land reclamation', 'd', 0], ['mine', 'Mine filling / overburden', 'd', 0],
  ['pond', 'Sent to ash pond', 'd', 0],
];
function scorer() {
  $('#form').innerHTML = FIELDS.map(([k, l, c, v]) => `<label class="${c} ${k === 'gen' ? 'full' : ''}"><span>${l}</span><input type="number" min="0" step="any" id="f-${k}" value="${v}"></label>`).join('') +
    `<div class="full small muted">Green = product reuse, gold = grey zone, red = disposal. Sample: bottom ash "reused as bed material in CFBC boiler" is filed under grey.</div>
     <div class="full"><button type="button" id="f-clear">Clear to enter your own</button> <button type="button" id="f-sample">Load NLC sample</button></div>`;
  const calc = () => {
    const g = k => +($('#f-' + k).value || 0);
    const gen = g('gen'), r = g('bricks') + g('cement') + g('roads') + g('other_r'), gr = g('grey'), d = g('lowland') + g('mine') + g('pond');
    const used = r + gr + g('lowland') + g('mine');
    const pc = x => gen ? x / gen * 100 : 0;
    const tot = Math.max(r + gr + d, 1);
    $('#score-out').innerHTML = gen ? `
      <h3>Result</h3>
      <div class="k"><span>Would be reported as "utilised"</span><b>${fmt(pc(used))}%</b></div>
      <div class="k"><span>Product reuse only</span><b>${fmt(pc(r))}%</b></div>
      <div class="k"><span>Product reuse + grey zone</span><b>${fmt(pc(r + gr))}%</b></div>
      <div class="k"><span>Disposed (land, mines, pond)</span><b>${fmt(pc(d))}%</b></div>
      <div class="stack"><i style="width:${r / tot * 100}%;background:var(--reuse)"></i><i style="width:${gr / tot * 100}%;background:var(--grey)"></i><i style="width:${d / tot * 100}%;background:var(--dump)"></i></div>
      <p class="small muted">Computed in your browser. Nothing is sent anywhere.</p>` : '<p class="muted">Enter ash generated to score.</p>';
  };
  $('#form').oninput = calc;
  $('#f-clear').onclick = () => { FIELDS.forEach(([k]) => $('#f-' + k).value = ''); calc(); };
  $('#f-sample').onclick = () => { FIELDS.forEach(([k, , , v]) => $('#f-' + k).value = v); calc(); };
  calc();
}

function breaches(ev, br) {
  const by = Object.fromEntries(br.map(b => [b.yearbook_plant + b.date, b]));
  $('#btable tbody').innerHTML = ev.rows.map(r => {
    const b = by[r.plant + r.date], p = plants.find(x => x.plant === r.plant);
    return `<tr><td>${r.date}</td><td>${esc(titleCase(r.plant))}</td><td>${esc(b.event)} <a href="${safeUrl(b.source_url)}" target="_blank" rel="noopener">source</a></td><td class="n">${fmt(r.official_pct)}%</td><td class="n">${fmt(p ? p[REUSE] : null, 1)}%</td></tr>`;
  }).join('');
  $('#verdict').textContent = `Ranked among 196 plants, these seven sit in the top quarter ${ev.topq_official}/7 times by low official %, ${ev.topq_unreused}/7 by ash not reused, and ${ev.topq_size}/7 by plant size alone. Size explains it as well as our numbers, so we make no prediction claim.`;
}

function titleCase(s) {
  return s.length > 4 && s === s.toUpperCase()
    ? s.toLowerCase().replace(/\b([a-z])/g, c => c.toUpperCase()).replace(/\b(Tps|Tpp|Stpp|Ntpc|Nlc|Apl|Balco|Kmpcl|Dspm|Sccl|Igstps|Svppl|Mccpl|Trn|Ii|Iii|Op|Ltd)\b/gi, w => w.toUpperCase())
    : s;
}

function backtest(b) {
  const names = {
    'M1 ours-v1': 'AshLedger (last year\'s mix for the state and sector)',
    'B2 sector': 'Sector average, same year',
    'B1 national': 'National average (22%)',
    'B3 over-100': 'Trust the official % (only ash above 100% was dumped)'
  };
  const order = ['M1 ours-v1', 'B2 sector', 'B1 national', 'B3 over-100'];
  const ms = order.map(k => b.metrics.find(x => x.method === k));
  const worst = Math.max(...ms.map(m => m.wmae_pp));
  $('#bt-scores').innerHTML = ms.map((m, i) => `<div class="score${i === 0 ? ' win' : ''}${m.wmae_pp === worst ? ' worst' : ''}"><div class="lbl">${esc(names[m.method])}<br><span class="muted small">ranks states ${m.spearman < 0 ? 'backwards' : 'right'}: rho ${fmt(m.spearman, 2)}</span></div><div class="v">${fmt(m.wmae_pp, 1)}</div><div class="bar"><i data-w="${m.wmae_pp / worst * 100}" style="width:0"></i></div></div>`).join('');
  const ours = ms[0], sec = ms[1], g = b.gap_vs_sector_pp_ci95;
  $('#bt-sum').innerHTML = `AshLedger misses a state's real dumping share by <b>${fmt(ours.wmae_pp, 1)} points</b>, against ${fmt(sec.wmae_pp, 1)} for the best simple guess: ${fmt(g[1], 1)} points better (95% bootstrap interval ${fmt(g[0], 1)} to ${fmt(g[2], 1)}). Errors weighted by ash used; rho is Spearman's rank correlation across 17 states.`;
  const MAX = 70, X = v => Math.min(v, MAX) / MAX * 100;
  const rows = b.per_state.slice().sort((x, y) => y.truth_pct - x.truth_pct);
  $('#db').innerHTML = rows.map(r => {
    const t = r.truth_pct, o = r['M1 ours-v1'], s = r['B2 sector'];
    return `<div class="db-row" title="${esc(r.state)}: real ${fmt(t, 0)}%, AshLedger ${fmt(o, 1)}%, sector average ${fmt(s, 1)}%"><div class="nm">${esc(r.state)}</div><div class="db-trk">${[0, 20, 40, 60].map(v => `<i class="gl" style="left:${X(v)}%"></i>`).join('')}<i class="ln" data-a="${X(Math.min(t, o))}" data-b="${Math.abs(X(o) - X(t))}" style="left:${X(Math.min(t, s))}%;width:${Math.abs(X(s) - X(t))}%"></i><i class="p base" style="left:${X(s)}%"></i><i class="p truth" style="left:${X(t)}%"></i><i class="p ours" data-x="${X(o)}" style="left:${X(s)}%"></i></div><div class="val">${fmt(t, 0)}%</div></div>`;
  }).join('');
  $('#db-axis').innerHTML = `<div></div><div>${[0, 20, 40, 60].map(v => `<span style="left:${X(v)}%">${v}%</span>`).join('')}</div><div></div>`;
  const play = () => {
    document.querySelectorAll('#db .ours').forEach(e => e.style.left = e.dataset.x + '%');
    document.querySelectorAll('#db .ln').forEach(e => { e.style.left = e.dataset.a + '%'; e.style.width = e.dataset.b + '%'; });
    document.querySelectorAll('#bt-scores .bar i').forEach(e => e.style.width = e.dataset.w + '%');
  };
  onView($('#backtest'), play);
}

// Run fn once when el scrolls into view (or at once if the observer is unavailable or motion is reduced).
function onView(el, fn) {
  if (!('IntersectionObserver' in window) || matchMedia('(prefers-reduced-motion: reduce)').matches) return fn();
  const io = new IntersectionObserver(es => { if (es.some(e => e.isIntersecting)) { io.disconnect(); setTimeout(fn, 150); } }, { threshold: 0.25 });
  io.observe(el);
}

function countUp() {
  if (matchMedia('(prefers-reduced-motion: reduce)').matches) return;
  document.querySelectorAll('[data-count]').forEach(el => {
    const end = +el.dataset.count, dec = +el.dataset.dec || 0, suf = el.dataset.suf || '', t0 = performance.now(), D = 900;
    const step = t => { const k = Math.min(1, (t - t0) / D), e = 1 - (1 - k) ** 3; el.textContent = fmt(end * e, dec) + suf; if (k < 1) requestAnimationFrame(step); };
    requestAnimationFrame(step);
  });
}

const FLOW = [
  ['Roads & flyovers', 'Roads', 'p', '#00a862'], ['Cement (PPC)', 'Cement', 'p', '#008f53'], ['Bricks/blocks/tiles', 'Bricks', 'p', '#3fbf85'],
  ['Concrete (cement replacement)', 'Concrete', 'p', '#7fd4ab'], ['Geopolymer products', 'Geopolymer', 'p', '#a7e3c4'], ['Hydro dams', 'Dams', 'p', '#a7e3c4'], ['Sintered aggregate', 'Aggregate', 'p', '#a7e3c4'],
  ['Agriculture/wasteland', 'Agriculture', 'o', '#c5cad1'], ['Export', 'Export', 'o', '#c5cad1'], ['Others', 'Other', 'o', '#c5cad1'],
  ['Mine filling', 'Mine filling', 'd', '#d93a3f'], ['Low-lying land reclamation', 'Low-lying land', 'd', '#ec7f82'], ['Overburden dumps', 'Overburden', 'd', '#f6b8ba']
];

function flow(n) {
  const el = $('#flow'), tot = n.util_lmt, P = v => v / tot * 100;
  let x = 0, segs = '', dumpX = null;
  FLOW.forEach(([k, label, cls, col], i) => {
    const v = n.avenues[k] || 0; if (!v) return;
    if (cls === 'd' && dumpX === null) dumpX = x;
    segs += `<div class="seg${cls === 'd' ? ' dump' : ''}${cls !== 'p' || col === '#a7e3c4' || col === '#7fd4ab' ? ' light' : ''}" data-col="${col}" data-tip="${esc(label)}: ${fmt(mt(v), 1)} Mt (${fmt(v / n.gen_lmt * 100, 1)}% of ash generated)" style="left:${P(x)}%;width:${P(v)}%;background:${col};animation-delay:${i * 45}ms"><span>${esc(label)}</span><small>${fmt(mt(v), 1)} Mt</small></div>`;
    x += v;
  });
  const ticks = [0, 100, 200, 300].map(t => `<span style="left:${P(t * 10)}%">${t}${t ? '' : ' Mt'}</span>`).join('');
  el.innerHTML = `<div class="axis">${ticks}</div><div class="pit" style="left:${P(dumpX)}%;right:0"></div><div class="ground"></div><div class="ground-l">Ground level</div>${segs}<div class="pit-l" style="right:8px">Into the ground: ${fmt(mt(n.disposal_lmt), 1)} Mt</div><div class="gen" style="left:${P(n.gen_lmt)}%"><b>All ash generated, ${fmt(mt(n.gen_lmt), 1)} Mt</b></div><div class="flow-tip" id="flow-tip"></div>`;
  $('#flow-key').innerHTML = `<span><i style="background:#00a862"></i>Into products, ${fmt(mt(n.util_lmt - n.disposal_lmt), 1)} Mt</span><span><i style="background:#d93a3f"></i>Dumped in mines, low land and overburden, ${fmt(mt(n.disposal_lmt), 1)} Mt</span><span><i style="background:#c5cad1"></i>Other or unverified</span>`;
  const fit = () => el.querySelectorAll('.seg').forEach(s => s.classList.toggle('nolab', s.offsetWidth < 70));
  fit(); new ResizeObserver(fit).observe(el);
  const tip = $('#flow-tip');
  el.addEventListener('mousemove', e => {
    const s = e.target.closest('.seg'); if (!s) { tip.style.opacity = 0; return; }
    const r = el.getBoundingClientRect(); tip.textContent = s.dataset.tip;
    tip.style.left = Math.max(110, Math.min(r.width - 110, e.clientX - r.left)) + 'px'; tip.style.top = (e.clientY - r.top - 12) + 'px'; tip.style.opacity = 1;
  });
  el.addEventListener('mouseleave', () => tip.style.opacity = 0);
  const set = real => {
    el.classList.toggle('real', real);
    $('#fv-real').setAttribute('aria-pressed', real); $('#fv-off').setAttribute('aria-pressed', !real);
    el.querySelectorAll('.seg.dump').forEach(s => s.style.background = real ? s.dataset.col : '#7fd4ab');
  };
  $('#fv-off').onclick = () => set(false); $('#fv-real').onclick = () => set(true);
  if (matchMedia('(prefers-reduced-motion: reduce)').matches) return set(true);
  set(false); el.classList.add('boot');
  setTimeout(() => { el.classList.remove('boot'); set(true); }, 1500);
}

// sticky bar: reading progress and the section in view
(() => {
  const bar = document.getElementById('progress');
  let ticking = false;
  addEventListener('scroll', () => {
    if (ticking) return; ticking = true;
    requestAnimationFrame(() => { const h = document.documentElement; bar.style.transform = `scaleX(${h.scrollTop / Math.max(1, h.scrollHeight - h.clientHeight)})`; ticking = false; });
  }, { passive: true });
  if (!('IntersectionObserver' in window)) return;
  const links = [...document.querySelectorAll('.top nav a')];
  const spy = new IntersectionObserver(es => es.forEach(e => { if (e.isIntersecting) links.forEach(a => a.classList.toggle('on', a.getAttribute('href') === '#' + e.target.id)); }), { rootMargin: '-45% 0px -50% 0px' });
  links.forEach(a => { const s = document.querySelector(a.getAttribute('href')); if (s) spy.observe(s); });
})();
