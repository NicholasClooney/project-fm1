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
u16 crc(Bytes p, u32 n) {
  u16 v = 0;
  while (n--) {
    v ^= *p++ << 8;
    for (int i = 0; i < 8; i++)
      v = (v << 1) ^ ((v & 32768) ? 0x1021 : 0);
  }
  return v;
}
static int valid(Bytes p) { return crc(p + 2, 30) == half(p); }
static int name(Bytes p, const char *s) {
  for (int i = 0; i < 16; i++) {
    if (p[16 + i] != s[i])
      return 0;
    if (!s[i])
      return 1;
  }
  return 0;
}
static int metadata(void) {
  put(0x13004, 65535);
  put(0x40304, 65535);
  for (int a = 0; a < 160; a += 32) {
    if (!read_at(a, meta + a, 32, 0, 1) || !valid(meta + a) ||
        !read_at(a, buf, 32, 1, 1))
      return 0;
    for (int i = 0; i < 32; i++)
      if (meta[a + i] != buf[i])
        return 0;
  }
  Bytes b = meta + 32, c = b + 32, d = c + 32, k = d + 32;
  if (word(meta + 8) != 0xff000 || half(meta + 12) != 0x1010 ||
      !name(b, "uboot.boot") || b[12] || word(b + 4) != 160 ||
      word(b + 8) < 17 || word(b + 8) > 16128 || !name(c, "isd_config.ini") ||
      c[12] != 2 || word(c + 4) != 0x3fa0 || word(c + 8) != 96 ||
      !name(d, "app_dir_head") || d[12] != 129 || word(d + 4) != 0x4000 ||
      word(d + 8) + 1 > 1 || !name(k, "key_mac") || k[12] != 18 ||
      word(k + 4) != 0xff000 || word(k + 8) != 4096)
    return 0;
  if (!read_at(0x3fa0, buf, 96, 0, 0) || crc(buf, 96) != half(c + 2) ||
      crc(buf, 32) != half(buf + 32))
    return 0;
  static const char profile[] =
      "\4OSC\0OSC0\4OSC_FREQ\0\000\066\156\001"
      "\4SYS_CLK\0\000\052\165\025\4HSB_DIV\0\1\0\0\0\4LSB_DIV\0\2\0\0\0";
  _Static_assert(sizeof profile == 63, "profile");
  for (int i = 0; i < 62; i++)
    if (buf[i + 34] != profile[i])
      return 0;
  return 1;
}
static u32 checked_entry(void) {
  Bytes x = mem(X);
  if (!valid(x) || x[12] != 131 || !name(x, "app_area_head"))
    return 0;
  u32 size = word(x + 8), pc = word(x + 4);
  if (size < 288 || size > 0xfb000 || (pc & 3))
    return 0;
  int app = 0, cfg = 0;
  u32 end = 288;
  for (int i = 1; i <= 8; i++) {
    Bytes p = x + i * 32;
    if (!valid(p) || (!word(p) && !word(p + 4))) {
      // Only homogeneous blank tail slots may terminate the table.
      u8 blank = *p;
      if (blank != 0 && blank != 255)
        return 0;
      while (p < x + 288)
        if (*p++ != blank)
          return 0;
      break;
    }
    u32 a = word(p + 4), n = word(p + 8);
    if (p[12] == 130) {
      if (a < end || a > size || !n || n > size - a ||
          crc(x + a, n) != half(p + 2))
        return 0;
      end = a + n;
      if (name(p, "app.bin")) {
        if (app++ || pc < X + a || pc >= X + end || X + end - pc < 2)
          return 0;
      } else if (name(p, "cfg_tool.bin") && cfg++)
        return 0;
    } else if ((p[12] != 18 && p[12] != 146) || a >= 0x100000 ||
               n > 0x100000 - a)
      return 0;
  }
  return app && cfg ? pc : 0;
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
