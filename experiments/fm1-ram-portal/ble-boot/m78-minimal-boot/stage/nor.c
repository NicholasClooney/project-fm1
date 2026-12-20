#include "io.h"
// SPEC 3.4, 3.6. DMA destinations stay allocated even after timeout.
static volatile u8 meta[160] __attribute__((aligned(4)));
static volatile u8 buf[96] __attribute__((aligned(4)));
static volatile u8 dummy[4] __attribute__((aligned(4)));
static u32 pins[6], owned;

static void cs(int high) {
  field(D, 1, high);
  settle(10);
}
void release(void) {
  if (!owned)
    return;
  put(SPI, 0);
  put(0x13000, 0);
  put(0x40300, 0);
  put(0x40200, 0);
  cs(1);
  put(D + 28, pins[2]);
  put(D + 8, pins[1]);
  put(D, pins[0]);
  put(MUX, pins[3]);
  put(MUX + 4, pins[4]);
  put(D + 12, pins[5]);
}
static int done(void) {
  fence();
  if (!wait_for(SPI, 32768, 1000))
    return 0;
  field(SPI, 0, 16384);
  fence();
  return 1;
}
static int tx(int b) {
  put(SPI, 0x29);
  put(SPI + 8, b & 255);
  return done();
}
static int status(int cmd, int n) {
  cs(0);
  if (!tx(cmd))
    return -1;
  int v = 0;
  while (n--) {
    put(SPI, 0x1029);
    put(SPI + 8, 255);
    if (!done())
      return -1;
    v = get(SPI + 8) & 255;
  }
  cs(1);
  return v;
}
static int open_flash(void) {
  pins[0] = get(D);
  pins[1] = get(D + 8);
  pins[2] = get(D + 28);
  pins[3] = get(MUX);
  pins[4] = get(MUX + 4);
  pins[5] = get(D + 12);
  owned = 1;
  put(0x40200, 0);
  field(MUX + 4, 2, 0);
  field(MUX, 0x10020, 0);
  field(D, 0, 13);
  field(D + 8, 61, 2);
  field(D + 28, 0, 16);
  field(D + 12, 0, 2);
  put(SPI, 40);
  put(SPI + 4, 7);
  put(SPI, 0x4029);
  cs(1);
  if (status(159, 3) != 20 || (status(5, 1) & 1))
    return 0;
  int qe = status(53, 1);
  return qe >= 0 && (qe & 2);
}
static int dma(Bytes dst, u32 n, int quad, int decode) {
  put(0x13008, 0);
  put(0x13000, decode ? 131 : 2);
  put(SPI, quad ? 0x1821 : 0x1029);
  put(SPI + 12, bus(dst));
  put(SPI + 16, n);
  if (!done())
    return 0;
  put(0x13000, 0);
  return 1;
}
static int read_at(u32 a, Bytes dst, int n, int quad, int decode) {
  cs(0);
  if (!tx(quad ? 107 : 3) || !tx(a >> 16) || !tx(a >> 8) || !tx(a))
    return 0;
  if (quad && !dma(dummy, 4, 1, 0))
    return 0;
  if (!dma(dst, n, quad, decode))
    return 0;
  put(SPI, 41);
  cs(1);
  return 1;
}
static void invalidate(u32 a, u32 end) {
  for (; a < end; a += 4)
    put(a, 0);
}
static int map_flash(u16 key) {
  put(SPI, 0);
  field(MUX, 65536, 0);
  put(0x40200, 0xf00000);
  put(0x40200, 0);
  put(0x40204, 1);
  put(0x40200, 0x280381);
  field(0x40200, 0xf00000, 0x900000);
  put(0x4020c, 0x4000);
  put(0x40304, key);
  put(0x13004, key);
  field(CACHE, 768, 0);
  invalidate(0x1f00000, 0x1f04000);
  invalidate(0x1f08000, 0x1f0a200);
  invalidate(0x1f0b000, 0x1f0b200);
  fence();
  field(CACHE, 0, 768);
  mask();
  if (!wait_for(CACHE, 16384, 1000))
    return 0;
  put(0x40300, 1);
  field(CACHE, 0, 768);
  fence();
  return 1;
}
// SPEC 5.1–5.4. Accept only the compact 96-byte layout.
#ifdef E_HW
// CRC16 peripheral 0x13500 (+0 FIFO, +4 result/seed). CRC16/XMODEM, same as software.
u16 crc(Bytes p, u32 n) {
  put(0x13504, 0);
  while (n--)
    put(0x13500, *p++);
  fence();
  return get(0x13504);
}
#else
u16 crc(Bytes p, u32 n) {
  u16 v = 0;
  while (n--) {
    v ^= *p++ << 8;
    for (int i = 0; i < 8; i++)
      v = (v << 1) ^ ((v & 32768) ? 0x1021 : 0);
  }
  return v;
}
#endif
// Variant D: no directory compare, no per-file CRC. Reads the first 32 B of
// the header once (handed to the app as context) and one entry sanity check.
static int metadata(void) {
  put(0x13004, 65535);
  put(0x40304, 65535);
  return read_at(0, meta, 32, 0, 1);
}
// Variant E: D + app.bin whole-file CRC16 (formats.rs crc16: poly 0x1021,
// init 0, MSB first, no reflect, no xorout; over decrypted file bytes as seen
// through the mapped window). Optional extras via -D:
//   E_CFG: also check cfg_tool.bin CRC     E_HDR: area header/entry line CRC + types
static int name_is(Bytes p, const char *n) {
  for (int i = 0; i < 16; i++) {
    if (p[i] != (u8)n[i]) return 0;
    if (!n[i]) return 1;
  }
  return 0;
}
static int file_crc(Bytes x, u32 o, u32 size, const char *n, u32 *addr, u32 *len) {
  if (x[o + 12] != 0x82 || !name_is(x + o + 16, n)) return 0;
  u32 a = word(x + o + 4), l = word(x + o + 8);
#ifdef E_HDR
  if (crc(x + o + 2, 30) != half(x + o)) return 0;
#endif
  if (!l || a < o + 32 || a > size || l > size - a) return 0;
  if (crc(x + a, l) != half(x + o + 2)) return 0;
  *addr = a; *len = l;
  return 1;
}
static u32 checked_entry(void) {
  Bytes x = mem(X);
  u32 size = word(x + 8), pc = word(x + 4);
  if (size < 288 || size > 0xfb000 || (pc & 3) || pc < X + 288 || pc >= X + size)
    return 0;
#ifdef E_HDR
  if (crc(x + 2, 30) != half(x) || x[12] != 0x83 || !name_is(x + 16, "app_area_head"))
    return 0;
#endif
  int app = 0;
#ifdef E_CFG
  int cfg = 0;
#endif
  for (int i = 0; i < 8; i++) {
    u32 o = 32 + 32 * i, a, l;
    if (file_crc(x, o, size, "app.bin", &a, &l)) {
      if (app || pc - X < a || pc - X - a >= l) return 0;
      app = 1;
    }
#ifdef E_CFG
    if (file_crc(x, o, size, "cfg_tool.bin", &a, &l)) cfg = 1;
#endif
  }
#ifdef E_CFG
  if (!cfg) return 0;
#endif
  return app ? pc : 0;
}
static void copy(Bytes dst, Bytes src, int n) {
  while (n--)
    *dst++ = *src++;
}
static void store(Bytes p, u32 v) {
  for (int i = 0; i < 4; i++, v >>= 8)
    p[i] = v;
}
void local(void) {
  u32 unit, r2, r3;
  if (!open_flash() || !metadata() || !fuse(1, 3, &unit) || !fuse(0, 2, &r2) ||
      !fuse(0, 3, &r3))
    return;
  u16 key = unit >> 8;
  if (key == 65535) {
    if (!read_at(0xfff00, buf, 10, 0, 0) || (!word(buf) && !word(buf + 4)) ||
        crc(buf, 8) != half(buf + 8))
      return;
    key = half(buf + 5);
    if (key == 65535)
      return;
  }
  if (!read_at(0xfff40, buf, 8, 0, 0) || !map_flash(key))
    return;
  u32 pc = checked_entry();
  if (!pc)
    return;
  put(0x11d00, 0);
  Bytes ctx = mem(R + 136);
  copy(ctx + 24, meta, 32);
  store(ctx, R + 160);
  store(ctx + 4, 0x4000);
  store(ctx + 8, X);
  store(ctx + 12, key | ((r2 | (r3 & 0xfff238fc)) << 16));
  copy(ctx + 16, buf, 8);
  store(ctx + 80, 0);
  store(ctx + 84, 0);
  store(ctx + 88, 0);
  mask();
  fence();
  jump(pc, ctx);
}
