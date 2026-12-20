#include "shutdown.h"
// M57 keeps Event and the phase private. Compile the receiver exactly once.
#ifdef M61_HOST_TEST
#define main original_m57_main
#pragma clang diagnostic push
#pragma clang diagnostic ignored "-Wreturn-type" // renamed main has implicit return
#include <ble-boot/m53-boot/staging/check.c>
#pragma clang diagnostic pop
#undef main
#else
#include <ble-boot/m53-boot/staging/stage.c>
#endif

_Static_assert(STOP_INPUT == 7 && SPY == 20, "M57 operation numbers");

bool m61_shutdown(unsigned session, unsigned tick, unsigned op,
                  unsigned evidence, unsigned hazards) {
    unsigned need = M61_CONFIRMED | M61_CONTINUOUS;
    if (op >= HANDLERS_IDLE) need |= M61_BOTH_CORES_IDLE;
    if (op >= DMA_IDLE) need |= M61_BUS_IDLE;
    if (op >= RF_OFF) need |= M61_RADIO_QUIET | M61_SYNTH_OFF;
    if (op >= CLEAR_PENDING) need |= M61_PENDING_EMPTY;
    if (op >= RESTORE) need |= M61_DRAIN_BOUND;

    // CLEAR_PENDING ends the drain setup. Require a later independent
    // sample before restoration, even for a synthetic one-tick drain.
    bool fault = hazards || op < STOP_INPUT || op > SPY || phase != op ||
                 (evidence & need) != need || (op == RESTORE && tick <= elapsed);
    return run(&(Event){.op=op, .epoch=session, .now=tick,
                        .confirmed=true, .fault=fault});
}
