// node --test tests/api.test.mjs : drive the Vercel handler with a mocked Groq response (no network, no key)
import test from 'node:test';
import assert from 'node:assert/strict';
import { createRequire } from 'node:module';
const require = createRequire(import.meta.url);

function call(handler, body, headers = {}) {
  return new Promise(resolve => {
    const res = { statusCode: 200, h: {}, setHeader(k, v) { this.h[k] = v; }, end(s) { resolve({ code: this.statusCode, body: JSON.parse(s) }); } };
    handler({ method: 'POST', body, headers: { 'x-forwarded-for': '1.2.3.4', ...headers } }, res);
  });
}

test('handler: no key -> 503, then a full audit with a mocked model', async () => {
  delete process.env.GROQ_API_KEY;
  const h = require('../api/audit.js');
  assert.equal((await call(h, { text: 'x'.repeat(100) })).code, 503);
  process.env.GROQ_API_KEY = 'test';
  let sent;
  global.fetch = async (url, opt) => { sent = JSON.parse(opt.body); return { ok: true, status: 200, headers: new Map(), json: async () => ({ usage: { prompt_tokens: 10, completion_tokens: 5 },
    choices: [{ message: { content: JSON.stringify({ station: 'Thermal Power Station-II Expansion, NLC India Limited, Neyveli', capacity_mw: 500,
      periods: [{ period: 'month', generated_t: 15242.96, reported_total_t: 15242.96, rows: [{ label: 'Dry ESP Fly Ash Issued to Bricks/Blocks/Tiles industries (Outside)', tonnes: 9739.92, page: 1 }, { label: 'Reused as bed material in CFBC Boiler', tonnes: 5503.04, page: 2 }] }] }) } }] }) }; };
  const r = await call(h, { name: 'nlc.pdf', text: 'Station : THERMAL POWER STATION-II EXPANSION '.repeat(3), images: ['data:image/jpeg;base64,AAAA'] });
  assert.equal(r.code, 200);
  assert.equal(sent.model, 'qwen/qwen3.8-27b'); assert.equal(sent.messages[1].content.length, 2);
  assert.equal(r.body.matches[0].plant, 'NEYVELI II EXPN');
  assert.equal(r.body.periods[0].by_class_t.not_a_use, 5503.04);
  assert.equal((await call(h, { name: 'nlc.pdf', text: 'Station : THERMAL POWER STATION-II EXPANSION '.repeat(3), images: ['data:image/jpeg;base64,AAAA'] })).body.cached, true);
  assert.equal((await call(h, { text: 'short' })).code, 400);
});
