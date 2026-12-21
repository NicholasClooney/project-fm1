// SPDX-License-Identifier: MIT
// The phone side of the M81 USB MIDI reinstall, for the host sim (e2e_keep.rs). Runs the real
// wifi/m81-usbmidi/reinstall.js and m-unbricker's Link/Unit against a simulated MB MIDI mode
// (info 0x12, RUN 0x25, reads 0x30, as in m81-usbmidi/test) and writes the RAM image the MB
// would hold after the RUN: the flasher file with the request patched in.
//
//   node midi_reinstall.mjs APP.app PLACEMENTS.json PACKAGE_SHA256 unpacked|packed OUT.bin
//
// Prints one JSON line {ok, error, slot, sectors, sent} (sent = MIDI commands the unit saw).
// Exit 0 when the app ran on the unit, 2 when the page refused (nothing sent to 0x25).
import { readFileSync, writeFileSync } from "node:fs";
import { Link, Unit, pack7, parseMessage } from "../m-apps/m-unbricker/web/lib/protocol.js";
import { reinstall } from "../m81-usbmidi/reinstall.js";

const [, , appPath, placementsPath, sha256, variant, outPath] = process.argv;

function frame(command, body) {
  let sum = 0;
  for (const b of body) sum += b;
  const d = Uint8Array.from([0, 0x59, command, body.length & 255, (body.length >> 8) & 255, body.length >> 16, ...body, ~sum & 255]);
  return Uint8Array.from([0xf0, ...pack7(d), 0xf7]);
}

/** An MB v3.1 in MIDI mode: info, then RUN pulls the file with 0x30 reads. */
function fakeMb() {
  const input = { state: "connected", onmidimessage: null };
  const ram = [];
  const sent = [];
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
        info[5] = 1; info[6] = 1; info[7] = 1;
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

const mb = fakeMb();
const unit = new Unit(new Link(mb.input, mb.output));
const app = new Uint8Array(readFileSync(appPath));
const placements = JSON.parse(readFileSync(placementsPath, "utf8"));
try {
  const r = await reinstall({ unit, app, placements, sha256, variant });
  writeFileSync(outPath, Uint8Array.from(mb.ram));
  console.log(JSON.stringify({ ok: true, slot: r.pick.slot, sectors: r.pick.sectors, sent: mb.sent }));
} catch (e) {
  console.log(JSON.stringify({ ok: false, error: e.message, sent: mb.sent }));
  process.exit(2);
}
