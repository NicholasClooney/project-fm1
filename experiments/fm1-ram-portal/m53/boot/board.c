#include "io.h"
// WL82 SPEC 2.2, 3.1–3.3. No dependency on Timer0 before the switch.
#define T 0x10400
#define P 0x13e08
static int pm(u32 op, u32 reg, u32 value) {
  put(P, get(P) | 1);
  for (int i = 0; i < 3; i++) {
    field(P, 0, 12);
    put(P + 4, i == 0 ? op : i == 1 ? reg : value);
    field(P, 0, 16);
    int n = 256;
    while (get(P) & 2)
      if (!--n) {
        field(P, 1, 0);
        return -1;
      }
  }
  int out = get(P + 4) & 255;
  field(P, 1, 0);
  return out;
}
void fallback(void) { pm(32, 128, 16); }
static int voltage(int reg, int bits, int value) {
  int old = pm(128, reg, 94);
  return old >= 0 && pm(0, reg, (old & ~bits) | value) >= 0 &&
         pm(128, reg, 94) == ((old & ~bits) | value);
}
int power(void) {
  if (pm(64, 128, 239) < 0 || (pm(128, 128, 94) & 16))
    return 0;
  settle(2);
  for (int r = 0xd0; r <= 0xdf; r++)
    if (pm(0, r, 0) < 0)
      return 0;
  for (int r = 0xad; r <= 0xaf; r++)
    if (pm(0, r, 0) < 0)
      return 0;
  settle(2);
  if (!voltage(9, 15, 11) || !voltage(6, 7, 3))
    return 0;
  field(0x1000c, 2, 0);
  settle(2);
  field(0x1000c, 256, 0);
  settle(2);
  field(0x10014, 255, 6);
  put(0x119a0, 0x45400200);
  put(0x119a4, 0x3f503026);
  field(0x119a0, 0, 1);
  settle(10);
  field(0x119a0, 0, 2);
  field(0x119a8, 3, 0);
  field(0x119a8, 0xfc007fc, 0x9400228);
  field(0x119ac, 0x7f7ffff, 0x750310c);
  field(0x119a8, 0, 1);
  settle(10);
  field(0x119a8, 0, 2);
  settle(90);
  field(0x1000c, 0, 192);
  field(0x10008, 0x30700, 0x10200);
  field(0x1000c, 0, 256);
  return (get(0x1000c) & 0x1c2) == 0x1c0 &&
         (get(0x10008) & 0x30700) == 0x10200 && (get(0x10014) & 255) == 6 &&
         get(0x119a0) == 0x45400203 && get(0x119a4) == 0x3f503026 &&
         (get(0x119a8) & 0xfc007ff) == 0x940022b &&
         (get(0x119ac) & 0x7f7ffff) == 0x750310c;
}
int wait_for(u32 a, u32 bit, u32 us) {
  put(T, 16384);
  put(T + 4, 0);
  put(T + 8, 60 * us);
  put(T, 1);
  u32 n = 512 * us + 256;
  int ok = 0;
  do {
    if (get(a) & bit) {
      ok = 1;
      break;
    }
    if (a != T && (get(T) & 32768))
      break;
  } while (--n);
  put(T, 16384);
  return ok;
}
static int delay(u32 us) { return wait_for(T, 32768, us); }
// SPEC 3.5
int fuse(u32 bank, u32 row, u32 *out) {
  *out = 0;
  if (pm(0, 176, bank << 6) < 0)
    return 0;
  int count = (get(0x10200) & 255) ? 4 : 3;
  for (int i = 0; i < count; i++) {
    int ok = pm(0, 177, (row << 6) | (i << 2) | 2) >= 0 && delay(50);
    int b = ok ? pm(128, 178, 94) : -1;
    if (pm(0, 177, 0) < 0 || b < 0)
      return 0;
    *out |= (u32)b << (8 * i);
  }
  return 1;
}
// SPEC 8.2
#define A 0x50000
static void shift(u32 w) {
  for (int b = 32768; b; b >>= 1) {
    field(A, 16, (w & b) ? 16 : 0);
    field(A, 0, 8);
    field(A, 8, 0);
  }
  field(A, 0, 2);
  field(A, 2, 0);
}
int keys(void) {
  u32 saved[6];
  for (int i = 0; i < 6; i++)
    if (i != 1)
      saved[i] = get(A + i * 4);
  u32 h = get(A + 448);
  field(A + 448, 0x240, 0);
  field(A, 0x61e, 0);
  field(A + 8, 30, 0x140);
  field(A + 12, 0, 0x140);
  field(A + 16, 0, 0x140);
  field(A + 20, 0x140, 0);
  int alive = 3;
  for (int i = 0; i <= 50 && alive; i++) {
    if (i && !delay(20000))
      goto fault;
    shift(0xff7f);
    if (!delay(10))
      goto fault;
    if (get(A + 4) & 64)
      alive &= ~1;
    shift(0xfbff);
    if (!delay(10))
      goto fault;
    if (get(A + 4) & 64)
      alive &= ~2;
  }
  goto finish;
fault:
  alive = -1;
finish:
  shift(0xffff);
  for (int i = 5; i >= 0; i--)
    if (i != 1)
      put(A + i * 4, saved[i]);
  put(A + 448, h);
  return alive;
}
