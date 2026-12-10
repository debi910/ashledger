// POST /api/audit  {name, text, images:[data:image/jpeg;base64,...]}  ->  audit JSON
// The model (Groq, free tier) reads the report and returns the numbers as JSON; api/_core.js does the audit.
// GROQ_API_KEY comes from the Vercel project's environment variables. It never reaches the browser.
const crypto = require('crypto');
const { audit } = require('./_core');

const MODEL = 'qwen/qwen3.8-27b';
const PER_IP_HOUR = 6;               // audits per visitor per hour (per server instance; best effort)
const MIN_GAP_MS = 6000;             // free tier is about 8K tokens a minute: space calls out
const hits = new Map(), cache = new Map();
let lastCall = 0;

const SYSTEM = `You read Indian coal power plants' fly ash utilisation reports (MoEFCC 2021 notification format, or similar).
Return ONLY a JSON object:
{"station": string, "capacity_mw": number|null,
 "periods": [{"period": "month"|"cumulative", "label": string, "generated_t": number|null, "reported_total_t": number|null,
              "rows": [{"label": string, "tonnes": number, "page": number}]}]}
Rules: one period for the reporting month and one for the financial-year cumulative figures if shown.
Use the most detailed utilisation rows, never subtotals or grand totals; put the grand total in reported_total_t.
For each row, add the dry fly ash, pond ash and bottom ash columns into one tonnes figure. Skip zero rows.
Copy row labels as printed. Convert lakh tonnes (LMT) to tonnes (x 100000). Page numbers start at 1.
If a number is unreadable, leave the row out. Never invent a number.`;

const json = (res, code, body) => { res.statusCode = code; res.setHeader('Content-Type', 'application/json'); res.setHeader('Cache-Control', 'no-store'); res.end(JSON.stringify(body)); };
const sleep = ms => new Promise(r => setTimeout(r, ms));

async function readBody(req) {
  if (req.body && typeof req.body === 'object') return req.body;
  let s = ''; for await (const c of req) { s += c; if (s.length > 4e6) throw new Error('too large'); }
  return JSON.parse(s || '{}');
}

async function callGroq(content) {
  const wait = lastCall + MIN_GAP_MS - Date.now(); if (wait > 0) await sleep(wait);
  lastCall = Date.now();
  const ctl = new AbortController(); const t = setTimeout(() => ctl.abort(), 45000);
  try {
    return await fetch('https://api.groq.com/openai/v1/chat/completions', {
      method: 'POST', signal: ctl.signal,
      headers: { 'Content-Type': 'application/json', Authorization: `Bearer ${process.env.GROQ_API_KEY}` },
      body: JSON.stringify({ model: MODEL, temperature: 0.2, max_completion_tokens: 2500, reasoning_effort: 'none',
        response_format: { type: 'json_object' }, messages: [{ role: 'system', content: SYSTEM }, { role: 'user', content }] }),
    });
  } finally { clearTimeout(t); }
}

module.exports = async (req, res) => {
  if (req.method !== 'POST') return json(res, 405, { error: 'POST only' });
  if (!process.env.GROQ_API_KEY) return json(res, 503, { error: 'The live auditor is not configured on this deployment (no GROQ_API_KEY).' });
  let b; try { b = await readBody(req); } catch { return json(res, 413, { error: 'Upload too large: keep it under 4 MB.' }); }
  const images = (Array.isArray(b.images) ? b.images : []).filter(u => typeof u === 'string' && /^data:image\/(jpeg|png);base64,/.test(u) && u.length < 1.5e6).slice(0, 2);
  const text = typeof b.text === 'string' ? b.text.slice(0, 12000) : '';
  if (!images.length && text.length < 50) return json(res, 400, { error: 'Nothing readable in that file.' });

  const key = crypto.createHash('sha256').update(text + images.join('')).digest('hex');
  if (cache.has(key)) return json(res, 200, { ...cache.get(key), cached: true });

  const ip = String(req.headers['x-forwarded-for'] || req.socket?.remoteAddress || '?').split(',')[0].trim();
  const now = Date.now(), list = (hits.get(ip) || []).filter(t => now - t < 3600e3);
  if (list.length >= PER_IP_HOUR) return json(res, 429, { error: 'Limit reached: 6 audits an hour per visitor on the free tier. Try again later.' });
  list.push(now); hits.set(ip, list);

  const content = [{ type: 'text', text: `Report file: ${String(b.name || 'report.pdf').slice(0, 120)}.` + (text ? `\nText layer of the PDF (rotated headers may be garbled; trust the image for layout):\n${text}` : '\nThis is a scanned report: read the page images.') },
    ...images.map(url => ({ type: 'image_url', image_url: { url } }))];

  let r;
  for (let attempt = 0; attempt < 2; attempt++) {
    try { r = await callGroq(content); } catch { return json(res, 504, { error: 'The model took too long. Try again in a minute.' }); }
    if (r.status !== 429) break;
    const ra = Math.min(12, parseFloat(r.headers.get('retry-after')) || 8);
    if (attempt === 0) { await sleep(ra * 1000); continue; }
    return json(res, 429, { error: 'The free model is busy right now. Try again in a minute.', retry_after_s: ra });
  }
  if (!r.ok) return json(res, 502, { error: `The model service returned ${r.status}.` });
  const data = await r.json();
  let x; try { x = JSON.parse(data.choices?.[0]?.message?.content || '{}'); } catch { return json(res, 502, { error: 'The model did not return readable JSON. Try again.' }); }
  const result = { ...audit(x), model: MODEL, usage: data.usage ? { input_tokens: data.usage.prompt_tokens, output_tokens: data.usage.completion_tokens } : undefined };
  cache.set(key, result); if (cache.size > 200) cache.delete(cache.keys().next().value);
  return json(res, 200, result);
};
