#include "link.h"

_Static_assert(offsetof(Link, offset) == sizeof(void *) + 4, "cursor layout");
_Static_assert(sizeof(((Link *)0)->offset) == 4, "offset width");
Link state;

// One externally supplied event per call. Caller reads TX and progress in state.
bool step(unsigned op, uint64_t now, uint8_t *bytes, uint32_t length,
          uint16_t interval, uint16_t timeout, uint64_t map, unsigned hop) {
    switch (op) {
    case 0: return advertise(&state, bytes, length);
    case 1: return scan(&state);
    case 2: return connect_link(&state, now, interval, timeout, map, hop);
    case 3: return tick(&state, now);
    case 4: return receive(&state, bytes, length, now);
    case 5: tx_done(&state); return true;
    default: disconnect_link(&state); return false;
    }
}
