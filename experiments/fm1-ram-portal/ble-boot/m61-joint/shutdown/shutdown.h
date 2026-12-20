#ifndef M61_SHUTDOWN_H
#define M61_SHUTDOWN_H
#include <stdbool.h>

// The operation number is M57's enum Op, STOP_INPUT through SPY.
enum {
    M61_CONFIRMED = 1, M61_CONTINUOUS = 2, M61_BOTH_CORES_IDLE = 4,
    M61_BUS_IDLE = 8, M61_RADIO_QUIET = 16, M61_SYNTH_OFF = 32,
    M61_PENDING_EMPTY = 64, M61_DRAIN_BOUND = 128
};
enum {
    M61_LATE_DMA = 1, M61_LATE_IRQ = 2, M61_RESET = 4, M61_GAP = 8
};
bool m61_shutdown(unsigned session, unsigned tick, unsigned op,
                  unsigned evidence, unsigned hazards);
#endif
