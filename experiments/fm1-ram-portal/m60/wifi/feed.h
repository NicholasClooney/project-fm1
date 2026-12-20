#include <stdint.h>

enum { BLOCK_BYTES = 512, BLOCKS = 176 };
static unsigned cursor;

/* Little-endian block number followed by exactly one block. */
static int feed(volatile uint8_t *dst, const uint8_t *p, unsigned n, uint8_t *ack)
{
    if (n != BLOCK_BYTES + 2)
        return 0;
    unsigned seq = p[0] + 256u * p[1];
    if (seq >= BLOCKS || (seq != cursor && seq + 1 != cursor))
        return 0;
    dst += seq * BLOCK_BYTES;
    for (unsigned i = 0; i < BLOCK_BYTES; i++) {
        if (seq == cursor)
            dst[i] = p[i + 2];
        else if (dst[i] != p[i + 2])
            return 0;
    }
    cursor = seq + 1;
    ack[0] = cursor;
    ack[1] = cursor >> 8;
    return 1;
}
