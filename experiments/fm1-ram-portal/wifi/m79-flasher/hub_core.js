// Browser side of the Firmware Hub picker, part 1: the package checks, no DOM. hub_page.py inlines it.
// It mirrors engine.rs rule for rule (see README "Hub picker"). It is advisory: the device repeats
// every check, so a mistake here can only waste an upload, never widen what is written.
const START = 0x4000, END = 0x93000, FIRST = 0x400, META = 224, OTA_MAX = 0x20000, SENTINEL = 0x7d;
const CRC_TABLE = (() => {
  const t = [];
  for (let i = 0; i < 256; i++) {
    let c = i << 8;
    for (let k = 0; k < 8; k++) c = (c & 0x8000 ? (c << 1) ^ 0x1021 : c << 1) & 0xffff;
    t.push(c);
  }
  return t;
})();
const crc16 = (u, a, b) => {
  let c = 0;
  for (; a < b; a++) c = ((c << 8) & 0xffff) ^ CRC_TABLE[(c >> 8) ^ u[a]];
  return c;
};
// The package obscures its header with a keystream from the same polynomial.
const unkey = (u, a, n) => {
  let k = 0xffff;
  const o = new Uint8Array(n);
  for (let i = 0; i < n; i++) {
    o[i] = u[a + i] ^ (k & 255);
    k = ((k << 1) ^ (k & 0x8000 ? 0x1021 : 0)) & 0xffff;
  }
  return o;
};
const w16 = (d, i) => d[i] | (d[i + 1] << 8);
const w32 = (d, i) => (w16(d, i) | (w16(d, i + 2) << 16)) >>> 0;
const zeros = (d, a, b) => d.subarray(a, b).every(x => !x);
const named = (d, s) => {
  for (let i = 0; i < 16; i++) if (d[64 + i] !== (s.charCodeAt(i) || 0)) return false;
  return true;
};

// Returns {identity, ota, sectors} for a package the flasher accepts, else throws Error(reason).
function analyse(u) {
  const bad = why => { throw Error(why); };
  if (u.length < FIRST + 20 + END) bad('unexpected file length');
  let identity = '', ended = false;
  for (let b = 0; b < 20; b++) {  // identity: FM-1_, 1 to 6 digits, then sentinels
    const m = u[b * 48 + 47], c = (m - b - 1) & 255, s = m === SENTINEL, digit = c > 47 && c < 58;
    if (ended && !s) bad('FM-1 identity or terminator');
    ended = ended || s;
    if (!(b < 5 ? !s && c === 'FM-1_'.charCodeAt(b) : b === 5 ? !s && digit : b < 11 ? s || digit : s))
      bad('FM-1 identity or terminator');
    if (!s) identity += String.fromCharCode(c);
  }
  const img = new Uint8Array(u.length - 20);  // the file without its 20 identity bytes
  for (let b = 0; b < 20; b++) img.set(u.subarray(b * 48, b * 48 + 47), b * 47);
  img.set(u.subarray(960), 940);
  const h = unkey(img, 0, 64);
  if (w16(h, 0) !== crc16(h, 2, 64)) bad('header CRC');
  const n = w16(h, 8);
  if (n < 1 || n > 2) bad('expected one or two members');
  if (w16(h, 2) !== crc16(img, 64, 64 + 80 * n)) bad('list CRC');
  const e = [];
  for (let i = 0; i < n; i++) e.push(unkey(img, 64 + 80 * i, 80));
  // The head's tail is all zero or M-VAVE's constants (4, 0x200, "AC791N"), nothing else.
  const mvave = new Uint8Array(48);
  mvave.set([4, 0, 0, 2, 0, 0, 65, 67, 55, 57, 49, 78]);
  const tail = h.subarray(10, 58);
  if (!(tail.every(x => !x) || tail.every((x, i) => x === mvave[i])) || !zeros(h, 58, 64)) bad('unknown metadata');
  const f = e[0];
  if (w16(f, 0) || w16(f, 2) || !named(f, 'flash.bin')) bad('expected raw flash.bin');
  if (w32(f, 8) !== FIRST || w32(f, 12) !== END) bad('app bounds');
  if ((w32(f, 16) && w32(f, 16) !== END) || !zeros(f, 6, 8) || !zeros(f, 20, 64)) bad('unknown metadata');
  let total = FIRST + END, ota = 0;
  if (n === 2) {  // ota.bin: bounds and CRC only, its bytes are never written
    const o = e[1], off = w32(o, 8), size = w32(o, 12);
    if (w16(o, 0) !== 0x64 || w16(o, 2) !== 1 || !named(o, 'ota.bin') || off !== FIRST + END || !size ||
        size > OTA_MAX || w32(o, 16) !== ((size + 31) & ~31) || !zeros(o, 6, 8) || !zeros(o, 20, 64))
      bad('bad ota.bin entry');
    ota = size;
    total += size;
  }
  if (w32(h, 4) !== total || u.length !== 20 + total) bad('image length');
  for (let i = META; i < FIRST; i++) if (img[i] && img[i] !== 255) bad('unexpected prefix or padding');
  if (crc16(img, FIRST, FIRST + END) !== w16(f, 4)) bad('member CRC');
  if (ota && crc16(img, FIRST + END, total) !== w16(e[1], 4)) bad('ota.bin CRC');
  return { identity, ota, sectors: (END - START) / 4096 };
}

// The page is plain http on a LAN address, where crypto.subtle does not exist: hash by hand.
function sha256(u) {
  const ror = (x, n) => (x >>> n) | (x << (32 - n));
  const K = [], H = [];
  for (let n = 2, c = 0; c < 64; n++) {
    let prime = 1;
    for (let d = 2; d * d <= n; d++) if (n % d < 1) prime = 0;
    if (!prime) continue;
    K[c] = (Math.cbrt(n) % 1) * 4294967296 | 0;
    if (c < 8) H[c] = (Math.sqrt(n) % 1) * 4294967296 | 0;
    c++;
  }
  const L = u.length, m = new Uint8Array((L + 72) & ~63), v = new DataView(m.buffer), W = new Int32Array(64);
  m.set(u);
  m[L] = 128;
  v.setUint32(m.length - 8, Math.floor(L / 536870912));
  v.setUint32(m.length - 4, (L * 8) >>> 0);
  for (let o = 0; o < m.length; o += 64) {
    for (let i = 0; i < 16; i++) W[i] = v.getInt32(o + i * 4);
    for (let i = 16; i < 64; i++) {
      const a = W[i - 15], b = W[i - 2];
      W[i] = (W[i - 16] + (ror(a, 7) ^ ror(a, 18) ^ (a >>> 3)) + W[i - 7] + (ror(b, 17) ^ ror(b, 19) ^ (b >>> 10))) | 0;
    }
    let [a, b, c, d, e, f, g, h] = H;
    for (let i = 0; i < 64; i++) {
      const t = (h + (ror(e, 6) ^ ror(e, 11) ^ ror(e, 25)) + ((e & f) ^ (~e & g)) + K[i] + W[i]) | 0;
      const s = ((ror(a, 2) ^ ror(a, 13) ^ ror(a, 22)) + ((a & b) ^ (a & c) ^ (b & c))) | 0;
      h = g; g = f; f = e; e = (d + t) | 0; d = c; c = b; b = a; a = (t + s) | 0;
    }
    [a, b, c, d, e, f, g, h].forEach((x, i) => { H[i] = (H[i] + x) | 0; });
  }
  return H.map(x => (x >>> 0).toString(16).padStart(8, '0')).join('');
}
