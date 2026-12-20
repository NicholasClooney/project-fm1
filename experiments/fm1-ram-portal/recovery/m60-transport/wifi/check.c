#include "feed.h"
#include <assert.h>
#include <stdio.h>
#include <string.h>

int main(void)
{
    static uint8_t guard[90112 + 2], packet[515], ack[2];
    uint8_t *dst = guard + 1;
    memset(guard, 0xaa, sizeof guard);
    for (unsigned i = 0; i < BLOCKS; i++) {
        packet[0] = i;
        packet[1] = 1;
        assert(!feed(dst, packet, 514, ack));
        packet[1] = 0;
        packet[0] = i + 1;
        assert(!feed(dst, packet, 514, ack));
        packet[0] = i;
        assert(!feed(dst, packet, 513, ack));
        assert(!feed(dst, packet, 515, ack));
        for (unsigned j = 0; j < 512; j++)
            packet[j + 2] = (uint8_t)(i ^ j);
        assert(feed(dst, packet, 514, ack));
        assert(feed(dst, packet, 514, ack));
        assert(ack[0] == i + 1 && !ack[1]);
        packet[513] ^= 1;
        assert(!feed(dst, packet, 514, ack));
    }
    packet[0] = 176;
    assert(!feed(dst, packet, 514, ack));
    packet[0] = 0;
    assert(!feed(dst, packet, 514, ack));
    for (unsigned i = 0; i < 90112; i++)
        assert(dst[i] == (uint8_t)((i / 512) ^ i));
    assert(guard[0] == 0xaa && guard[90113] == 0xaa && cursor == 176);
    puts("PASS 90112 bytes, 176 blocks, retries, bounds and guards");
}
