// Offline PLAY mailbox. Keep the independent M61 synthetic event API.
#define play_entry original_play
#include "../m61-joint/link/full.c"
#undef play_entry
#include "../m68-peripheral/ll/ll.h"
#include "../m68-peripheral/radio/radio.h"
#include "link.h"

static ll_state air;
static M61IO trace;
static bool bridging;

static int fail(void) {
    bridging = false;
    trace.failed = 1;
    ll_disconnect(&air, 0);
    close_session(false);
    return -1;
}

int bridge_start(M61IO io, unsigned key, unsigned value) {
    unsigned now;
    if (phase) return fail();
    trace = io;
    if (!m68_radio_upload(&trace, key, value) || !m68_radio_time(&trace, &now) ||
        !run(&(Event){.op=BEGIN, .epoch=1, .length=LENGTH}) ||
        !ll_init(&air, now, state.tx+2, state.tx+8, state.tx_len-8))
        return fail();
    bridging = true;
    tx_done(&state);
    --budget;
    return 0;
}

// Air owns both sequence bits, supervision and the single outstanding
// response. A queued request may run on the ACK of the previous response.
int bridge_step(const ll_packet *in, ll_packet *out) {
    unsigned now;
    if (!bridging || phase != STOP_INPUT || !m68_radio_time(&trace, &now)) return fail();
    unsigned waiting = air.tx_len;
    int tx = ll_step(&air, now, in, out);
    if (!m68_radio_channel(&trace, tx ? out->channel : air.channel)) return fail();
    if (!air.connected) {
        if (!state.connected) return tx;
        fail();
        return tx ? 2 : -1;
    }
    // M57 uses this latch at shutdown. No inner clock, SN or peer.
    if (!state.connected) {
        if (!budget) return fail();
        --budget;
        state.connected = true;
    }
    if (!air.tx_len && (waiting || air.rx_len)) {
        // Preserve M71's finite three-event charge per delivery or bare ACK.
        if (budget < 3) return fail();
        budget -= 3;
        unsigned n = ll_recv(&air, state.rx);
        if (n && n < 5) return fail();
        if (n) air.tx_len = m73_dispatch(&state, n, air.tx);
    }
    return tx;
}

int bridge_stop(unsigned op, unsigned tick, unsigned evidence, unsigned hazards) {
    unsigned now;
    // The last ACK may precede shutdown by a full supervision interval.
    if (!air.connected ||
        (phase == STOP_INPUT && op == STOP_INPUT &&
         (!m68_radio_time(&trace, &now) || (int32_t)(now - air.deadline) >= 0)) ||
        air.tx_len || air.rx_len || !m61_shutdown(1, tick, op, evidence, hazards)) return fail();
    if (op == SPY) {
        bridging = false;
        ll_disconnect(&air, 0);
    }
    return 0;
}

static volatile struct {
    unsigned op, a, b, c, d;
    M61IO io;
    const ll_packet *in;
    ll_packet *out;
} request;

void play_entry(void) {
    switch (request.op) {
    case 1: mock.result = bridge_start(request.io, request.a, request.b); break;
    case 2: mock.result = bridge_step(request.in, request.out); break;
    case 3: mock.result = bridge_stop(request.a, request.b, request.c, request.d); break;
    default:
        // A legacy shutdown event must never bypass the LL drain and clock
        // checks. RF calibration remains available in either mode.
        if (bridging && mock.command > 1) {
            fail();
            mock.result = false;
        } else original_play();
    }
}
