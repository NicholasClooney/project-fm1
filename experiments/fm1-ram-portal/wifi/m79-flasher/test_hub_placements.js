// Runs the Hub picker's verdict mapping over the committed real placements.json and checks the shape the page
// relies on (schema, notices, per-variant fields). Offline. Run from the experiment root.
const fs = require('fs'), assert = require('assert');
const src = fs.readFileSync('wifi/m79-flasher/hub_ui.js', 'utf8');
const fn = src.slice(src.indexOf('function hubVerdicts'), src.indexOf('function hubRender'));
const hubVerdicts = new Function(fn + '; return hubVerdicts;')();
const d = JSON.parse(fs.readFileSync('recovery/hub/report/placements.json', 'utf8'));
assert.strictEqual(d.schema, 1);
for (const k of ['occupies', 'overwrites', 'risk', 'reinstall']) assert.ok(typeof d.notices[k] === 'string' && d.notices[k], k);
assert.ok(Array.isArray(d.versions) && d.versions.length > 0);
// The built-in offline copy must not drift from the committed notices.
const built = new Function(src.slice(src.indexOf('const HUB_NOTICES'), src.indexOf('let hubList')) + '; return HUB_NOTICES;')();
assert.deepStrictEqual(built, d.notices, 'HUB_NOTICES differs from placements.json notices');
const list = [], count = { supported: 0, unverified: 0, unsupported: 0 };
for (const v of d.versions) {
  assert.match(v.sha256, /^[0-9a-f]{64}$/);
  for (const k of ['packed', 'unpacked']) {
    const x = v[k];
    assert.ok(['ok', 'unsupported'].includes(x.status), k);
    if (x.status === 'ok') {
      assert.ok(Number.isFinite(x.kib) && Number.isFinite(x.sectors) && /^0x/.test(x.range), v.name);
      assert.strictEqual(typeof (x.overwrites ?? x.affects), 'string', v.name);
    }
  }
  list.push({ sha256: v.sha256 });
}
hubVerdicts(list, d);
for (const f of list) count[f.status]++;
assert.ok(count.supported > 0);
console.log('hub placements ok:', JSON.stringify(count));
