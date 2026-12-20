// Route M68's unchanged host central through the M71 PLAY mailbox.
#include "full.c"

static int start_test(M61IO io, unsigned key, unsigned value) {
    request.op = 1;
    request.io = io;
    request.a = key;
    request.b = value;
    play_entry();
    return mock.result;
}

static int step_test(const ll_packet *in, ll_packet *out) {
    request.op = 2;
    request.in = in;
    request.out = out;
    play_entry();
    return mock.result;
}

static int stop_test(unsigned op, unsigned tick, unsigned evidence, unsigned hazards) {
    request.op = 3;
    request.a = op;
    request.b = tick;
    request.c = evidence;
    request.d = hazards;
    play_entry();
    return mock.result;
}

#define bridge_start start_test
#define bridge_step step_test
#define bridge_stop stop_test
