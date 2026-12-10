// node --test tests/core.test.mjs : the JS audit core must classify exactly like agent/audit_agent.py
import test from 'node:test';
import assert from 'node:assert/strict';
import { createRequire } from 'node:module';
const require = createRequire(import.meta.url);
const { classify, audit, findPlant } = require('../api/_core.js');

const CASES = [
  ['Ash pond', 'not_a_use'],
  ['Reused as bed material in CFBC Boiler', 'not_a_use'],
  ['Fly ash sent to Ash Pond as Wet slurry during emergencies', 'not_a_use'],
  ['Dry ESP Fly Ash Issued to Bricks/Blocks/Tiles industries (Outside)', 'product'],
  ['Pond Ash Issued to Bricks/Blocks/Tiles industries (Outside)', 'product'],
  ['Dry ESP Fly Ash Issued to Cement Industries', 'product'],
  ['Construction of Highways & Roads including flyovers', 'product'],
  ['Open cast mine', 'disposal'],
  ['Reclamation of low lying area', 'disposal'],
  ['Overburden dumps', 'disposal'],
  ['Agriculture / waste land development', 'unverified'],
];
test('classify matches the Python rules', () => { for (const [l, c] of CASES) assert.equal(classify(l), c, l); });

test('audit arithmetic and flags', () => {
  const r = audit({ station: 'Neyveli II Expansion NLC', capacity_mw: 500, periods: [{ period: 'month', generated_t: 1000, reported_total_t: 1200,
    rows: [{ label: 'Cement', tonnes: 500, page: 1 }, { label: 'Mine filling', tonnes: '300', page: 1 }, { label: 'Reused as bed material in CFBC Boiler', tonnes: 300, page: 2 }, { label: 'Roads', tonnes: 0 }] }] });
  const p = r.periods[0];
  assert.equal(p.official_pct, 120); assert.equal(p.product_reuse_pct, 50);
  assert.equal(p.rows.length, 3); assert.equal(p.flags.length, 3);
  assert.equal(r.matches[0].plant, 'NEYVELI II EXPN');
});

test('audit survives junk model output', () => {
  assert.deepEqual(audit({}).periods, []);
  assert.equal(audit({ periods: [{ rows: [{ label: '<b>x</b>', tonnes: 'abc' }] }] }).periods[0].rows.length, 0);
});

test('plant search ignores empty and unknown names', () => {
  assert.deepEqual(findPlant('', 0), []);
  assert.deepEqual(findPlant('JK Paper Mills Jaykaypur', 0), []);
});
