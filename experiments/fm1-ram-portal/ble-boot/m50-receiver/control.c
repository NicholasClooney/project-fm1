#include <stdint.h>
#include <stddef.h>
extern void *memcpy(void *, const void *, size_t);
extern int memcmp(const void *, const void *, size_t);

uint8_t receive(const uint8_t *p, uint16_t n) {
    static uint8_t data[256];
    static uint16_t total, next, last;
    uint16_t crc = 0xffff;
    if (n < 7 || n > 20) return 0x80;
    for (unsigned i = 0; i < n; i++) {
        crc ^= p[i] << 8;
        for (unsigned j = 0; j < 8; j++)
            crc = (crc << 1) ^ ((crc & 0x8000) ? 0x1021 : 0);
    }
    unsigned len = p[0] | p[1] << 8, off = p[2] | p[3] << 8;
    unsigned end = off + n - 6;
    if (crc || len > sizeof data || end > len || (next && total != len)) return 0x80;
    if (off != next)
        return off == last && end == next && !memcmp(data + off, p + 4, n - 6) ? 0 : 0x80;
    memcpy(data + off, p + 4, n - 6);
    total = len;
    last = off;
    next = end;
    return 0;
}
