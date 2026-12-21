// SPDX-License-Identifier: MIT
// USB MIDI reinstall of the Wi-Fi flasher (M81 part C). When MB's self-check of the flasher slot
// fails, a phone over USB MIDI runs the flasher in RAM with MB v3.1's MIDI RUN (0x25). The flasher
// then rewrites itself into the slot named in a request record that this module patches into the
// app, the same way wifi/phase2/launch.py patches the Wi-Fi config and the session key.
//
// No DOM and no Web MIDI here: `unit` is m-unbricker's Unit (wifi/m-apps/m-unbricker/web/lib/protocol.js),
// passed in, so the M82 phone page and the tests both use it. Nothing is sent that 0x25 does not need.
import { pickSlot, PlacementError } from "./placements.js";

export const TAG = "FM1-REINSTALL-V1";
/** The tag, then these bytes, zero in the built app. */
export const RECORD = 16;
export const APP_MAX = 0x4fd80;
const VARIANT_CODE = { unpacked: 0, packed: 1 };

export class ReinstallError extends Error {}

export function crc16(data, state = 0) {
  for (const b of data) {
    state ^= b << 8;
    for (let i = 0; i < 8; i++) state = ((state << 1) ^ (state & 0x8000 ? 0x1021 : 0)) & 0xffff;
  }
  return state;
}

export function crc32(data) {
  let crc = ~0;
  for (const b of data) {
    crc ^= b;
    for (let i = 0; i < 8; i++) crc = (crc >>> 1) ^ (crc & 1 ? 0xedb88320 : 0);
  }
  return ~crc >>> 0;
}

/**
 * The 16-byte request the flasher reads:
 *   0  u32  slot, flash byte address, little endian
 *   4  u8   sectors
 *   5  u8   variant, 0 unpacked, 1 packed
 *   6  u16  zero
 *   8  u32  CRC-32 (zlib) of the tag and bytes 0..8
 *   12 u32  zero
 * An all-zero record means "no request": the app runs as a normal portal.
 */
export function buildRequest(pick) {
  const out = new Uint8Array(RECORD);
  const v = new DataView(out.buffer);
  v.setUint32(0, pick.slot, true);
  out[4] = pick.sectors;
  out[5] = VARIANT_CODE[pick.variant];
  const tag = new TextEncoder().encode(TAG);
  const signed = new Uint8Array(tag.length + 8);
  signed.set(tag);
  signed.set(out.subarray(0, 8), tag.length);
  v.setUint32(8, crc32(signed), true);
  return out;
}

function indexOfTag(code) {
  const tag = new TextEncoder().encode(TAG);
  let found = -1;
  for (let i = 0; i + tag.length <= code.length; i++) {
    let hit = true;
    for (let j = 0; j < tag.length && hit; j++) hit = code[i + j] === tag[j];
    if (hit) {
      if (found >= 0) return -2;
      found = i;
    }
  }
  return found;
}

/**
 * The app with the request patched in and its APP1 trailer recomputed. The app must be an intact
 * FM-1 APP1 (board 1, format 1, CRC-16) with exactly one unpatched tag; anything else throws.
 */
export function patchApp(app, request) {
  if (app.length < 16 || app.length > APP_MAX) throw new ReinstallError(`app is ${app.length} bytes, need 16..${APP_MAX}`);
  const code = app.slice(0, app.length - 8);
  const t = app.subarray(app.length - 8);
  const magic = String.fromCharCode(...t.subarray(0, 4));
  if (magic !== "APP1" || t[6] !== 1 || t[7] !== 1) throw new ReinstallError("not an FM-1 APP1 (board 1, format 1)");
  if ((t[4] | (t[5] << 8)) !== crc16(code)) throw new ReinstallError("the app's CRC is wrong");
  const at = indexOfTag(code);
  if (at === -2) throw new ReinstallError("the app has more than one request tag");
  if (at < 0) throw new ReinstallError("the app has no request tag (a flasher build without reinstall support)");
  const body = at + TAG.length;
  if (code.slice(body, body + RECORD).some((b) => b !== 0)) throw new ReinstallError("the request is already filled in");
  code.set(request, body);
  const crc = crc16(code);
  const out = new Uint8Array(app.length);
  out.set(code);
  out.set([0x41, 0x50, 0x50, 0x31, crc & 0xff, crc >> 8, 1, 1], code.length);
  return out;
}

/**
 * Reinstalls the flasher for the firmware with this package sha256.
 *
 * `unit` is a connected Unit. `app` is the flasher build for `variant` (the caller fetches the
 * right file). Refuses before anything is sent unless the unit is MB (or a RAM stage) that runs
 * apps, the table has an ok, reviewed slot, and the app takes the request. Returns
 * `{ pick, size }` once the unit has loaded the app and answered 0x25; the app then owns the
 * USB link, so the page can only wait and show the flasher's own screen.
 */
export async function reinstall({ unit, app, placements, sha256, variant = "unpacked", onProgress, onStep }) {
  const step = (s) => onStep?.(s);
  step("placement");
  let pick;
  try {
    pick = pickSlot(placements, sha256, variant);
  } catch (e) {
    if (e instanceof PlacementError) throw new ReinstallError(e.message);
    throw e;
  }
  if (app.length > pick.bytes) throw new ReinstallError(`the ${variant} app is ${app.length} bytes, its slot holds ${pick.bytes}`);
  step("patch");
  const image = patchApp(app, buildRequest(pick));
  step("unit");
  const info = await unit.info();
  if (!info) throw new ReinstallError("the unit does not answer as m-bootloader (MIDI mode)");
  if (!info.canRun) throw new ReinstallError("this m-bootloader can't run apps over MIDI (needs v3.1)");
  step("run");
  await unit.runApp(image, info, { onProgress });
  step("started");
  return { pick, size: image.length };
}
