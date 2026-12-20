// Offline PLAY mailbox. The virtual caller owns both buffers and IO.
#define play_entry original_play
#include "../m68-peripheral/link/full.c"
#undef play_entry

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
    default: original_play();
    }
}
