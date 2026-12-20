#include "io.h"
#include "screen.h"
// Ports: base 0x50000 + 0x40 * port. A=0, C=2. FM-1 pins: clk PC9, mosi PC10, cs PC7, dc PC8, backlight PA2 (low = on).
#define PA 0
#define PC 2
#define S1 0x11d00
#define MUX1 0x51020
static void pin(u32 port, u32 n, int high) {
  field(0x50000 + 0x40 * port, high ? 0 : 1u << n, high ? 1u << n : 0);
}
static void out(u32 port, u32 n) { field(0x50000 + 0x40 * port + 8, 1u << n, 0); }
static void wait_done(void) {
  u32 t = 2000000;
  fence();
  while (!(get(S1) & 0x8000) && --t) {
  }
  put(S1, (get(S1) & ~0x8000u) | 0x4000);
}
static void send(u32 b) {
  put(S1 + 8, b & 255);
  wait_done();
}
static void cmd(u32 c, const u8 *d, int n) {
  pin(PC, 7, 0);
  pin(PC, 8, 0);
  send(c);
  pin(PC, 8, 1);
  while (n--)
    send(*d++);
  pin(PC, 7, 1);
}
static void span(u32 c, u32 from, u32 size) {
  u32 to = from + size - 1;
  u8 d[4] = {from >> 8, from, to >> 8, to};
  cmd(c, d, 4);
}
static void window(u32 x, u32 y, u32 w, u32 h) {
  span(0x2a, x, w);
  span(0x2b, y, h);
  pin(PC, 7, 0);
  pin(PC, 8, 0);
  send(0x2c);
  pin(PC, 8, 1);
}
void screen_rect(u32 x, u32 y, u32 w, u32 h, u32 color) {
  window(x, y, w, h);
  for (u32 i = 0; i < w * h; i++) {
    send(color >> 8);
    send(color);
  }
  pin(PC, 7, 1);
}
void screen_init(void) {
  field(MUX1, 0, 0x10);
  pin(PC, 7, 1);
  pin(PC, 8, 0);
  pin(PC, 9, 0);
  pin(PC, 10, 0);
  out(PC, 7);
  out(PC, 8);
  out(PC, 9);
  out(PC, 10);
  pin(PA, 2, 1);
  out(PA, 2);
  put(S1, 0x4021);
  put(S1 + 4, 4);
  static const u8 p55[1] = {0x55}, p00[1] = {0};
  cmd(0x01, 0, 0);
  settle(3000000);
  cmd(0x11, 0, 0);
  settle(2400000);
  cmd(0x3a, p55, 1);
  cmd(0x36, p00, 1);
  cmd(0x21, 0, 0);
  cmd(0x13, 0, 0);
  screen_rect(0, 0, 240, 240, BLACK);
  cmd(0x29, 0, 0);
  pin(PA, 2, 0);
}
