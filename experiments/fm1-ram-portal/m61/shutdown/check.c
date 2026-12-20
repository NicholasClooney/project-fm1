#define M61_HOST_TEST
#include "shutdown.c"

static bool observe(unsigned op) {
    return m61_shutdown(9, op, op, 255, 0);
}

static void until(unsigned stop) {
    load(fixture);
    for (unsigned i = STOP_INPUT; i < stop; ++i) assert(observe(i));
}

int main(void) {
    for (unsigned i = 0; i < LENGTH-8; ++i) fixture[i] = i % 251;
    memcpy(fixture+LENGTH-8, "APP1\x00\x00\x01\x01", 8);
    fixture[LENGTH-4] = 0xc9;
    fixture[LENGTH-3] = 0x89;
    until(SPY+1);
    assert(calls == 1 && entry == 0x01c30000 && lsb == 60);
    assert(!observe(SPY) && calls == 1);

    for (unsigned i = STOP_INPUT; i <= SPY; ++i) {
        for (unsigned hazard = 1; hazard <= M61_GAP; hazard <<= 1) {
            until(i);
            assert(!m61_shutdown(9,i,i,255,hazard));
            refused();
        }
        until(i);
        assert(!m61_shutdown(9,500,i,255,0));
        refused();
        until(i);
        assert(!m61_shutdown(10,i,i,255,0));
        refused();
    }
    const unsigned first[] = {STOP_INPUT, STOP_INPUT, HANDLERS_IDLE, DMA_IDLE,
                              RF_OFF, RF_OFF, CLEAR_PENDING, RESTORE};
    for (unsigned bit = 0; bit < 8; ++bit) {
        for (unsigned i = first[bit]; i <= SPY; ++i) {
            until(i);
            assert(!m61_shutdown(9,i,i,255 ^ (1u << bit),0));
            refused();
        }
    }
    until(RESTORE);
    assert(!m61_shutdown(9,CLEAR_PENDING,RESTORE,255,0));
    refused();
    until(MASK);
    assert(!m61_shutdown(9,0,MASK,255,0));
    refused();
    until(STOP_INPUT);
    assert(!observe(STOP_SCHEDULE));
    refused();
    until(STOP_INPUT);
    assert(!observe(TX_DONE));
    refused();
    until(VALIDATE);
    image[65552] ^= 1;
    assert(!observe(VALIDATE));
    refused();
    until(SPY);
    image[LENGTH-1] ^= 1;
    assert(!observe(SPY));
    refused();
    puts("PASS M61 shutdown / M57 synthetic receiver");
}
