// Run one cold start per process. P33, ENC and Timer0 are transaction models.
// XIP points at separately supplied synthetic plaintext, never executable code.
#include "io.h"
#include <assert.h>
#include <stdio.h>
#include <string.h>
void boot(Bytes);
u16 crc(Bytes, u32);
static char *scenario;
#define IS(s) (!strcmp(scenario, s))
static u8 flash[1 << 20], ram[0x80000], before[sizeof ram], desc[16], p33[256];
#define x (flash + 0x4000)
#define r (ram + 0x7fd80)
static u32 reg[0x51100 / 4], cache, cycles, events, reads, play, calls, reset,
    watch, cleared;
static u16 column, latched;
static int op, addr, phase, cmd, address, idx, quad_dummy, ready, masked,
    synced;
static Bytes destination;
static void w16(u8 *p, u16 v) {
  p[0] = v;
  p[1] = v >> 8;
}
static void w32(u8 *p, u32 v) {
  w16(p, v);
  w16(p + 2, v >> 16);
}
static void seal(u8 *p) { w16(p, crc(p + 2, 30)); }
static void record(u8 *p, int attr, const char *name, u32 a, u32 len) {
  p[12] = attr;
  strcpy((char *)p + 16, name);
  w32(p + 4, a);
  w32(p + 8, len);
  seal(p);
}
static void fixture(void) {
  memset(ram, 0xa5, sizeof ram);
  assert(crc((Bytes) "123456789", 9) == 0x31c3);
  w32(flash + 8, 0xff000);
  w16(flash + 12, 0x1010);
  seal(flash);
  record(flash + 32, 0, "uboot.boot", 160, 16128);
  u8 *c = flash + 0x3fa0;
  c[0] = 1;
  w16(c + 32, crc(c, 32));
  const char *keys[] = {"OSC", "OSC_FREQ", "SYS_CLK", "HSB_DIV", "LSB_DIV"};
  u32 values[] = {0x3043534f, 24000000, 360000000, 1, 2};
  int j = 34;
  for (int i = 0; i < 5; i++) {
    c[j++] = 4;
    strcpy((char *)c + j, keys[i]);
    j += strlen(keys[i]) + 1;
    w32(c + j, values[i]);
    j += 4;
  }
  assert(j == 96);
  if (IS("external"))
    memcpy(c + 35, "ENABLE_SDRAM", 12);
  w16(flash + 66, crc(c, 96));
  record(flash + 64, 2, "isd_config.ini", 0x3fa0, 96);
  record(flash + 96, 129, "app_dir_head", 0x4000, IS("banks") ? 1 : ~0u);
  record(flash + 128, 18, "key_mac", 0xff000, 4096);
  if (IS("config"))
    c[3] ^= 1;
  if (IS("header"))
    flash[1] ^= 2;
  if (IS("record"))
    flash[98] ^= 1;
  record(x, 131, "app_area_head",
         X + (IS("unaligned") ? 289
              : IS("outside") ? 320
                              : 288),
         IS("long") ? 0xfb001 : 0xfb000);
  memset(x + 288, 42, 64);
  w16(x + 34, crc(x + 288, 32));
  record(x + 32, 130, "app.bin", IS("wrap") ? 0xfffffff0 : 288,
         IS("empty") ? 0 : 32);
  w16(x + 66, crc(x + 320, 32));
  record(x + 64, 130, "cfg_tool.bin", 320, IS("overflow") ? 0xffffffff : 32);
  record(x + 96, 18, "PRCT", 0, 0x93000);
  if (IS("child"))
    x[98] ^= 1;
  if (IS("app") || IS("bypass"))
    x[300] ^= 1;
  if (IS("secondary"))
    x[330] ^= 1;
  if (IS("pending")) {
    w16(r + 10, 0x5a0d);
    w16(r + 8, crc(r + 10, 78));
  }
  if (IS("uart"))
    memcpy(r, "UART_UPDATE_CUSTOM", 19);
  if (IS("bypass") || IS("once"))
    memcpy(r, "BOOTANY", 8);
  if (IS("base"))
    desc[4] = 1;
  if (IS("fallback")) {
    w16(flash + 0xfff05, 0x4567);
    w16(flash + 0xfff08, crc(flash + 0xfff00, 8));
  }
  memcpy(flash + 0xfff40, "12345678", 8);
  memcpy(before, ram, sizeof ram);
  reg[0x50000 / 4] = 0x604;
  reg[0x50008 / 4] = 65535;
  reg[0x1000c / 4] = 48;
  p33[128] = 16;
}
void fence(void) { synced = 1; }
void mask(void) { masked = 1; }
void parked(void) { assert(reset == 1); }
void selected(void) {
  assert(!reads);
  play++;
}
Bytes mem(u32 a) {
  if (a == X) {
    assert(masked && synced && reg[0x40300 / 4] == 1 &&
           reg[0x40200 / 4] == 0x980381);
    assert(reg[0x4020c / 4] == 0x4000 && reg[0x40204 / 4] == 1 &&
           cleared == 6400);
    assert(!reg[SPI / 4] && reg[0x40304 / 4] == 0x4567);
    return x;
  }
  assert(a == R || a == R + 136);
  return ram + (a - 0x1c00000);
}
void jump(u32 pc, Bytes ctx) {
  assert(masked && synced && pc == X + 288 && ctx == r + 136);
  assert(!reg[0x11d00 / 4] && !reg[SPI / 4] && reg[0x50000 / 4] == 0x604);
  assert(word(ctx) == R + 160 && word(ctx + 4) == 0x4000 && word(ctx + 8) == X);
  assert(word(ctx + 12) == 0x38fd4567 && !memcmp(r + 152, "12345678", 8));
  assert(!memcmp(r + 160, flash, 32) && !word(ctx + 80) && !word(ctx + 84) &&
         !word(ctx + 88));
  if (IS("once"))
    assert(!word(r) && !word(r + 4));
  calls++;
}
u32 bus(Bytes dst) {
  destination = dst;
  return 12;
}
u32 get(u32 a) {
  assert(++events < 2000000);
  if (a == CACHE)
    return cache | (IS("cache") ? 0 : 16384);
  assert(a < sizeof reg && !(a & 3));
  u32 v = reg[a / 4];
  if (a == 0x10400 && v == 1 && !IS("timer")) {
    if (!cycles)
      assert((reg[0x1000c / 4] & 0x1f0) == 0x1f0);
    cycles += reg[0x10408 / 4];
    return v | 32768;
  }
  if (a == 0x13e08 && IS("p33"))
    return v | 2;
  if (a == SPI && ready)
    return v | 32768;
  if (a == 0x50004) {
    assert(!(reg[0x50000 / 4] & 4) && !(reg[0x50008 / 4] & 4));
    assert(latched == 0xff7f || latched == 0xfbff);
    int down =
        IS("both") ||
        (latched == 0xff7f ? IS("rec")
                           : IS("play") || (IS("early") && cycles < 30000000));
    return down ? 0 : 64;
  }
  return v;
}
static void serial(u32 v) {
  if (!(v & 1)) {
    phase = 0;
    return;
  }
  if (!(v & 16))
    return;
  u32 *data = &reg[0x13e0c / 4];
  if (!phase)
    op = *data;
  else if (phase == 1)
    addr = *data;
  else {
    if (op == 128) {
      if (addr == 178) {
        u32 row = p33[176] ? (IS("fallback") || IS("unit") ? ~0u : 0x456700)
                           : ((p33[177] >> 6) == 2 ? 1 : 65535);
        *data = (row >> (((p33[177] >> 2) & 3) * 8)) & 255;
      } else
        *data = p33[addr];
    } else if (op == 64)
      p33[addr] &= *data;
    else if (op == 32) {
      assert(reset && addr == 128 && *data == 16);
      watch++;
    } else {
      assert(!op);
      p33[addr] = *data;
    }
  }
  phase++;
  reg[0x13e08 / 4] &= ~16;
}
void put(u32 a, u32 v) {
  synced = 0;
  if (a == CACHE) {
    cache = v;
    return;
  }
  if (a >= 0x1f00000) {
    assert(!v && !(cache & 768) &&
           ((a < 0x1f04000) || (a >= 0x1f08000 && a < 0x1f0a200) ||
            (a >= 0x1f0b000 && a < 0x1f0b200)));
    cleared++;
    return;
  }
  assert(a < sizeof reg && !(a & 3));
  u32 old = reg[a / 4];
  reg[a / 4] = v;
  if (a == 0x13e08)
    serial(v);
  if (a == 0x1000c && (v & 256)) {
    assert(p33[9] == 11 && p33[6] == 3 && !(p33[128] & 16));
    if (IS("clock"))
      reg[a / 4] = 0;
  }
  if (a == 0x50000) {
    if ((v & 8) && !(old & 8))
      column = column * 2 + !!(v & 16);
    if ((v & 2) && !(old & 2))
      latched = column;
  }
  if (a == D && (v & 1)) {
    idx = address = quad_dummy = 0;
  }
  if (a == SPI && (v & 16384))
    ready = 0;
  if (a == SPI + 8) {
    assert(!(reg[D / 4] & 1) && latched == 65535);
    ready = !IS("spi");
    if (!idx++) {
      reads++;
      cmd = v;
      assert(cmd == 159 || cmd == 5 || cmd == 53 || cmd == 3 || cmd == 107);
    } else if (cmd == 3 || cmd == 107)
      address = address * 256 + v;
    else
      reg[a / 4] = cmd == 159  ? (IS("capacity") ? 21 : 20)
                   : cmd == 53 ? (IS("qe") ? 0 : 2)
                               : IS("busy");
  }
  if (a == SPI + 16) {
    assert(idx == 4 && v && v <= 96 && reg[(SPI + 12) / 4] == 12 &&
           address + v <= sizeof flash);
    assert((cmd == 107 && reg[SPI / 4] == 0x1821) ||
           (cmd == 3 && reg[SPI / 4] == 0x1029));
    ready = !IS("dma");
    if (cmd == 107 && !quad_dummy++) {
      assert(v == 4);
      return;
    }
    assert(reg[0x13000 / 4] == (address < 160 ? 131 : 2));
    if (ready)
      for (u32 i = 0; i < v; i++)
        destination[i] = flash[address + i];
    if (ready && cmd == 107 && IS("width"))
      destination[0] ^= 1;
  }
  if (a == 0x10000) {
    assert((v & 16) && !memcmp(r, "usb_update_mode", 16) && !reg[SPI / 4] &&
           !reg[0x40200 / 4]);
    reset++; // Intentionally ignore reset, require bounded watchdog fallback.
  }
}
int main(int argc, char **argv) {
  assert(argc == 2);
  scenario = argv[1];
  fixture();
  boot(desc);
  assert(reset == 1 && watch == !IS("p33"));
  assert(calls ==
         (IS("return") || IS("fallback") || IS("early") || IS("once")));
  assert(play == IS("play"));
  if (IS("play") || IS("rec") || IS("both"))
    assert(cycles >= 60000000 && !reads);
  if (IS("pending") || IS("uart") || IS("base") || IS("clock") || IS("timer"))
    assert(!reads);
  assert(reg[0x50000 / 4] == 0x604 && reg[0x50008 / 4] == 65535);
  for (u32 i = 0; i < sizeof ram; i++) {
    int j = (int)i - 0x7fd80;
    if ((j >= 0 && j < 16) ||
        (calls && ((j >= 136 && j < 192) || (j >= 216 && j < 228))))
      continue;
    assert(before[i] == ram[i]);
  }
}
