// SPDX-License-Identifier: MIT
// The reinstall flow against a simulated MB MIDI mode (the unit side of m-bootloader's protocol.rs
// info, 0x25 RUN and 0x30 reads), on the host. Run: node --test wifi/m81-usbmidi/test
import { test } from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { Link, Unit, pack7, parseMessage } from "../../m-apps/m-unbricker/web/lib/protocol.js";
import { reinstall, patchApp, buildRequest, crc16, crc32, TAG, ReinstallError } from "../reinstall.js";
import { pickSlot, validate, supported, PlacementError } from "../placements.js";

const table = JSON.parse(readFileSync(new URL("../fixtures/placements.example.json", import.meta.url)));
const SLEEP3 = table.versions[0].sha256;
const clone = () => structuredClone(table);

function makeApp({ tags = 1, size = 5000, board = 1 } = {}) {
  const code = new Uint8Array(size - 8).map((_, i) => (i * 7 + 3) & 0xff);
  const tag = new TextEncoder().encode(TAG);
  for (let n = 0; n < tags; n++) { code.set(tag, 100 + n * 64); code.fill(0, 100 + n * 64 + tag.length, 100 + n * 64 + tag.length + 16); }
  const out = new Uint8Array(size);
  out.set(code);
  const c = crc16(code);
  out.set([0x41, 0x50, 0x50, 0x31, c & 255, c >> 8, board, 1], size - 8);
  return out;
}

function frame(command, body) {
  let sum = 0;
  for (const b of body) sum += b;
  const d = Uint8Array.from([0, 0x59, command, body.length & 255, (body.length >> 8) & 255, body.length >> 16, ...body, ~sum & 255]);
  return Uint8Array.from([0xf0, ...pack7(d), 0xf7]);
}

/** An MB in MIDI mode: answers 0x12 info, runs apps with 0x25 by asking for the file with 0x30. */
function fakeMb({ canRun = true, ram = [], sent = [] } = {}) {
  const input = { state: "connected", onmidimessage: null };
  const deliver = (bytes) => setTimeout(() => input.onmidimessage?.({ data: bytes }), 0);
  const ask = (addr, n) => deliver(frame(0x30, Uint8Array.of(0, addr & 255, (addr >> 8) & 255, (addr >> 16) & 255, addr >>> 24, n & 255, n >> 8, 0)));
  let size = 0, phase = 0, at = 0, runBody = null;
  const output = {
    state: "connected",
    send(bytes) {
      const m = parseMessage(Uint8Array.from(bytes));
      sent.push(m.command);
      if (m.command === 0x12) {
        const info = new Uint8Array(40);
        info.set(new TextEncoder().encode("MBOOT"));
        info[5] = 1; info[6] = 1; info[7] = canRun ? 1 : 0;
        info.set([0x14, 0x60, 0x85, 0], 14);
        info.set(new TextEncoder().encode("3.1"), 28);
        deliver(frame(0x12, info.subarray(0, 32)));
      } else if (m.command === 0x25) {
        runBody = m.body.slice();
        size = m.body[4] | (m.body[5] << 8) | (m.body[6] << 16) | (m.body[7] << 24);
        ask(size - 8, 8);
      } else if (m.command === 0x30) {
        const data = m.body.subarray(8);
        if (phase === 0) { phase = 1; at = 0; ask(0, Math.min(512, size)); return; }
        ram.push(...data); at += data.length;
        if (at < size) { ask(at, Math.min(512, size - at)); return; }
        deliver(frame(0x25, runBody));
      }
    },
  };
  return { input, output, ram, sent };
}

test("the table: slots, sizes and refusals", () => {
  assert.equal(pickSlot(table, SLEEP3, "unpacked").slot, 0xb9000);
  assert.equal(pickSlot(table, SLEEP3.toUpperCase(), "packed").slot, 0xd0000);
  assert.deepEqual(supported(table).map((v) => v.name), ["Tidepool Sleep 3"]);
  assert.throws(() => pickSlot(table, "2".repeat(64)), /not in the placement table/);
  assert.throws(() => pickSlot(table, table.versions[1].sha256), /unsupported \(needs review\)/);
  assert.throws(() => pickSlot(table, SLEEP3, "huge"), PlacementError);
  const unreviewed = clone(); unreviewed.versions[0].reviewed = false;
  assert.throws(() => pickSlot(unreviewed, SLEEP3), /needs review/);
});

test("the table: malformed placements are rejected", () => {
  const bad = (edit, re) => { const t = clone(); edit(t); assert.throws(() => validate(t), re); };
  bad((t) => { t.schema = 2; }, /schema 1/);
  bad((t) => { t.versions[0].unpacked.slot = "0x000B9100"; }, /aligned/);
  bad((t) => { t.versions[0].unpacked.slot = "0x000FE000"; }, /outside flash/);
  bad((t) => { t.versions[0].unpacked.slot = "0x00001000"; }, /outside flash/);
  bad((t) => { t.versions[0].unpacked.sectors = 30; }, /sectors/);
  bad((t) => { t.versions[0].packed.slot = "B9000"; }, /hex/);
  bad((t) => { t.versions[1].packed.slot = "0x000D0000"; }, /bad status/);
  bad((t) => { t.versions.push(t.versions[0]); }, /duplicate/);
  bad((t) => { t.sizes.unpacked.bytes = 999999; }, /fit/);
});

test("the request record and the patched app", () => {
  const req = buildRequest(pickSlot(table, SLEEP3, "unpacked"));
  assert.equal(new DataView(req.buffer).getUint32(0, true), 0xb9000);
  assert.equal(req[4], 31);
  const app = makeApp();
  const out = patchApp(app, req);
  assert.equal(out.length, app.length);
  const at = Buffer.from(out).indexOf(TAG) + TAG.length;
  assert.deepEqual([...out.subarray(at, at + 16)], [...req]);
  assert.equal(crc16(out.subarray(0, out.length - 8)), out[out.length - 4] | (out[out.length - 3] << 8));
  const signed = Buffer.concat([Buffer.from(TAG), req.subarray(0, 8)]);
  assert.equal(new DataView(req.buffer).getUint32(8, true), crc32(signed));
  assert.deepEqual([...app.subarray(0, at)], [...out.subarray(0, at)]);
});

test("patchApp refuses a wrong app", () => {
  const req = buildRequest(pickSlot(table, SLEEP3));
  assert.throws(() => patchApp(makeApp({ tags: 0 }), req), /no request tag/);
  assert.throws(() => patchApp(makeApp({ tags: 2 }), req), /more than one/);
  assert.throws(() => patchApp(makeApp({ board: 2 }), req), /not an FM-1 APP1/);
  assert.throws(() => patchApp(patchApp(makeApp(), req), req), /already filled/);
  const torn = makeApp(); torn[10] ^= 1;
  assert.throws(() => patchApp(torn, req), /CRC/);
  assert.throws(() => patchApp(new Uint8Array(0x4fd81), req), ReinstallError);
});

test("reinstall runs the patched app on an MB over 0x25", async () => {
  const mb = fakeMb();
  const unit = new Unit(new Link(mb.input, mb.output));
  const app = makeApp({ size: 4096 });
  let last = 0; const steps = [];
  const r = await reinstall({ unit, app, placements: table, sha256: SLEEP3, variant: "unpacked", onProgress: (d) => { last = d; }, onStep: (s) => steps.push(s) });
  assert.equal(r.pick.slot, 0xb9000);
  assert.equal(last, app.length);
  assert.deepEqual(steps, ["placement", "patch", "unit", "run", "started"]);
  const ram = Uint8Array.from(mb.ram);
  assert.equal(ram.length, app.length);
  const at = Buffer.from(ram).indexOf(TAG) + TAG.length;
  assert.equal(new DataView(ram.buffer).getUint32(at, true), 0xb9000);
  assert.equal(crc16(ram.subarray(0, ram.length - 8)), ram[ram.length - 4] | (ram[ram.length - 3] << 8));
});

test("reinstall sends nothing when it must refuse", async () => {
  const cases = [
    [{ placements: table, sha256: "3".repeat(64) }, /not in the placement table/, {}],
    [{ placements: table, sha256: table.versions[1].sha256 }, /unsupported/, {}],
    [{ placements: table, sha256: SLEEP3, app: makeApp({ tags: 0 }) }, /no request tag/, {}],
    [{ placements: table, sha256: SLEEP3, app: makeApp({ size: 127000 }) }, /slot holds/, {}],
    [{ placements: table, sha256: SLEEP3 }, /can't run apps/, { canRun: false }],
  ];
  for (const [args, re, opts] of cases) {
    const mb = fakeMb(opts);
    const unit = new Unit(new Link(mb.input, mb.output));
    await assert.rejects(reinstall({ unit, app: makeApp(), ...args }), re);
    assert.ok(!mb.sent.includes(0x25), "no 0x25 after a refusal");
  }
});
