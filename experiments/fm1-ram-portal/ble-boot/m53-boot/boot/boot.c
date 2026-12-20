#include "io.h"
// SPEC 6.2 and 7. Inspect before the overlapping reset marker.
u16 crc(Bytes, u32);
static int match(Bytes p, const char *s) {
  while (*s && *p == *s) {
    p++;
    s++;
  }
  return !*s && !*p;
}
void boot(Bytes desc) {
  Bytes r = mem(R);
  int pending =
      (half(r + 8) && half(r + 10) && crc(r + 10, 78) == half(r + 8)) ||
      match(r, "UARTUPDATE") || match(r, "UART_UPDATE_CUSTOM") ||
      match(r, "usb_update_mode");
  if (match(r, "BOOTANY"))
    for (int i = 0; i < 8; i++)
      r[i] = 0;
  if (power()) {
    int k = keys();
    if (k == 2)
      play_entry();
    if (!k && !pending && desc && !word(desc + 4))
      local();
  }
  // SPEC 4.2. Also reached on any unexpected return.
  mask();
  release();
  put(0x11d00, 0);
  put(0x10400, 16384);
  for (int i = 0; i < 16; i++)
    r[i] = "usb_update_mode"[i];
  fence();
  field(0x10000, 0, 16);
  fence();
  settle(10000);
  fallback();
#ifdef HOST
  parked();
#else
  for (;;)
    __asm__ volatile("nop");
#endif
}
