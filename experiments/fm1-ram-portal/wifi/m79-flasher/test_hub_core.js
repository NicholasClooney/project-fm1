// Node check of hub_core.js against fixture_real.py packages and Node's own SHA-256.
// Usage: node wifi/m79-flasher/test_hub_core.js   (run from the experiment root)
const fs = require('fs'), cp = require('child_process'), crypto = require('crypto'), assert = require('assert');
const core = new Function(fs.readFileSync('wifi/m79-flasher/hub_core.js', 'utf8') + '; return {analyse, sha256};')();
const make = c => new Uint8Array(cp.execFileSync('python3', ['-B', 'wifi/m79-flasher/fixture_real.py', c], { maxBuffer: 1 << 24 }));
// Same accept/reject verdicts as tests.rs expects of engine.rs.
const reject = ['head-junk', 'head-fields', 'pad-junk', 'extra', 'truncated', 'total-long', 'total-short', 'ota-zero',
  'ota-huge', 'ota-type', 'ota-crc', 'ota-offset', 'ota-alloc', 'ota-name', 'flash-alloc', 'one-ota', 'three',
  'id-none', 'id-long', 'id-board', 'id-family', 'id-alpha', 'id-gap'];
const accept = ['', 'one'];
for (const c of accept) {
  const r = core.analyse(make(c));
  assert.strictEqual(r.identity, 'FM-1_8600');
  assert.strictEqual(r.sectors, 143);
  assert.strictEqual(r.ota, c === 'one' ? 0 : 0x35ab);
}
for (const c of reject) {
  if (c === 'one-ota') continue;  // not a fixture case
  assert.throws(() => core.analyse(make(c)), Error, c);
}
for (const n of [0, 1, 55, 56, 63, 64, 65, 1000, 600000]) {
  const u = crypto.randomBytes(n);
  assert.strictEqual(core.sha256(u), crypto.createHash('sha256').update(u).digest('hex'), 'sha ' + n);
}
console.log('hub_core ok: ' + (accept.length + reject.length - 1) + ' packages, 9 hashes');
