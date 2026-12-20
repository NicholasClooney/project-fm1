// Extra offline root beside the unchanged M61 synthetic PLAY dispatch.
#include "../../m61-joint/link/full.c"
#include "../ll/ll.h"
#include "../radio/radio.h"

static ll_state air;
static M61IO trace;

static bool inject(unsigned op, uint8_t *p, unsigned n) {
    // TICK already moved next to the following anchor when RX runs.
    uint64_t at = op == RX ? state.next - state.interval : state.next;
    return run(&(Event){.op=op, .epoch=1, .now=at, .packet=p,
                        .length=n, .interval=8, .timeout=80, .map=5, .hop=5});
}

static int fail(void) {
    trace.failed = 1;
    ll_disconnect(&air, 0);
    close_session(false);
    return -1;
}

// One fresh synthetic epoch per reset. Trace counter units are virtual us.
int bridge_start(M61IO io, unsigned key, unsigned value) {
    unsigned now;
    if (phase) return fail();
    trace = io;
    if (!m68_radio_upload(&trace, key, value) || !m68_radio_time(&trace, &now) ||
        !inject(BEGIN, 0, LENGTH) ||
        !ll_init(&air, now, state.tx+2, state.tx+8, state.tx_len-8) ||
        !inject(TX_DONE, 0, 0)) return fail();
    return 0;
}

// M53 sees an ordered internal transport. Its pending response is released
// only after the outer LL clears tx_len on a peer ACK.
static bool deliver(void) {
    uint8_t p[MAX_PDU];
    unsigned n = ll_recv(&air, p+2);
    if (!n && (!state.pending || state.tx_len == 2)) return true;
    p[0] = (n ? 2 : 1) | state.expected << 3 | (state.sn ^ state.pending) << 2;
    p[1] = n;
    if (!inject(TICK, 0, 0) || !inject(RX, p, n+2) || !inject(TX_DONE, 0, 0))
        return false;
    return state.tx_len == 2 || ll_send(&air, state.tx+2, state.tx_len-2);
}

// Separate caller-owned packet buffers. -1 terminal, 0 silent, 1 TX, 2 final TX.
int bridge_step(const ll_packet *in, ll_packet *out) {
    unsigned now;
    if (phase != STOP_INPUT || !m68_radio_time(&trace, &now)) return fail();
    int tx = ll_step(&air, now, in, out);
    if (!m68_radio_channel(&trace, tx ? out->channel : air.channel)) return fail();
    if (!air.connected) {
        if (!state.connected) return tx; // advertising
        fail(); // Invalidate staging even when LL scheduled a final reply.
        return tx ? 2 : -1;
    }
    if (!state.connected && !inject(CONNECT, 0, 0)) return fail();
    if (!air.tx_len && !deliver()) return fail();
    return tx;
}

int bridge_stop(unsigned op, unsigned tick, unsigned evidence, unsigned hazards) {
    unsigned now;
    // The last ACK may precede shutdown by a full supervision interval.
    if (!air.connected ||
        (phase == STOP_INPUT && op == STOP_INPUT &&
         (!m68_radio_time(&trace, &now) || (int32_t)(now - air.deadline) >= 0)) ||
        air.tx_len || air.rx_len || !m61_shutdown(1, tick, op, evidence, hazards)) return fail();
    if (op == SPY) ll_disconnect(&air, 0);
    return 0;
}
