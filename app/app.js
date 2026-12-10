// AshLedger front end. All numbers come from data/*.json, built by pipeline/ and eval/.
const $ = s => document.querySelector(s);
const fmt = (x, d = 2) => x == null ? '—' : Number(x).toLocaleString('en-IN', { maximumFractionDigits: d, minimumFractionDigits: d });
const COLORS = [[50, '#a8322b', 'under 50%'], [80, '#e07b39', '50-80%'], [100, '#c9b458', '80-100%'], [Infinity, '#3f6e5a', '100% or more']];
const colorFor = p => COLORS.find(c => p < c[0])[1];
let NAT, mode = 'honest_pct', plants = [], markers = new Map(), map;

Promise.all(['data/national.json', 'data/plants.json', 'data/breach_eval.json', 'data/breaches.json']
  .map(u => fetch(u).then(r => r.json()))).then(([nat, pl, ev, br]) => {
  plants = pl; NAT = nat;
  hero(nat); lever(nat); initMap(); drawMarkers(); legend(); table(); scorer(); breaches(ev, br);
  const cap = pl.reduce((s, p) => s + p.disposed_lmt, 0) / nat.disposal_lmt;
  $('#m-cap').textContent = Math.round(cap * 100) + '%';
});

function hero(n) {
  $('#h-off').textContent = fmt(n.official_pct) + '%';
  $('#h-hon').textContent = fmt(n.honest_pct) + '%';
  $('#h-disp').textContent = fmt(n.disposal_lmt);
  $('#h-share').textContent = fmt(n.disposal_share * 100, 1) + '%';
  $('#h-fine').textContent = '₹' + fmt(n.fine_cr, 0) + ' crore';
  $('#h-co2').textContent = fmt(n.co2_mt_if_all_dumped_to_cement, 0) + ' Mt CO2';
  $('#sectors').innerHTML = n.sectors.map(s => `
    <div class="sec"><h3>${s.sector} sector plants</h3>
      <div class="row"><span>Official</span><span>${fmt(s.official_pct)}%</span></div>
      <div class="bar"><i style="width:${Math.min(100, s.official_pct)}%;background:#8f897e"></i></div>
      <div class="row"><span>Honest</span><span>${fmt(s.honest_pct)}%</span></div>
      <div class="bar"><i style="width:${Math.min(100, s.honest_pct)}%;background:#f59e6b"></i></div>
      <div class="big">${fmt(s.disposal_share * 100, 1)}% of its "utilised" ash was dumped (${fmt(s.disposal_lmt)} LMT) · fine exposure ₹${fmt(s.fine_cr, 0)} cr</div>
    </div>`).join('');
}

function lever(n) {
  const upd = () => {
    const f = $('#slider').value / 100, moved = n.disposal_lmt * f;
    const co2 = moved * 1e5 * n.co2_per_t_clinker / 1e6;
    const fine = moved * 10;
    const hon = (n.util_lmt - n.disposal_lmt + moved) / n.gen_lmt * 100;
    $('#s-pct').textContent = Math.round(f * 100) + '%';
    $('#s-t').textContent = fmt(moved, 0);
    $('#s-co2').textContent = fmt(co2, 1);
    $('#s-fine').textContent = '₹' + fmt(fine, 0);
    $('#s-hon').textContent = fmt(hon, 1) + '%';
    $('#s-ctx').textContent = `Today ${fmt(n.avenues['Cement (PPC)'], 0)} lakh tonnes of ash already go into cement (CEA Table 3.2). This scenario adds ${fmt(moved, 0)} lakh tonnes on top, ${fmt(moved / n.avenues['Cement (PPC)'] * 100, 0)}% more than today. 1 lakh tonnes = 100,000 t.`;
  };
  $('#slider').oninput = upd; upd();
}

function initMap() {
  map = L.map('map', { scrollWheelZoom: false }).setView([22.5, 80.5], 5);
  L.tileLayer('https://{s}.basemaps.cartocdn.com/light_all/{z}/{x}/{y}{r}.png', {
    attribution: '&copy; OpenStreetMap contributors &copy; CARTO', subdomains: 'abcd', maxZoom: 12
  }).addTo(map);
  $('#t-off').onclick = () => setMode('official_pct');
  $('#t-hon').onclick = () => setMode('honest_pct');
  const un = plants.filter(p => p.lat == null);
  $('#unmapped').textContent = `Not on the map (newer plants with no coordinates in CEA's 2024-25 list): ` +
    un.map(p => `${titleCase(p.plant)} (${fmt(p.official_pct)}%)`).join(', ') + '. They are in the table below.';
}

function setMode(m) {
  mode = m;
  $('#t-off').classList.toggle('on', m === 'official_pct');
  $('#t-hon').classList.toggle('on', m === 'honest_pct');
  drawMarkers();
}

function drawMarkers() {
  markers.forEach(m => m.remove()); markers.clear();
  plants.filter(p => p.lat != null).sort((a, b) => b.ash_gen_lmt - a.ash_gen_lmt).forEach(p => {
    const m = L.circleMarker([p.lat, p.lon], {
      radius: 3 + Math.sqrt(p.ash_gen_lmt) * 1.6, color: '#1f1d1a', weight: .6,
      fillColor: colorFor(p[mode]), fillOpacity: .82
    }).addTo(map);
    m.bindTooltip(`${titleCase(p.plant)}: ${fmt(p[mode])}%`);
    m.on('click', () => showCard(p));
    markers.set(p.id, m);
  });
}

function legend() {
  $('#legend').innerHTML = COLORS.map(c => `<span><i style="background:${c[1]}"></i>${c[2]}</span>`).join('');
}

function showCard(p) {
  const av = p.avenues.map(([n, v]) => `<div class="k"><span>${n}${['Mine', 'Low Lying Area', 'Overburden'].includes(n) ? ' <span class="tag proxy">DISPOSAL</span>' : ''}</span><b>${fmt(v)}%</b></div>`).join('');
  $('#card').innerHTML = `
    <h3>${titleCase(p.plant)}</h3>
    <div class="muted">${p.utility} · ${p.state} · ${p.sector}${p.sector_src === 'guess' ? ' (sector inferred from owner)' : ''} · ${fmt(p.capacity_mw, 0)} MW</div>
    <div class="pct2"><div><div class="muted small">Official</div><div class="v">${fmt(p.official_pct)}%</div></div>
      <div><div class="muted small">Honest</div><div class="v" style="color:${colorFor(p.honest_pct)}">${fmt(p.honest_pct)}%</div></div></div>
    <div class="k"><span>Ash generated <span class="tag real">REAL</span></span><b>${fmt(p.ash_gen_lmt)} LMT</b></div>
    <div class="k"><span>Ash reported used <span class="tag real">REAL</span></span><b>${fmt(p.ash_util_lmt)} LMT</b></div>
    <div class="k"><span>Of which dumped <span class="tag proxy">PROXY</span></span><b>${fmt(p.disposed_lmt)} LMT</b></div>
    <div class="k"><span>Not reused this year <span class="tag proxy">PROXY</span></span><b>${fmt(p.unaccounted_lmt)} LMT</b></div>
    <div class="k"><span>Fine exposure at ₹1,000/t, official → honest</span><b>₹${fmt(p.official_fine_cr, 0)} → <span style="color:var(--dump)">₹${fmt(p.fine_cr, 0)}</span> cr</b></div>
    <p class="small muted" style="margin:10px 0 4px">Top uses for ${p.avenue_src.replace('/', ', ')} plants, FY 2024-25 (group average):</p>
    ${av || '<p class="small muted">No group data.</p>'}
    <p class="small muted">Source: CEA Year Book 2026, Table ${p.yb_table}, p.${p.yb_page}. 1 LMT = 1 lakh tonnes = 100,000 t.</p>`;
}

function table() {
  const draw = () => {
    const k = $('#sort').value;
    const val = p => k === 'gap' ? p.official_pct - p.honest_pct : p[k];
    const rows = [...plants].sort((a, b) => val(b) - val(a)).slice(0, 20);
    $('#rank tbody').innerHTML = rows.map((p, i) => `<tr data-id="${p.id}"><td>${i + 1}</td><td>${titleCase(p.plant)}</td><td>${p.state} · ${p.sector}</td>
      <td class="n">${fmt(p.ash_gen_lmt)}</td><td class="n">${fmt(p.official_pct)}%</td>
      <td class="n" style="color:${colorFor(p.honest_pct)};font-weight:600">${fmt(p.honest_pct)}%</td><td class="n">${fmt(p.disposed_lmt)}</td><td class="n">${fmt(p.official_fine_cr, 0)} → <b style="color:var(--dump)">${fmt(p.fine_cr, 0)}</b></td></tr>`).join('');
    $('#rank tbody').querySelectorAll('tr').forEach(tr => tr.onclick = () => {
      const p = plants.find(x => x.id == tr.dataset.id); showCard(p);
      if (p.lat != null) { map.setView([p.lat, p.lon], 8); }
      $('#map-sec').scrollIntoView({ behavior: 'smooth' });
    });
  };
  $('#sort').onchange = draw; draw();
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
      <div class="k"><span>Honest: product reuse only</span><b style="color:var(--reuse)">${fmt(pc(r))}%</b></div>
      <div class="k"><span>Honest + grey zone</span><b>${fmt(pc(r + gr))}%</b></div>
      <div class="k"><span>Disposed (land, mines, pond)</span><b style="color:var(--dump)">${fmt(pc(d))}%</b></div>
      <div class="stack"><i style="width:${r / tot * 100}%;background:var(--reuse)"></i><i style="width:${gr / tot * 100}%;background:var(--grey)"></i><i style="width:${d / tot * 100}%;background:var(--dump)"></i></div>
      <p class="small muted">Computed in your browser from the numbers on the left. Nothing is sent anywhere.</p>` : '<p class="muted">Enter ash generated to score.</p>';
  };
  $('#form').oninput = calc;
  $('#f-clear').onclick = () => { FIELDS.forEach(([k]) => $('#f-' + k).value = ''); calc(); };
  $('#f-sample').onclick = () => { FIELDS.forEach(([k, , , v]) => $('#f-' + k).value = v); calc(); };
  calc();
}

function breaches(ev, br) {
  const by = Object.fromEntries(br.map(b => [b.yearbook_plant + b.date, b]));
  $('#btable tbody').innerHTML = ev.rows.map(r => {
    const b = by[r.plant + r.date];
    return `<tr><td>${r.date}</td><td>${titleCase(r.plant)}</td><td>${b.event} <a href="${b.source_url}" target="_blank" rel="noopener">source</a></td><td class="n">${fmt(r.official_pct)}%</td><td class="n">${fmt(r.honest_pct)}%</td></tr>`;
  }).join('');
  $('#verdict').textContent = `Ranked among 196 plants, these seven sit in the top quarter ${ev.topq_official}/7 times by low official %, ${ev.topq_unreused}/7 by ash not reused, and ${ev.topq_size}/7 by plant size alone. Size explains it as well as our numbers, so we make no prediction claim.`;
}

function titleCase(s) {
  return s.length > 4 && s === s.toUpperCase()
    ? s.toLowerCase().replace(/\b([a-z])/g, c => c.toUpperCase()).replace(/\b(Tps|Tpp|Stpp|Ntpc|Nlc|Apl|Balco|Kmpcl|Dspm|Sccl|Igstps|Svppl|Mccpl|Trn|Ii|Iii|Op|Ltd)\b/gi, w => w.toUpperCase())
    : s;
}
