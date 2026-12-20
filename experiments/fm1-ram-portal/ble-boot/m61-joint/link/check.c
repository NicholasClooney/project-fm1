#define M61_HOST_TEST
#include "full.c"

int m61_rf(unsigned start, const unsigned char *const rec[]) {
    (void)start;
    (void)rec;
    assert(0 && "unexpected RF dispatch");
    return -1;
}

static int dispatch(unsigned op, unsigned error) {
    Event e = {.op=op, .epoch=9, .now=op, .confirmed=true};
    if (error == 1) e.fault = true;
    if (error == 2) e.confirmed = false;
    if (error == 3) e.now += (uint64_t)1 << 32;
    if (error == 4) e.now = 500;
    mock.event = e;
    mock.command = 2;
    mock.evidence = error == 5 ? 0 : 255;
    mock.hazards = error == 6 ? M61_GAP : 0;
    play_entry();
    return mock.result;
}

int main(void) {
    for (unsigned i = 0; i < LENGTH-8; ++i) fixture[i] = i % 251;
    memcpy(fixture+LENGTH-8, "APP1\xc9\x89\x01\x01", 8);
    load(fixture);
    for (unsigned op = STOP_INPUT; op <= SPY; ++op) assert(dispatch(op, 0));
    assert(calls == 1 && !dispatch(SPY, 0) && calls == 1);
    for (unsigned stop = STOP_INPUT; stop <= SPY; ++stop) {
        for (unsigned error = 1; error <= 6; ++error) {
            load(fixture);
            for (unsigned op = STOP_INPUT; op < stop; ++op) assert(dispatch(op, 0));
            assert(!dispatch(stop, error));
            assert(phase > SPY && !calls);
            assert(!dispatch(stop, 0) && !dispatch(SPY, 0));
            refused();
        }
    }
    puts("PASS PLAY shutdown dispatch and terminal rejection");
}
