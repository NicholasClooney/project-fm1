// Exercise the same specialization and M61 IO gate on host memory only.
#include <assert.h>
#include <stdio.h>
#include <string.h>
#include "ble-boot/m61-joint/io/io.h"
#define HOST
#include "expand.c"
#include "handoff.c"

_Alignas(4) Byte arena[ARENA];

int main(void) {
    Byte expected[BODY];
    memset(arena, 0xa5, ARENA);
    assert(fread(arena + ARENA - STREAM, 1, STREAM, stdin) == STREAM);
    assert(fread(expected, 1, BODY, stdin) == BODY && getchar() == EOF);
    assert(boot(expected) == expected && decoded);
    assert(!memcmp(arena, expected, BODY));
    for (unsigned i = BODY; i < BODY + STATE_BYTES; ++i) assert(!arena[i]);

    const unsigned base = 0x20a0 + BODY + STATE_BYTES;
    const unsigned offsets[] = {408, 692, 976, 1252};
    for (unsigned slot = 0; slot < 4; ++slot) {
        M61DMA pinned = {base, 0x9400, slot, 0, 0};
        assert(!m61_dma(&pinned, M61_SUBMIT, 0, 0, 0));
        M61DMA released = {base, base, slot, 0, 0};
        assert(m61_dma(&released, M61_SUBMIT, 0, 0, 0));
        assert(m61_dma(&released, M61_BEAT, base + offsets[slot],
                       slot < 2 ? 264 : 256, slot < 2));
        for (unsigned op = M61_COMPLETE; op <= M61_IDLE; ++op)
            assert(m61_dma(&released, op, 0, 0, 0));
    }
}
