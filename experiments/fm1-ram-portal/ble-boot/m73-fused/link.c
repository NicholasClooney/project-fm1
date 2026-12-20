// Build in place of ble-boot/m53-boot/protocol/link.c. Keep the legacy event API and
// share its private ATT, signalling, SMP and staging implementation.
#include "../m53-boot/protocol/link.c"
#include "link.h"

unsigned m73_dispatch(Link *l, unsigned length, uint8_t out[27]) {
    // M68 has already checked the complete basic frame and nonzero CID.
    // M53 also rejects an empty payload before looking at the opcode.
    l->need = length;
    unsigned n = dispatch(l, out);
    l->need = 0;
    return n;
}
