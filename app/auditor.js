// Live auditor: renders an uploaded PDF in the browser (pdf.js, loaded only when needed), sends at most two page
// images plus the text layer to /api/audit, and shows the coded audit. Nothing is stored.
(() => {
  const $ = s => document.querySelector(s);
  const esc = s => String(s).replace(/[&<>"']/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
  const f = (x, d = 0) => x == null || isNaN(x) ? '—' : Number(x).toLocaleString('en-IN', { maximumFractionDigits: d, minimumFractionDigits: d });
  const CLS = { product: ['Into products', 'var(--go)'], disposal: ['Dumped', 'var(--dump)'], unverified: ['Unverified', 'var(--ash)'], not_a_use: ['Not a use', '#7c4dff'] };
  const STEPS = ['Reading the PDF in your browser', 'Sending two page images and the text', 'Open model reading the numbers', 'AshLedger code auditing the rows'];
  let busy = false;

  const steps = k => { $('#au-steps').innerHTML = STEPS.map((s, i) => `<li class="${i < k ? 'done' : i === k ? 'now' : ''}">${s}</li>`).join(''); };

  async function readPdf(file) {
    const pdfjs = await import('./vendor/pdfjs/pdf.min.mjs');
    pdfjs.GlobalWorkerOptions.workerSrc = new URL('./vendor/pdfjs/pdf.worker.min.mjs', location.href).href;
    const doc = await pdfjs.getDocument({ data: await file.arrayBuffer() }).promise;
    const images = [], text = [];
    for (let i = 1; i <= Math.min(doc.numPages, 4); i++) {
      const page = await doc.getPage(i);
      const tc = await page.getTextContent();
      const t = tc.items.map(it => it.str + (it.hasEOL ? '\n' : ' ')).join('').trim();
      if (t) text.push(`--- page ${i} ---\n${t}`);
      if (images.length < 2) {
        const v0 = page.getViewport({ scale: 1 }), v = page.getViewport({ scale: Math.min(2.2, 1300 / v0.width) });
        const c = document.createElement('canvas'); c.width = v.width; c.height = v.height;
        await page.render({ canvasContext: c.getContext('2d'), viewport: v }).promise;
        images.push(c.toDataURL('image/jpeg', 0.72));
      }
    }
    return { name: file.name, images, text: text.join('\n\n').slice(0, 12000) };
  }

  async function run(getPayload) {
    if (busy) return; busy = true; $('#au-out').innerHTML = ''; $('#au-err').textContent = '';
    try {
      steps(0); const payload = await getPayload();
      steps(1); await new Promise(r => setTimeout(r, 150));
      steps(2);
      const r = await fetch('api/audit', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(payload) });
      const isJson = (r.headers.get('content-type') || '').includes('json');
      const d = isJson ? await r.json() : null;
      if (!r.ok || !d) throw new Error(d?.error || (r.status === 404 ? 'The live auditor runs on the Vercel deployment of this site.' : `Server returned ${r.status}.`));
      steps(3); await new Promise(r => setTimeout(r, 250));
      steps(4); show(d);
    } catch (e) { $('#au-err').textContent = e.message || 'Something went wrong.'; $('#au-steps').innerHTML = ''; }
    busy = false;
  }

  function show(d) {
    const m = d.matches?.[0];
    const plant = m ? `<div class="au-match"><div><span class="muted small">Closest Year Book entry (check it is the same unit)</span><h3>${esc(m.plant)}</h3><p class="small muted">${esc(m.utility)} · ${esc(m.state)} · ${esc(m.sector)} · Table ${esc(m.yb_table)}, p.${esc(m.yb_page)}</p></div><div class="au-pair"><div><span>Year Book, FY 2025-26</span><b>${f(m.official_pct, 2)}%</b></div><div><span>AshLedger estimate</span><b class="go">${f(m.reuse_p50, 1)}%</b></div></div></div>` : '<p class="small muted">No matching plant in the Year Book (captive or industrial plants are not listed).</p>';
    const periods = (d.periods || []).map(p => {
      const tot = Object.values(p.by_class_t).reduce((a, b) => a + b, 0) || 1;
      return `<div class="au-per"><h3>${p.period === 'cumulative' ? 'Financial year to date' : 'Reporting month'}${p.label ? ` <span class="muted small">${esc(p.label)}</span>` : ''}</h3>
        ${p.generated_t > 0 ? `<div class="au-nums"><div><span>Reported "utilisation"</span><b class="bad">${f(p.official_pct, 1)}%</b></div><div><span>Into products</span><b class="go">${f(p.product_reuse_pct, 1)}%</b></div><div><span>Ash generated</span><b>${f(p.generated_t)} t</b></div></div>`
          : `<div class="au-nums"><div><span>Reported as used</span><b>${f(tot)} t</b></div><div><span>Into products, share of that</span><b class="go">${f((p.by_class_t.product || 0) / tot * 100, 1)}%</b></div><div><span>Ash generated</span><b class="muted" style="font-size:1rem">not read for this period</b></div></div>`}
        <div class="stack">${Object.entries(p.by_class_t).filter(([, v]) => v > 0).map(([k, v]) => `<i title="${CLS[k][0]}: ${f(v)} t" style="width:${v / tot * 100}%;background:${CLS[k][1]}"></i>`).join('')}</div>
        ${p.flags.length ? `<ul class="au-flags">${p.flags.map(x => `<li>${esc(x)}</li>`).join('')}</ul>` : '<p class="small muted">No flags: every row is a product use and the rows add up.</p>'}
        <div class="scroll"><table class="rank"><thead><tr><th>Row as printed</th><th>AshLedger class</th><th class="n">Tonnes</th><th class="n">Page</th></tr></thead><tbody>${p.rows.map(r => `<tr><td>${esc(r.label)}</td><td><span class="chip" style="--c:${CLS[r.cls][1]}">${CLS[r.cls][0]}</span></td><td class="n">${f(r.tonnes, 2)}</td><td class="n">${f(r.page)}</td></tr>`).join('')}</tbody></table></div></div>`;
    }).join('') || '<p class="small">The model found no utilisation rows in this file. Is it an ash utilisation report?</p>';
    $('#au-out').innerHTML = `${plant}${periods}<p class="small muted">Read by ${esc(d.model)} on Groq${d.cached ? ' (cached result)' : ''}. Classes, sums and flags come from AshLedger's code, not the model. Check figures against the PDF before quoting them.</p>`;
  }

  $('#au-file').addEventListener('change', e => { const file = e.target.files[0]; if (file) run(() => readPdf(file)); e.target.value = ''; });
  const drop = $('#au-drop');
  ['dragover', 'dragenter'].forEach(t => drop.addEventListener(t, e => { e.preventDefault(); drop.classList.add('over'); }));
  ['dragleave', 'drop'].forEach(t => drop.addEventListener(t, () => drop.classList.remove('over')));
  drop.addEventListener('drop', e => { e.preventDefault(); const file = e.dataTransfer.files[0]; if (file && /pdf$/i.test(file.type || file.name)) run(() => readPdf(file)); });
  $('#au-sample').addEventListener('click', () => run(async () => (await fetch('samples/nlc-tps2-exp-2026-03.json')).json()));
})();
